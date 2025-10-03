import itertools
import json
import os
import sys
import argparse

# --- Constants ---
CONFIG_FILENAME = "config_space.json"
MAKEFILE_NAME = "Makefile"
GROUPS_FILENAME = "groups.json"


def generate_makefile_and_groups(
    main_src,
    lib_src,
    config_space,
    library_exists,
    makefile_path,
    groups_output_path,
    source_dir,
):
    """
    Generates a Makefile for parallel execution and a JSON group manifest.
    """

    config_id = 0
    compilers_to_test = config_space.get("compiler", [])

    makefile_targets = []  # To store the text of each Makefile target rule
    all_target_names = []  # To store just the names for the 'all' rule

    groups = {}

    print("Generating Makefile targets and grouping configurations...")

    # --- Main Orchestration Loop ---
    for compiler in compilers_to_test:
        temp_space = {}
        for axis, options in config_space.items():
            if axis == "compiler":
                continue
            applicable_options = [
                opt for opt in options if compiler in opt.get("compilers", [])
            ]
            if applicable_options:
                temp_space[axis] = applicable_options

        param_names = list(temp_space.keys())
        param_values = list(temp_space.values())

        for combo in itertools.product(*param_values):
            config_id += 1
            # Generate the Makefile target rule for this config
            target_rule, config_info = generate_makefile_target(
                config_id, compiler, param_names, combo, main_src, lib_src
            )

            if target_rule and config_info:
                target_name = f"config_{config_id}"
                all_target_names.append(target_name)
                makefile_targets.append(target_rule)

                # --- Grouping Logic ---
                source_group = "with_lib" if library_exists else "standalone"
                link_mode_name = config_info["link_mode"]
                visibility_flags = config_info.get("visibility", "default")
                visibility_key = (
                    visibility_flags.replace("=", "_").replace("-", "")
                    if visibility_flags
                    else "default"
                )
                group_key = f"{source_group}_{link_mode_name}_{visibility_key}"
                groups.setdefault(group_key, []).append(config_info)

    # --- Assemble the Final Makefile ---
    all_target_str = " ".join(all_target_names)
    makefile_content = [
        "# This Makefile was auto-generated for parallel execution.",
        "# To build all configurations, run: make -j <number_of_cores>",
        "",
        "SHELL := /bin/bash",
        f'SOURCE_DIR := "{source_dir}"',
        "",
        ".PHONY: all clean",
        "",
        f"all: {all_target_str}",
        "",
        "\n\n".join(makefile_targets),
        "",
        "clean:",
        "\t@echo 'Cleaning build directory...'",
        "\t@rm -rf build",
    ]

    # --- Write the Makefile and groups.json ---
    try:
        with open(makefile_path, "w", encoding="utf-8") as f:
            f.write("\n".join(makefile_content))
        print(f"\nSuccessfully generated {config_id} configurations.")
        print(f"Makefile saved to '{os.path.abspath(makefile_path)}'")

        with open(groups_output_path, "w", encoding="utf-8") as f:
            json.dump(groups, f, indent=4)
        print(f"Build groups saved to '{os.path.abspath(groups_output_path)}'")
    except IOError as e:
        print(f"\nError writing output files: {e}")


def generate_makefile_target(cid, compiler, param_names, combo, main_src, lib_src):
    """
    Translates a configuration into a Makefile target rule string.
    """
    config_details = {"config_id": cid, "compiler": compiler}
    axis_flags = {}
    for i, option_dict in enumerate(combo):
        axis_name = param_names[i]
        config_details[axis_name] = (
            option_dict.get("name") or " ".join(option_dict["flags"]) or "default"
        )
        axis_flags[axis_name] = option_dict.get("flags", [])

    link_mode = config_details.get("link_mode")
    build_method = config_details.get("build_method")

    # --- CONTEXT-AWARE FLAG CONSTRUCTION (THE FIX) ---
    # Separate flags for different stages
    base_flags = [
        flag
        for axis, flags in axis_flags.items()
        if axis not in ["link_mode", "position_independence"]
        for flag in flags
    ]
    pi_flags = axis_flags.get("position_independence", [])

    # 1. Flags for compiling LIBRARY object files (MUST use -fPIC)
    lib_compile_flags = base_flags + ["-fPIC"]

    # 2. Flags for compiling EXECUTABLE object files (use PI flags from config)
    exe_compile_flags = base_flags + pi_flags

    # --- Command Generation ---
    build_dir = f"build/config_{cid}"
    config_details["binary_path"] = (
        f"{build_dir}/libauxi.so" if link_mode == "shared" else f"{build_dir}/main"
    )

    comment = "# " + " / ".join(
        f"{k}='{v}'" for k, v in config_details.items() if k != "config_id"
    )

    recipe = [
        f"\t@echo '--- Building Config {cid}: {compiler} / {config_details.get('optimization_level')} / {link_mode} ---'",
        f"\t@mkdir -p {build_dir}",
    ]

    needs_lib = link_mode in ["shared", "executable_with_lib"]
    needs_exe = link_mode in ["executable", "executable_with_lib"]

    if needs_lib:
        # Flags for linking a .so file must always include -shared
        lib_so_link_flags = " ".join(base_flags + ["-shared"])
        if build_method == "separated":
            recipe.append(
                f"\t{compiler} $(SOURCE_DIR)/{lib_src} -c -o {build_dir}/auxi.o {' '.join(lib_compile_flags)}"
            )
            recipe.append(
                f"\t{compiler} {build_dir}/auxi.o -o {build_dir}/libauxi.so {lib_so_link_flags}"
            )
        else:  # combined
            # Combined build needs compile flags (-fPIC) and link flags (-shared)
            combined_lib_flags = " ".join(lib_compile_flags + ["-shared"])
            recipe.append(
                f"\t{compiler} $(SOURCE_DIR)/{lib_src} -o {build_dir}/libauxi.so {combined_lib_flags}"
            )

    if needs_exe:
        exe_link_flags_list = base_flags + pi_flags
        if link_mode == "executable_with_lib":
            exe_link_flags_list.extend(
                [f"-L{build_dir}", "-lauxi", "-Wl,-rpath,'$$ORIGIN'"]
            )  # Note: $$ORIGIN for Makefiles

        exe_link_flags_str = " ".join(exe_link_flags_list)
        exe_compile_flags_str = " ".join(exe_compile_flags)

        if build_method == "separated":
            recipe.append(
                f"\t{compiler} $(SOURCE_DIR)/{main_src} -c -o {build_dir}/main.o {exe_compile_flags_str}"
            )
            recipe.append(
                f"\t{compiler} {build_dir}/main.o -o {build_dir}/main {exe_link_flags_str}"
            )
        else:
            recipe.append(
                f"\t{compiler} $(SOURCE_DIR)/{main_src} -o {build_dir}/main {exe_link_flags_str}"
            )

    target_name = f"config_{cid}"
    rule = f".PHONY: {target_name}\n{comment}\n{target_name}:\n" + "\n".join(recipe)
    return rule, config_details


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Generate a Makefile and group manifest."
    )
    parser.add_argument(
        "-t", "--target-dir", default=".", help="Directory to save the generated files."
    )
    parser.add_argument(
        "-s",
        "--source-dir",
        default=None,
        help="Directory where source files are located. Defaults to --target-dir.",
    )

    args = parser.parse_args()

    target_dir = args.target_dir
    source_dir = args.source_dir if args.source_dir is not None else target_dir

    script_dir = os.path.dirname(os.path.realpath(__file__))
    config_path = os.path.join(script_dir, CONFIG_FILENAME)

    try:
        with open(config_path, "r", encoding="utf-8") as f:
            full_config = json.load(f)
    except FileNotFoundError:
        sys.exit(f"Error: '{config_path}' not found. Please run GUI generator first.")

    main_src = full_config.pop("main_src", None)
    lib_src = full_config.pop("lib_src", None)
    config_space = full_config

    if not main_src:
        sys.exit(f"Error: 'main_src' not found in '{CONFIG_FILENAME}'.")

    library_path = os.path.join(source_dir, lib_src) if lib_src else ""
    library_exists = bool(library_path and os.path.exists(library_path))

    all_link_modes = config_space.get("link_mode", [])
    if library_exists:
        print(
            f"NOTE: Library source '{library_path}' found. Forcing link modes that use the library."
        )
        config_space["link_mode"] = [
            m for m in all_link_modes if m["name"] in ["shared", "executable_with_lib"]
        ]
    else:
        print(
            "NOTE: Library source not found. Forcing link mode to standalone 'executable'."
        )
        config_space["link_mode"] = [
            m for m in all_link_modes if m["name"] == "executable"
        ]

    if not config_space.get("link_mode"):
        sys.exit(
            "Error: No valid 'link_mode' options remain for the current file structure."
        )

    os.makedirs(target_dir, exist_ok=True)
    makefile_path = os.path.join(target_dir, MAKEFILE_NAME)
    groups_output_path = os.path.join(target_dir, GROUPS_FILENAME)

    generate_makefile_and_groups(
        main_src,
        lib_src,
        config_space,
        library_exists,
        makefile_path,
        groups_output_path,
        source_dir,
    )
