import sqlite3
import json
import os
from collections import defaultdict
import argparse


def format_config_options(config_row):
    """Creates a readable dictionary of the build options for the report."""
    return {
        "config_id": config_row["id"],
        "compiler": config_row["compiler"],
        "optimization_level": config_row["optimization_level"],
        "build_method": config_row["build_method"],
        "lto_mode": config_row["lto_mode"],
        "visibility": config_row["visibility"],
        "sanitizer": config_row["sanitizer"],
        "misc_options": config_row["misc_options"],
    }


def main():
    parser = argparse.ArgumentParser(
        description="Analyze symbol presence in executables and libraries for 'executable_with_lib' builds."
    )
    parser.add_argument(
        "db_path", help="Path to the SQLite database file (e.g., symbols.db)."
    )
    args = parser.parse_args()

    if not os.path.exists(args.db_path):
        print(f"Error: Database file not found at '{args.db_path}'")
        return

    print(f"Connecting to database: {args.db_path}")
    conn = sqlite3.connect(args.db_path)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    # 1. Get all 'executable_with_lib' configurations
    print("Step 1: Finding 'executable_with_lib' configurations...")
    cursor.execute(
        "SELECT * FROM configurations WHERE link_mode = 'executable_with_lib'"
    )
    target_configs = cursor.fetchall()
    config_map = {c["id"]: format_config_options(c) for c in target_configs}
    config_ids = list(config_map.keys())
    print(f"Found {len(target_configs)} configurations to analyze.")

    # 2. Get all unique symbols across these configurations
    print("Step 2: Collecting all unique symbols...")
    cursor.execute(
        f"SELECT DISTINCT name FROM symbols WHERE config_id IN ({','.join(['?']*len(config_ids))})",
        config_ids,
    )
    all_unique_symbols = [row["name"] for row in cursor.fetchall()]
    print(f"Found {len(all_unique_symbols)} unique symbols to categorize.")

    # 3. Categorize each symbol's presence for every configuration
    print("Step 3: Categorizing symbol presence across all configurations...")
    symbol_categorization = defaultdict(
        lambda: {
            "only_in_executable": [],
            "only_in_library": [],
            "in_both": [],
            "in_none": [],
        }
    )

    for config_id in config_ids:
        cursor.execute(
            "SELECT name, source_binary FROM symbols WHERE config_id = ?", (config_id,)
        )
        symbols_in_config = cursor.fetchall()

        main_symbols = {
            s["name"] for s in symbols_in_config if s["source_binary"] == "main"
        }
        lib_symbols = {
            s["name"] for s in symbols_in_config if s["source_binary"] == "libauxi.so"
        }

        for symbol_name in all_unique_symbols:
            in_main = symbol_name in main_symbols
            in_lib = symbol_name in lib_symbols

            if in_main and not in_lib:
                symbol_categorization[symbol_name]["only_in_executable"].append(
                    config_id
                )
            elif not in_main and in_lib:
                symbol_categorization[symbol_name]["only_in_library"].append(config_id)
            elif in_main and in_lib:
                symbol_categorization[symbol_name]["in_both"].append(config_id)
            else:
                symbol_categorization[symbol_name]["in_none"].append(config_id)

    # 4. Merge symbols with identical categorization patterns
    print("Step 4: Merging symbols with identical presence patterns...")
    merged_groups = defaultdict(list)
    for symbol, categories in symbol_categorization.items():
        # Create a unique, hashable key from the sorted lists of config IDs
        pattern_key = tuple(
            tuple(sorted(categories[cat]))
            for cat in ["only_in_executable", "only_in_library", "in_both", "in_none"]
        )
        merged_groups[pattern_key].append(symbol)

    # 5. Prepare and write the final report
    print("Step 5: Generating and writing the final report...")
    report_data = []
    for pattern, symbols in merged_groups.items():
        # Unpack the pattern key to get the config ID lists
        only_in_exec_ids, only_in_lib_ids, in_both_ids, in_none_ids = pattern

        group_entry = {
            "symbols": sorted(symbols),
            "presence_pattern": {
                "only_in_executable": [
                    config_map[cid] for cid in sorted(only_in_exec_ids)
                ],
                "only_in_library": [config_map[cid] for cid in sorted(only_in_lib_ids)],
                "in_both": [config_map[cid] for cid in sorted(in_both_ids)],
                "in_none": [config_map[cid] for cid in sorted(in_none_ids)],
            },
        }
        report_data.append(group_entry)

    output_filename = "symbol_presence_report.json"
    with open(output_filename, "w", encoding="utf-8") as f:
        json.dump(report_data, f, indent=4)

    print(f"\n-> Report '{output_filename}' has been successfully created.")
    conn.close()
    print("Analysis complete.")


if __name__ == "__main__":
    main()
