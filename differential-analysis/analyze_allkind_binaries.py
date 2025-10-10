import sqlite3
import json
import hashlib
import os
from collections import defaultdict
import argparse


def get_signatures(db_cursor, config_id):
    """
    Calculates a full signature (name + attribute) and a name-only signature
    for the symbol table of a given configuration ID.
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
    full_signature = hashlib.sha256(full_signature_str.encode()).hexdigest()

    # Create a canonical string for just the symbol names
    name_only_signature_str = "".join([name for name, attr in symbols])
    name_only_signature = hashlib.sha256(name_only_signature_str.encode()).hexdigest()

    return full_signature, name_only_signature


def main():
    parser = argparse.ArgumentParser(
        description="Analyze SymDiff build artifacts from a SQLite database."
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

    # --- Phase 1: Grouping and Signature Generation ---
    print("Phase 1: Loading configurations and calculating symbol table signatures...")

    # 1. Initial Partitioning based on the new schema
    primary_groups = defaultdict(list)
    try:
        cursor.execute(
            "SELECT id, name, compiler, optimization_level, link_mode, misc_options, binary_path FROM configurations"
        )
        all_configs = cursor.fetchall()
    except sqlite3.OperationalError as e:
        print(
            f"Error querying database. Please check if the schema matches. Details: {e}"
        )
        return

    for config in all_configs:
        # Group by compiler and link_mode (e.g., 'g++_executable', 'clang++_shared')
        group_key = f"{config['compiler']}_{config['link_mode']}"
        primary_groups[group_key].append(dict(config))

    # 2. Signature Calculation
    config_details = {}
    for config in all_configs:
        config_id = config["id"]
        full_sig, name_only_sig = get_signatures(cursor, config_id)

        # Fetch symbols for later use in discrepancy analysis
        cursor.execute(
            "SELECT name, attribute FROM symbols WHERE config_id =?", (config_id,)
        )
        symbols = {name: attr for name, attr in cursor.fetchall()}

        config_details[config_id] = {
            "full_signature": full_sig,
            "name_only_signature": name_only_sig,
            "options": f"opt: '{config['optimization_level']}', misc: '{config['misc_options']}'",
            "symbols": symbols,
        }

    print(f"Processed {len(all_configs)} configurations.")

    # --- Phase 2: Analysis and Reporting ---
    print("\nPhase 2: Analyzing for equivalences and discrepancies...")

    # 1. Identify Equivalent Configurations
    equivalent_results = defaultdict(lambda: defaultdict(list))
    for group_key, configs in primary_groups.items():
        signature_to_configs = defaultdict(list)
        for config in configs:
            config_id = config["id"]
            full_sig = config_details[config_id]["full_signature"]
            if full_sig:
                signature_to_configs[full_sig].append(config_id)

        for sig, config_ids in signature_to_configs.items():
            # Use a set to store unique option strings
            options_set = {config_details[cid]["options"] for cid in config_ids}
            equivalent_results[group_key][sig].extend(list(options_set))

    # 2. Identify Attribute Discrepancies
    discrepancy_results = defaultdict(list)
    for group_key, configs in primary_groups.items():
        name_only_groups = defaultdict(list)
        for config in configs:
            config_id = config["id"]
            name_only_sig = config_details[config_id]["name_only_signature"]
            if name_only_sig:
                name_only_groups[name_only_sig].append(config_id)

        for name_only_sig, config_ids in name_only_groups.items():
            # Check if this group has more than one unique full signature
            unique_full_sigs = {
                config_details[cid]["full_signature"] for cid in config_ids
            }
            if len(unique_full_sigs) > 1:
                # This is a group with attribute discrepancies.
                # We compare every pair to be thorough.
                for i in range(len(config_ids)):
                    for j in range(i + 1, len(config_ids)):
                        ref_config_id = config_ids[i]
                        other_config_id = config_ids[j]

                        # Only report if the full signatures are different
                        if (
                            config_details[ref_config_id]["full_signature"]
                            == config_details[other_config_id]["full_signature"]
                        ):
                            continue

                        ref_symbols = config_details[ref_config_id]["symbols"]
                        other_symbols = config_details[other_config_id]["symbols"]

                        differing_symbols = []
                        for symbol_name, ref_attr in ref_symbols.items():
                            other_attr = other_symbols.get(symbol_name)
                            if other_attr and ref_attr != other_attr:
                                differing_symbols.append(
                                    {
                                        "symbol": symbol_name,
                                        "attr_1": ref_attr,
                                        "attr_2": other_attr,
                                    }
                                )

                        if differing_symbols:
                            discrepancy_results[group_key].append(
                                {
                                    "comparison": {
                                        "config_1": config_details[ref_config_id][
                                            "options"
                                        ],
                                        "config_2": config_details[other_config_id][
                                            "options"
                                        ],
                                    },
                                    "differing_symbols": differing_symbols,
                                }
                            )

    # --- Output Generation ---
    print("Writing results to JSON files...")

    with open("equivalent_configurations.json", "w") as f:
        json.dump(equivalent_results, f, indent=4)
    print(" -> equivalent_configurations.json has been created.")

    with open("attribute_discrepancies.json", "w") as f:
        json.dump(discrepancy_results, f, indent=4)
    print(" -> attribute_discrepancies.json has been created.")

    conn.close()
    print("\nAnalysis complete.")


if __name__ == "__main__":
    main()
