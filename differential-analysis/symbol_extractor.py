#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
Parses a Makefile to find build configurations and their binaries.
Extracts symbols prefixed with "SYM_" from each binary using 'nm'
and stores the results in an SQLite database.
Handles configurations that produce multiple binaries (e.g., an executable and a library).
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
    """
    print(f"Connecting to database at: {db_path}")
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    # To ensure a fresh start, uncomment the following lines
    # cursor.execute("DROP TABLE IF EXISTS symbols")
    # cursor.execute("DROP TABLE IF EXISTS configurations")

    cursor.execute(
        """
    CREATE TABLE IF NOT EXISTS configurations (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL UNIQUE,
        compiler TEXT,
        optimization_level TEXT,
        link_mode TEXT,
        build_method TEXT,
        lto_mode TEXT,
        visibility TEXT,
        sanitizer TEXT,
        misc_options TEXT,
        binary_path TEXT NOT NULL
    )
    """
    )

    cursor.execute(
        """
    CREATE TABLE IF NOT EXISTS symbols (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        config_id INTEGER,
        name TEXT NOT NULL,
        attribute TEXT NOT NULL,
        source_binary TEXT NOT NULL,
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
    """
    if not os.path.exists(makefile_path):
        print(f"Error: Makefile not found at '{makefile_path}'", file=sys.stderr)
        sys.exit(1)

    print(f"\nParsing Makefile: {makefile_path}...")
    configurations = []

    with open(makefile_path, "r", encoding="utf-8") as f:
        lines = [line.strip() for line in f.readlines()]

    for i, line in enumerate(lines):
        if line.startswith(".PHONY:"):
            # Extract the configuration name (e.g., 'config_1')
            config_name_match = re.search(r"\.PHONY: (config_\d+)", line)
            if not config_name_match or i + 1 >= len(lines):
                continue
            config_name = config_name_match.group(1)
            options_line = lines[i + 1]

            if options_line.startswith("#"):
                config_data = {"name": config_name}
                options = re.findall(r"(\w+)='([^']*)'", options_line)
                for key, value in options:
                    config_data[key] = value

                if "binary_path" in config_data:
                    configurations.append(config_data)

    print(f"Found {len(configurations)} build configurations.")
    return configurations


def _extract_and_store_for_one_binary(
    binary_full_path: str, config_id: int, conn: sqlite3.Connection
):
    """
    Helper function to extract symbols from a single binary file and store them.
    """
    if not os.path.exists(binary_full_path):
        print(f"Warning: Binary not found at '{binary_full_path}'. Skipping.")
        return

    binary_name = os.path.basename(binary_full_path)
    print(f"  -> Analyzing symbols in: {binary_name}")

    try:
        command = ["nm", "--dynamic", "--defined-only", binary_full_path]
        result = subprocess.run(command, capture_output=True, text=True, check=True)
    except (subprocess.CalledProcessError, FileNotFoundError) as e:
        print(f"Error running 'nm' on '{binary_full_path}': {e}", file=sys.stderr)
        return

    symbols_to_add = []
    symbol_pattern = re.compile(r"^\S*\s+([A-Za-z])\s+(.*SYM_.*)$")

    for line in result.stdout.splitlines():
        match = symbol_pattern.match(line.strip())
        if match:
            attribute, name = match.groups()
            symbols_to_add.append((config_id, name, attribute, binary_name))

    if symbols_to_add:
        cursor = conn.cursor()
        cursor.executemany(
            "INSERT INTO symbols (config_id, name, attribute, source_binary) VALUES (?, ?, ?, ?)",
            symbols_to_add,
        )
        conn.commit()
        print(f"     Stored {len(symbols_to_add)} symbols from {binary_name}.")
    else:
        print(f"     No 'SYM_' symbols found in {binary_name}.")


def process_configuration(
    config: Dict[str, Any],
    conn: sqlite3.Connection,
    cursor: sqlite3.Cursor,
    project_root: str,
):
    """
    Processes a build configuration, finds all associated binaries, and stores their symbols.
    """
    print(
        f"\nProcessing Config: {config['name']} (link_mode: {config.get('link_mode', 'N/A')})"
    )

    # 1. Insert configuration into the database and get its ID
    try:
        cursor.execute(
            """
        INSERT OR IGNORE INTO configurations (
            name, compiler, optimization_level, link_mode, 
            build_method, lto_mode, visibility, sanitizer, 
            misc_options, binary_path
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
            (
                config.get("name"),
                config.get("compiler"),
                config.get("optimization_level"),
                config.get("link_mode"),
                config.get("build_method"),
                config.get("lto_mode"),
                config.get("visibility"),
                config.get("sanitizer"),
                config.get("misc_options"),
                config.get("binary_path"),
            ),
        )
        config_id = cursor.lastrowid
        if config_id == 0:  # Entry might exist from a previous run
            cursor.execute(
                "SELECT id FROM configurations WHERE name = ?", (config.get("name"),)
            )
            result = cursor.fetchone()
            if result:
                config_id = result[0]
        conn.commit()
    except sqlite3.Error as e:
        print(f"Database error for config '{config['name']}': {e}", file=sys.stderr)
        return

    # 2. Determine the list of binaries to process for this configuration
    binaries_to_process = []
    main_binary_rel_path = config.get("binary_path")

    if main_binary_rel_path:
        main_binary_full_path = os.path.join(project_root, main_binary_rel_path)
        binaries_to_process.append(main_binary_full_path)

        # **NEW**: Check for the special 'executable_with_lib' case
        if config.get("link_mode") == "executable_with_lib":
            binary_dir = os.path.dirname(main_binary_full_path)
            lib_path = os.path.join(binary_dir, "libauxi.so")
            binaries_to_process.append(lib_path)

    # 3. Process each binary found
    for path in binaries_to_process:
        _extract_and_store_for_one_binary(path, config_id, conn)


# --- Main Execution ---
def main():
    parser = argparse.ArgumentParser(
        description="Extracts symbols from binaries defined in a Makefile."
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
        process_configuration(config, conn, cursor, project_root)

    conn.close()
    print("All tasks completed.")


if __name__ == "__main__":
    main()
