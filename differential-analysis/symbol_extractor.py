#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
Parses a Makefile to find build configurations and their binaries.
Extracts symbols prefixed with "SYM_" from each binary using 'nm'
and stores the results in an SQLite database.
"""

import argparse
import os
import re
import sqlite3
import subprocess
import sys
from typing import List, Dict, Any, Tuple


# --- Database Setup ---
def setup_database(db_path: str) -> Tuple[sqlite3.Connection, sqlite3.Cursor]:
    """
    Initializes the SQLite database and creates tables if they don't exist.
    Args: db_path (str): The path to the SQLite database file.
    Returns: A tuple containing the database connection and cursor.
    """
    print(f"Connecting to database at: {db_path}")
    # Connect to the database, creating it if it doesn't exist.
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    # Drop existing tables to ensure a fresh start on each run.
    # If you want to append data, comment out these lines.
    cursor.execute("DROP TABLE IF EXISTS symbols")
    cursor.execute("DROP TABLE IF EXISTS configurations")

    # Create a table to store information about each build configuration.
    cursor.execute(
        """
    CREATE TABLE IF NOT EXISTS configurations (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL UNIQUE,
        compiler TEXT,
        optimization_level TEXT,
        link_mode TEXT,
        misc_options TEXT,
        binary_path TEXT NOT NULL
    )
    """
    )

    # Create a table to store the extracted symbols.
    cursor.execute(
        """
    CREATE TABLE IF NOT EXISTS symbols (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        config_id INTEGER,
        name TEXT NOT NULL,
        attribute TEXT NOT NULL,
        FOREIGN KEY (config_id) REFERENCES configurations (id)
    )
    """
    )

    conn.commit()
    print("Database tables are ready.")
    return conn, cursor


# --- Makefile and Binary Processing ---
def parse_makefile(makefile_path: str) -> List[Dict[str, Any]]:
    """
    Parses the Makefile to extract build configurations and their options.
    Args: makefile_path (str): The full path to the Makefile.
    Returns: A list of dictionaries, where each dictionary represents a build configuration.
    """
    if not os.path.exists(makefile_path):
        print(f"Error: Makefile not found at '{makefile_path}'", file=sys.stderr)
        sys.exit(1)

    print(f"\nParsing Makefile: {makefile_path}...")
    configurations = []

    with open(makefile_path, "r", encoding="utf-8") as f:
        lines = [line.strip() for line in f.readlines()]

    # Iterate through the lines to find configuration blocks
    for i, line in enumerate(lines):
        if line.startswith(".PHONY:"):
            # Extract the configuration name (e.g., 'config_1')
            config_name_match = re.search(r"\.PHONY: (config_\d+)", line)
            if not config_name_match or i + 1 >= len(lines):
                continue

            config_name = config_name_match.group(1)
            options_line = lines[i + 1]

            # Check if the next line is the comment with compiler options
            if options_line.startswith("#"):
                config_data = {"name": config_name}
                # Regex to find all key='value' pairs
                options = re.findall(r"(\w+)='([^']*)'", options_line)
                for key, value in options:
                    config_data[key] = value

                if "binary_path" in config_data:
                    configurations.append(config_data)

    print(f"Found {len(configurations)} build configurations.")
    return configurations


def process_binary(
    config: Dict[str, Any],
    conn: sqlite3.Connection,
    cursor: sqlite3.Cursor,
    project_root: str,
):
    """
    Extracts symbols from a single binary and stores them in the database.

    Args:
        config (dict): A dictionary containing the configuration details.
        conn (sqlite3.Connection): The database connection.
        cursor (sqlite3.Cursor): The database cursor.
        project_root (str): The root path of the project.
    """
    binary_rel_path = config.get("binary_path")
    if not binary_rel_path:
        print(
            f"Warning: No 'binary_path' found for config '{config['name']}'. Skipping."
        )
        return

    full_binary_path = os.path.join(project_root, binary_rel_path)

    if not os.path.exists(full_binary_path):
        print(
            f"Warning: Binary not found for config '{config['name']}' at '{full_binary_path}'. Skipping."
        )
        return

    print(f"\nProcessing: {config['name']} ({binary_rel_path})")

    # 1. Insert the configuration into the database and get its ID
    try:
        cursor.execute(
            """
        INSERT INTO configurations (name, compiler, optimization_level, link_mode, misc_options, binary_path)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
            (
                config.get("name"),
                config.get("compiler"),
                config.get("optimization_level"),
                config.get("link_mode"),
                config.get("misc_options"),
                config.get("binary_path"),
            ),
        )
        config_id = cursor.lastrowid
    except sqlite3.IntegrityError:
        print(f"  - Config '{config['name']}' already in database. Re-fetching ID.")
        cursor.execute(
            "SELECT id FROM configurations WHERE name = ?", (config.get("name"),)
        )
        config_id = cursor.fetchone()[0]

    # 2. Run 'nm' to extract symbols
    try:
        command = ["nm", "--dynamic", "--defined-only", full_binary_path]
        result = subprocess.run(command, capture_output=True, text=True, check=True)
    except (subprocess.CalledProcessError, FileNotFoundError) as e:
        print(f"Error running 'nm' on '{full_binary_path}': {e}", file=sys.stderr)
        return

    # 3. Parse the output and collect symbols containing "SYM_"
    symbols_to_add = []
    # Regex to capture the symbol attribute (type) and its name
    # e.g., '00000000000011c2 T _ZTV11SYM_Derived' -> ('T', '_ZTV11SYM_Derived')
    symbol_pattern = re.compile(r"^\S*\s+([A-Za-z])\s+(.*SYM_.*)$")

    for line in result.stdout.splitlines():
        match = symbol_pattern.match(line.strip())
        if match:
            attribute, name = match.groups()
            symbols_to_add.append((config_id, name, attribute))

    # 4. Insert all found symbols into the database
    if symbols_to_add:
        cursor.executemany(
            "INSERT INTO symbols (config_id, name, attribute) VALUES (?, ?, ?)",
            symbols_to_add,
        )
        print(f"  -> Stored {len(symbols_to_add)} symbols.")
    else:
        print("  -> No 'SYM_' symbols found.")

    conn.commit()


# --- Main Execution ---
def main():
    """Main function to orchestrate the parsing, extraction, and storage process."""
    parser = argparse.ArgumentParser(
        description="Extracts symbols from binaries defined in a Makefile and stores them in a SQLite database."
    )
    parser.add_argument(
        "-p",
        "--project_path",
        type=str,
        help="The root path of the project containing the Makefile and build folders. Defaults to the current directory.",
    )
    args = parser.parse_args()
    # Show help if no project_path provided
    if args.project_path is None:
        parser.print_help()
        return

    project_root = os.path.abspath(args.project_path)
    makefile_path = os.path.join(project_root, "Makefile")
    db_path = os.path.join(project_root, "symbols.db")

    print(f"Project Root: {project_root}")

    conn, cursor = setup_database(db_path)

    configurations = parse_makefile(makefile_path)

    if not configurations:
        print("No configurations found in the Makefile. Exiting.", file=sys.stderr)
        conn.close()
        return

    for config in configurations:
        process_binary(config, conn, cursor, project_root)

    conn.close()
    print("\All tasks completed. Database is saved at 'symbols.db'.")


if __name__ == "__main__":
    main()
