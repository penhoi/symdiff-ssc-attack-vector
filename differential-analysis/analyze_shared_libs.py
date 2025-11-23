import sqlite3
import json
import hashlib
import os
from collections import defaultdict
import argparse


def get_full_signature_and_symbols(db_cursor, config_id):
    """
    Calculates a full signature (name + attribute) for the symbol table
    of a given configuration ID and returns both the signature and the actual symbols.
    """
    db_cursor.execute(
        "SELECT name, attribute FROM symbols WHERE config_id =? ORDER BY name",
        (config_id,),
    )
    symbols = db_cursor.fetchall()

    if not symbols:
        return None, None

    # Create a canonical string representation for the full symbol table
    full_signature_str = "".join([f"{name}{attr}" for name, attr in symbols])
    signature = hashlib.sha256(full_signature_str.encode()).hexdigest()

    # Convert symbols to a list of dictionaries for JSON serialization
    symbols_list = [{"name": name, "attribute": attr} for name, attr in symbols]

    return signature, symbols_list


def get_configuration_details(db_cursor, config_id):
    """
    Gets comprehensive build options for a configuration ID.
    """
    db_cursor.execute(
        """
        SELECT compiler, optimization_level, link_mode, build_method, 
               lto_mode, visibility, sanitizer, misc_options, binary_path 
        FROM configurations 
        WHERE id = ?
    """,
        (config_id,),
    )
    config = db_cursor.fetchone()

    if config:
        return {
            "compiler": config["compiler"],
            "optimization_level": config["optimization_level"],
            "link_mode": config["link_mode"],
            "build_method": config["build_method"],
            "lto_mode": config["lto_mode"],
            "visibility": config["visibility"],
            "sanitizer": config["sanitizer"],
            "misc_options": config["misc_options"],
            "binary_path": config["binary_path"],
        }
    return None


def generate_symbol_variations_report(db_cursor, all_configs):
    """
    Generates a report showing all symbols that appear with different attributes
    across different build configurations, grouped by compiler.
    """
    print("Generating symbol attribute variations report...")

    # Dictionary to track symbol variations by compiler: compiler -> symbol_name -> {attribute -> [config_details]}
    symbol_variations_by_compiler = defaultdict(
        lambda: defaultdict(lambda: defaultdict(list))
    )

    # Get all symbols from all configurations EXCEPT 'executable_with_lib'
    for config in all_configs:
        config_id = config["id"]

        # Skip 'executable_with_lib' configurations
        if config["link_mode"] == "executable_with_lib":
            continue

        config_details = get_configuration_details(db_cursor, config_id)

        if config_details:
            compiler = config_details["compiler"]

            # Get symbols for this configuration
            db_cursor.execute(
                "SELECT name, attribute FROM symbols WHERE config_id =? ORDER BY name",
                (config_id,),
            )
            symbols = db_cursor.fetchall()

            for name, attribute in symbols:
                symbol_variations_by_compiler[compiler][name][attribute].append(
                    config_details
                )

    # Filter to only include symbols that have multiple attributes within each compiler group
    variations_report = {}
    for compiler, symbols in symbol_variations_by_compiler.items():
        compiler_variations = {}
        for symbol_name, attributes in symbols.items():
            if len(attributes) > 1:
                compiler_variations[symbol_name] = {}
                for attribute, configs in attributes.items():
                    # Group similar configurations to reduce redundancy
                    config_groups = defaultdict(list)
                    for config in configs:
                        # Create a key that represents the build options (excluding binary_path and compiler)
                        config_key = (
                            config["optimization_level"],
                            config["link_mode"],
                            config["build_method"],
                            config["lto_mode"],
                            config["visibility"],
                            config["sanitizer"],
                            config["misc_options"],
                        )
                        config_groups[config_key].append(config["binary_path"])

                    # Convert to a cleaner format for the report
                    compiler_variations[symbol_name][attribute] = []
                    for config_key, binary_paths in config_groups.items():
                        compiler_variations[symbol_name][attribute].append(
                            {
                                "compiler": compiler,
                                "optimization_level": config_key[0],
                                "link_mode": config_key[1],
                                "build_method": config_key[2],
                                "lto_mode": config_key[3],
                                "visibility": config_key[4],
                                "sanitizer": config_key[5],
                                "misc_options": config_key[6],
                                "binary_paths": binary_paths[
                                    :5
                                ],  # Limit to first 5 to avoid huge output
                            }
                        )

        if compiler_variations:
            variations_report[compiler] = compiler_variations

    return variations_report


def main():
    parser = argparse.ArgumentParser(
        description="Analyze shared library build artifacts from a SQLite database."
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

    # --- Phase 1: Data Loading and Signature Generation ---
    print(
        "Phase 1: Loading shared library configurations and calculating signatures..."
    )

    # Get ALL configurations (not just shared libraries) for the symbol variations report
    try:
        cursor.execute(
            """
            SELECT id, name, compiler, optimization_level, link_mode, 
                   build_method, lto_mode, visibility, sanitizer, 
                   misc_options, binary_path 
            FROM configurations
        """
        )
        all_configs = cursor.fetchall()

        # Filter for shared libraries for the first report
        shared_lib_configs = [
            config for config in all_configs if config["link_mode"] == "shared"
        ]

        # Filter for symbol variations report (exclude executable_with_lib)
        variations_configs = [
            config
            for config in all_configs
            if config["link_mode"] != "executable_with_lib"
        ]

    except sqlite3.OperationalError as e:
        print(
            f"Error querying database. Please check if the schema matches. Details: {e}"
        )
        return

    if not all_configs:
        print("No configurations found in the database.")
        return

    # --- Report 1: Equivalent Shared Library Configurations ---
    if shared_lib_configs:
        print(
            f"\nProcessing {len(shared_lib_configs)} shared library configurations for equivalent configs report..."
        )

        primary_groups = defaultdict(list)
        for config in shared_lib_configs:
            group_key = f"{config['compiler']}_shared_libraries"
            primary_groups[group_key].append(dict(config))

        # Signature Calculation for each shared library config
        config_details = {}
        for config in shared_lib_configs:
            config_id = config["id"]
            full_sig, symbols_list = get_full_signature_and_symbols(cursor, config_id)

            config_details[config_id] = {
                "full_signature": full_sig,
                "symbols": symbols_list,
                "options": (
                    f"opt: '{config['optimization_level']}', "
                    f"build_method: '{config['build_method']}', "
                    f"lto_mode: '{config['lto_mode']}', "
                    f"visibility: '{config['visibility']}', "
                    f"sanitizer: '{config['sanitizer']}', "
                    f"misc: '{config['misc_options']}'"
                ),
            }

        equivalent_results = defaultdict(lambda: defaultdict(dict))
        for group_key, configs in primary_groups.items():
            signature_to_configs = defaultdict(list)
            for config in configs:
                config_id = config["id"]
                full_sig = config_details[config_id]["full_signature"]
                if full_sig:
                    signature_to_configs[full_sig].append(config_id)

            for sig, config_ids in signature_to_configs.items():
                options_set = {config_details[cid]["options"] for cid in config_ids}

                equivalent_results[group_key][sig] = {
                    "configurations": sorted(list(options_set)),
                    "symbols": config_details[config_ids[0]]["symbols"],
                }

        # Write equivalent configurations report
        output_filename1 = "sharedlib_symbol_analysis.json"
        print(f"Writing equivalent configurations to '{output_filename1}'...")
        with open(output_filename1, "w") as f:
            json.dump(equivalent_results, f, indent=4)
        print(f" -> {output_filename1} has been created.")
    else:
        print("No shared library configurations found for equivalent configs report.")

    # --- Report 2: Symbol Attribute Variations ---
    print(
        f"\nProcessing {len(variations_configs)} configurations (excluding 'executable_with_lib') for symbol variations report..."
    )
    symbol_variations_report = generate_symbol_variations_report(
        cursor, variations_configs
    )

    output_filename2 = "sharedlib_symbol_attribute_variations.json"
    print(f"Writing symbol variations to '{output_filename2}'...")
    with open(output_filename2, "w") as f:
        json.dump(symbol_variations_report, f, indent=4)
    print(f" -> {output_filename2} has been created.")

    # Print summary
    symbols_with_variations = len(symbol_variations_report)
    print(
        f"\nFound {symbols_with_variations} symbols with attribute variations across different builds."
    )
    print(
        f"Configurations considered: 'shared', 'executable' (excluding 'executable_with_lib')"
    )

    conn.close()
    print("\nAnalysis complete.")


if __name__ == "__main__":
    main()
