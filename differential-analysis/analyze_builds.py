import subprocess
import json
import os
import sys
import argparse
from collections import defaultdict


def extract_symbols(binary_path):
    """
    Runs `nm` on a binary and extracts all defined, dynamic symbols that contain
    'SYM_' in their name (to account for C++ name mangling).
    Returns a dictionary of {symbol_name: symbol_type}.
    """
    symbols = {}
    if not os.path.exists(binary_path):
        return {"error": "Binary not found"}

    try:
        # Use --dynamic to look at symbols in the dynamic segment, which are
        # what matter for external visibility and linking.
        # Use --defined-only to ignore undefined symbol references.
        cmd = ["nm", "--dynamic", "--defined-only", binary_path]
        result = subprocess.run(cmd, capture_output=True, text=True, check=True)

        for line in result.stdout.strip().split("\n"):
            parts = line.split()
            if len(parts) == 3:
                addr, sym_type, sym_name = parts
                # --- THE FIX ---
                # Check if 'SYM_' is a substring to catch mangled names.
                if "SYM_" in sym_name:
                    symbols[sym_name] = sym_type

    except subprocess.CalledProcessError as e:
        return {"error": f"nm failed: {e.stderr.strip()}"}
    except FileNotFoundError:
        return {"error": "'nm' command not found. Please ensure it is in your PATH."}

    return symbols


def analyze_group(group_name, configs):
    """
    Analyzes all binaries within a group and generates a report section.
    """
    report_lines = [f"## Group Analysis: `{group_name}`", ""]

    # 1. Extract symbols for every configuration in the group
    group_data = {}
    all_symbol_names = set()

    for config in configs:
        config_id = config["config_id"]
        binary_path = config["binary_path"]

        symbols = extract_symbols(binary_path)
        group_data[config_id] = {"config": config, "symbols": symbols}
        if "error" not in symbols:
            all_symbol_names.update(symbols.keys())

    if not all_symbol_names:
        report_lines.append(
            "No symbols containing 'SYM_' found or all binaries failed to produce symbols in this group."
        )
        return "\n".join(report_lines), 0

    # 2. Analyze each symbol across all configurations
    divergence_count = 0
    for sym_name in sorted(list(all_symbol_names)):
        statuses = {}
        for cid, data in group_data.items():
            if "error" in data["symbols"]:
                statuses[cid] = f"Error ({data['symbols']['error']})"
            elif sym_name in data["symbols"]:
                statuses[cid] = data["symbols"][sym_name]
            else:
                statuses[cid] = "Missing"

        # Check for consistency
        unique_statuses = set(statuses.values())
        if len(unique_statuses) == 1:
            report_lines.append(
                f"- **`{sym_name}`**: <span style='color:green'>CONSISTENT</span> (Type: `{list(unique_statuses)[0]}`)"
            )
        else:
            divergence_count += 1
            report_lines.append(
                f"- **`{sym_name}`**: <span style='color:red'>**DIVERGENCE DETECTED**</span>"
            )

            # Build detailed table for the divergence
            report_lines.append(
                "\n  | Config ID | Compiler | Optimization | Other Flags | Status (Symbol Type) |"
            )
            report_lines.append("  |---|---|---|---|---|")
            for cid, status in statuses.items():
                conf = group_data[cid]["config"]
                other_flags = (
                    " ".join(
                        [
                            conf.get("lto_mode", ""),
                            conf.get("sanitizer", ""),
                            conf.get("misc_options", ""),
                        ]
                    )
                    .replace("default", "")
                    .strip()
                )

                status_str = f"`{status}`"
                if status == "Missing":
                    status_str = "**Missing**"

                report_lines.append(
                    f"  | {cid} | `{conf['compiler']}` | `{conf['optimization_level']}` | `{other_flags}` | {status_str} |"
                )
            report_lines.append("")

    # 3. Write Group Summary
    report_lines.append("\n---")
    if divergence_count == 0:
        report_lines.append(
            f"**Group Summary**: All {len(all_symbol_names)} symbols are consistent across all {len(configs)} configurations in this group."
        )
    else:
        report_lines.append(
            f"**Group Summary**: Found <span style='color:red'>**{divergence_count} symbol(s)**</span> with divergent visibility in this group."
        )

    report_lines.append("\n\n")
    return "\n".join(report_lines), divergence_count


def main():
    parser = argparse.ArgumentParser(
        description="Analyze symbol visibility divergence across build configurations."
    )
    parser.add_argument(
        "build_dir", help="The root build directory (e.g., 'onlymain/' or 'withlib/')."
    )
    parser.add_argument(
        "--groups-file",
        default="groups.json",
        help="Path to the JSON file defining the build groups.",
    )
    parser.add_argument(
        "--output-file",
        default="divergence_report.md",
        help="Path to save the final Markdown report.",
    )
    args = parser.parse_args()

    groups_path = os.path.join(args.build_dir, args.groups_file)
    if not os.path.exists(groups_path):
        sys.exit(f"Error: Groups file not found at '{groups_path}'")

    with open(groups_path, "r", encoding="utf-8") as f:
        groups = json.load(f)

    full_report = [
        "# Symbol Visibility Divergence Report",
        f"Analysis based on `{len(groups)}` groups defined in `{groups_path}`.",
        "",
    ]
    total_divergences = 0

    # Change CWD to the build directory so binary paths in groups.json resolve correctly
    os.chdir(args.build_dir)

    for group_name, configs in groups.items():
        report_section, div_count = analyze_group(group_name, configs)
        total_divergences += div_count
        full_report.append(report_section)

    # Add a final summary to the top of the report
    summary = [
        "---",
        "## Overall Summary",
    ]
    if total_divergences == 0:
        summary.append(
            "<p style='color:green; font-weight:bold;'>✅ SUCCESS: No symbol visibility divergences were found across any group.</p>"
        )
    else:
        summary.append(
            f"<p style='color:red; font-weight:bold;'>❌ DIVERGENCE: Found a total of {total_divergences} symbol inconsistencies across all groups.</p>"
        )
    summary.append("")

    full_report.insert(2, "\n".join(summary))

    try:
        # Go back to original directory to write the report
        original_dir = os.path.dirname(os.path.abspath(args.build_dir))
        report_path = os.path.join(original_dir, args.output_file)
        with open(report_path, "w", encoding="utf-8") as f:
            f.write("\n".join(full_report))
        print(f"\nAnalysis complete. Report saved to '{os.path.abspath(report_path)}'")
    except IOError as e:
        print(f"\nError writing report file: {e}")


if __name__ == "__main__":
    main()
