import pytest
import os
import sqlite3
import shutil
from pathlib import Path
import sys

# Make the functions from your main script available for import
sys.path.append(os.path.join(os.path.dirname(__file__), ".."))
from symbol_extractor import parse_makefile, setup_database, process_binary


# --- Test Cases ---
def test_parse_sample_makefile(test_project):
    """
    Tests parsing of the user-provided sample.mk file.
    """
    makefile_path = test_project / "sample.mk"
    configs = parse_makefile(str(makefile_path))

    # Assertions
    assert len(configs) == 2, "Should find two configurations in sample.mk"

    # [cite_start]Check data from the first configuration [cite: 1]
    config1 = configs[0]
    assert config1["name"] == "config_1"
    assert config1["compiler"] == "g++"
    assert config1["binary_path"] == "build/config_1/main"
    assert config1["misc_options"] == "default"
    print(config1)

    # [cite_start]Check data from the second configuration [cite: 2]
    config2 = configs[1]
    assert config2["name"] == "config_2"
    assert config2["misc_options"] == "-fno-common"
    assert config2["binary_path"] == "build/config_2/main"


def test_symbol_extraction_and_db_storage(test_project):
    """
    Tests the end-to-end process of symbol extraction and database storage
    using the provided 'binary' file.
    """
    # The database will be created inside the temporary directory
    db_path = test_project / "test_symbols.db"

    # 1. Setup a clean database for the test
    conn, cursor = setup_database(str(db_path))

    # 2. Define the configuration details for the binary we've set up
    test_config = {
        "name": "config_1",
        "compiler": "g++",
        "optimization_level": "-O0",
        "binary_path": "binary",  # Path relative to the project root
    }

    # 3. Run the processing function
    # The 'test_project' fixture provides the temporary project root path.
    process_binary(test_config, conn, cursor, str(test_project))

    # 4. Verify that the results were stored correctly in the database
    cursor.execute("SELECT name FROM symbols")
    symbol_rows = cursor.fetchall()

    # Verify the number of symbols found
    assert (
        len(symbol_rows) == 42
    ), "Should find and store exactly 42 symbols containing 'SYM_'"

    # Create a set for efficient lookup
    db_symbol_names = {row[0] for row in symbol_rows}

    # Verify that specific, known symbols were extracted
    assert "_ZTV8SYM_Base" in db_symbol_names
    assert "g_SYM_derived_instance_main" in db_symbol_names

    conn.close()


if __name__ == "__main__":
    project_root = Path.cwd()
    test_parse_sample_makefile(project_root)
    test_symbol_extraction_and_db_storage(project_root)
