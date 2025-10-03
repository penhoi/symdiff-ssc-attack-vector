import argparse
import re
from collections import defaultdict
import os, sys


def parse_divergence_report(report_content):
    """
    Parses a detailed divergence report to extract tables of inconsistent symbols.
    """
    # Regex to find a symbol divergence block, including the symbol name and its table
    divergence_block_regex = re.compile(
        r"- \*\*`(.+?)`\*\*:.*?DIVERGENCE DETECTED.*?(\n\s*\|---\|.*?)(?=\n- |\n---|\Z)",
        re.DOTALL,
    )

    parsed_data = []
    for match in divergence_block_regex.finditer(report_content):
        symbol_name = match.group(1)
        table_content = match.group(2)

        rows = []
        # Regex to extract cells from a markdown table row
        row_regex = re.compile(
            r"\|\s*(.*?)\s*\|\s*(.*?)\s*\|\s*(.*?)\s*\|\s*(.*?)\s*\|\s*(.*?)\s*\|"
        )
        for line in table_content.strip().split("\n"):
            if "---" in line:
                continue
            row_match = row_regex.match(line.strip())
            if row_match:
                config_id, compiler, opt, flags, status = [
                    cell.strip() for cell in row_match.groups()
                ]
                rows.append(
                    {
                        "id": config_id,
                        "compiler": compiler,
                        "optimization": opt,
                        "other_flags": flags,
                        "status": status,
                    }
                )
        parsed_data.append({"symbol": symbol_name, "details": rows})

    return parsed_data


def summarize_divergences(parsed_data):
    """
    Groups divergence details by configuration and generates a summarized table.
    """
    summary_blocks = []
    for item in parsed_data:
        symbol_name = item["symbol"]
        summary_blocks.append(
            f"- **`{symbol_name}`**: <span style='color:red'>**DIVERGENCE DETECTED**</span>\n"
        )

        # Group configs by their outcome
        grouped_configs = defaultdict(list)
        for detail in item["details"]:
            # Create a unique key for each distinct build outcome
            key = (
                detail["compiler"],
                detail["optimization"],
                detail["other_flags"],
                detail["status"],
            )
            grouped_configs[key].append(detail["id"])

        # Build the new, summarized table
        summary_blocks.append(
            "  | Compiler | Optimization | Other Flags | Status (Symbol Type) | Config IDs |"
        )
        summary_blocks.append("  |---|---|---|---|---|")

        for (compiler, opt, flags, status), ids in grouped_configs.items():
            # Join IDs, handling long lists by showing count
            id_str = ", ".join(ids)
            if len(id_str) > 60:  # Threshold for abbreviation
                id_str = f"{len(ids)} configs (e.g., {', '.join(ids[:3])}...)"

            # --- THE FIX ---
            # Ensure empty flag cells render correctly in Markdown tables.
            display_flags = flags
            if flags == "``":
                display_flags = "` `"
            # --- END FIX ---

            summary_blocks.append(
                f"  | {compiler} | {opt} | {display_flags} | {status} | {id_str} |"
            )
        summary_blocks.append("")

    return "\n".join(summary_blocks)


def main():
    parser = argparse.ArgumentParser(
        description="Summarizes a verbose symbol divergence report into a concise format."
    )
    parser.add_argument(
        "input_report", help="Path to the detailed divergence_report.md file."
    )
    parser.add_argument(
        "--output-file",
        default="summary_report.md",
        help="Path to save the summarized Markdown report.",
    )
    args = parser.parse_args()

    try:
        with open(args.input_report, "r") as f:
            report_content = f.read()
    except FileNotFoundError:
        sys.exit(f"Error: Input report file not found at '{args.input_report}'")

    # Find the start of the detailed analysis section
    analysis_start_marker = "## Group Analysis:"
    if analysis_start_marker not in report_content:
        sys.exit("Error: Could not find any group analysis sections in the report.")

    header_content = report_content.split(analysis_start_marker)[0]

    # We need to process each group separately
    group_sections = re.split(r"(?=## Group Analysis:)", report_content)

    summarized_sections = []
    for section in group_sections:
        if not section.strip() or not section.startswith("## Group Analysis:"):
            continue

        group_header = section.split("\n")[0]
        summarized_sections.append(group_header + "\n")

        parsed_data = parse_divergence_report(section)

        # Check if there were any divergences in this group to summarize
        if not parsed_data:
            # If no divergences, just copy the original summary message
            summary_match = re.search(r"\*\*Group Summary\*\*:.*", section, re.DOTALL)
            if summary_match:
                summarized_sections.append(summary_match.group(0))
            continue

        summary_text = summarize_divergences(parsed_data)
        summarized_sections.append(summary_text)

        # Append the original group summary
        summary_match = re.search(r"\*\*Group Summary\*\*:.*", section, re.DOTALL)
        if summary_match:
            summarized_sections.append("---\n" + summary_match.group(0))

    final_report = header_content + "\n".join(summarized_sections)

    try:
        with open(args.output_file, "w") as f:
            f.write(final_report)
        print(
            f"Summarization complete. New report saved to '{os.path.abspath(args.output_file)}'"
        )
    except IOError as e:
        print(f"Error writing summary report: {e}")


if __name__ == "__main__":
    main()
