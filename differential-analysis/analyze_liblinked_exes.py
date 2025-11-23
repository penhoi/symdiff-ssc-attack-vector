import sqlite3
import json
import hashlib
import os
from collections import defaultdict
import argparse

def get_executable_symbols_and_signature(db_cursor, config_id):
    """
    Fetches symbols for the 'main' executable of a given configuration ID,
    calculates a signature, and returns both.
    """
    # Query for symbols that belong to the 'main' binary for the given config_id
    db_cursor.execute(
        "SELECT name, attribute FROM symbols WHERE config_id = ? AND source_binary = 'main' ORDER BY name",
        (config_id,),
    )
    symbols = db_cursor.fetchall()

    if not symbols:
        return None, None

    # Create a canonical string representation to generate a consistent signature
    full_signature_str = "".join([f"{name}{attr}" for name, attr in symbols])
    signature = hashlib.sha256(full_signature_str.encode()).hexdigest()

    symbols_list = [{"name": name, "attribute": attr} for name, attr in symbols]
    return signature, symbols_list

def main():
    parser = argparse.ArgumentParser(
        description="Analyze executable symbols for 'executable_with_lib' build configurations."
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

    # 1. Find all configurations with link_mode = "executable_with_lib"
    print("Step 1: Finding 'executable_with_lib' configurations...")
    try:
        cursor.execute(
            "SELECT * FROM configurations WHERE link_mode = 'executable_with_lib'"
        )
        target_configs = cursor.fetchall()
    except sqlite3.OperationalError as e:
        print(f"Error querying database: {e}")
        conn.close()
        return

    print(f"Found {len(target_configs)} configurations to analyze.")
    if not target_configs:
        conn.close()
        return

    # --- Analysis Phase ---
    print("Step 2: Processing executables and calculating symbol signatures...")
    
    # Group configurations by compiler (e.g., g++, clang++)
    primary_groups = defaultdict(list)
    for config in target_configs:
        group_key = f"{config['compiler']}_executables"
        primary_groups[group_key].append(dict(config))

    # Store details for each configuration
    config_details = {}
    for config in target_configs:
        config_id = config["id"]
        signature, symbols_list = get_executable_symbols_and_signature(cursor, config_id)
        
        if signature and symbols_list:
            config_details[config_id] = {
                "signature": signature,
                "symbols": symbols_list,
                "options_str": (
                    f"opt: '{config['optimization_level']}', "
                    f"build_method: '{config['build_method']}', "
                    f"lto_mode: '{config['lto_mode']}', "
                    f"visibility: '{config['visibility']}', "
                    f"sanitizer: '{config['sanitizer']}', "
                    f"misc: '{config['misc_options']}'"
                ),
            }

    # Group configurations that have identical symbol tables
    equivalent_results = defaultdict(lambda: defaultdict(dict))
    for group_key, configs in primary_groups.items():
        signature_to_configs = defaultdict(list)
        for config in configs:
            config_id = config["id"]
            if config_id in config_details:
                sig = config_details[config_id]["signature"]
                signature_to_configs[sig].append(config_id)
        
        for sig, config_ids in signature_to_configs.items():
            # Get the set of unique configuration strings for this signature
            options_set = {config_details[cid]["options_str"] for cid in config_ids}
            
            # Use the symbols from the first config in the group (they are all identical)
            first_config_id = config_ids[0]
            
            equivalent_results[group_key][sig] = {
                "configurations": sorted(list(options_set)),
                "symbols": config_details[first_config_id]["symbols"],
            }

    # --- Reporting Phase ---
    output_filename = "executable_symbol_analysis.json"
    print(f"\nStep 3: Writing analysis report to '{output_filename}'...")
    with open(output_filename, "w") as f:
        json.dump(equivalent_results, f, indent=4)
        
    print(f"-> Report '{output_filename}' has been successfully created.")
    conn.close()
    print("\nAnalysis complete.")

if __name__ == "__main__":
    main()
