import tkinter as tk
from tkinter import messagebox
import json

# This is the complete master configuration with all axes.
# The GUI will dynamically create a checkbox for each key (except 'compiler').
MASTER_CONFIG_SPACE = {
    "compiler": ["gcc", "clang"],
    "optimization_level": [
        {"flags": ["-O0"], "compilers": ["gcc", "clang"]},
        {"flags": ["-O2"], "compilers": ["gcc", "clang"]},
        {"flags": ["-O3"], "compilers": ["gcc", "clang"]},
        {"flags": ["-Os"], "compilers": ["gcc", "clang"]},
        {"flags": ["-Ofast"], "compilers": ["gcc", "clang"]},
        {"flags": ["-Og"], "compilers": ["gcc", "clang"]},
    ],
    "build_method": [
        {"name": "separated", "flags": [], "compilers": ["gcc", "clang"]},
        {"name": "combined", "flags": [], "compilers": ["gcc", "clang"]},
    ],
    "link_mode": [
        {"name": "executable", "flags": [], "compilers": ["gcc", "clang"]},
        {"name": "shared", "flags": ["-shared"], "compilers": ["gcc", "clang"]},
        {"name": "executable_with_lib", "flags": [], "compilers": ["gcc", "clang"]},
    ],
    "position_independence": [
        {"flags": [], "compilers": ["gcc", "clang"]},
        {"flags": ["-fPIE"], "compilers": ["gcc", "clang"]},
        {"flags": ["-fPIC"], "compilers": ["gcc", "clang"]},
    ],
    "lto_mode": [
        {"flags": [], "compilers": ["gcc", "clang"]},
        {"flags": ["-flto"], "compilers": ["gcc", "clang"]},
        {"flags": ["-flto=thin"], "compilers": ["clang"]},
    ],
    "visibility": [
        {"flags": [], "compilers": ["gcc", "clang"]},
        {"flags": ["-fvisibility=hidden"], "compilers": ["gcc", "clang"]},
    ],
    "sanitizer": [
        {"flags": [], "compilers": ["gcc", "clang"]},
        {"flags": ["-fsanitize=address"], "compilers": ["gcc", "clang"]},
        {"flags": ["-fsanitize=thread"], "compilers": ["gcc", "clang"]},
        {"flags": ["-fsanitize=undefined"], "compilers": ["gcc", "clang"]},
        {"flags": ["-fsanitize=vptr"], "compilers": ["gcc", "clang"]},  # C++ specific
    ],
    "misc_options": [
        {"flags": [], "compilers": ["gcc", "clang"]},
        {"flags": ["-fno-common"], "compilers": ["gcc", "clang"]},
        {
            "flags": ["-ffunction-sections", "-fdata-sections", "-Wl,--gc-sections"],
            "compilers": ["gcc", "clang"],
        },
        # Disabling RTTI removes typeinfo and some vtable-related symbols.
        {"flags": ["-fno-rtti"], "compilers": ["gcc", "clang"]},
        # Stack protectors add symbols like __stack_chk_fail.
        {"flags": ["-fstack-protector-strong"], "compilers": ["gcc", "clang"]},
    ],
}


class ConfigGeneratorApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Configuration Space Generator")

        self.vars = {}

        # --- Create GUI Elements ---
        main_frame = tk.Frame(root, padx=15, pady=15)
        main_frame.pack()

        # --- Source File Entries ---
        src_frame = tk.Frame(main_frame)
        src_frame.pack(anchor="w", pady=(0, 15), fill="x")

        tk.Label(src_frame, text="Main Source File:").grid(
            row=0, column=0, sticky="w", pady=2
        )
        self.main_src_entry = tk.Entry(src_frame)
        self.main_src_entry.insert(0, "main.cpp")
        self.main_src_entry.grid(row=0, column=1, sticky="ew")

        tk.Label(src_frame, text="Library Source File:").grid(
            row=1, column=0, sticky="w", pady=2
        )
        self.lib_src_entry = tk.Entry(src_frame)
        self.lib_src_entry.insert(0, "auxi.cpp")
        self.lib_src_entry.grid(row=1, column=1, sticky="ew")

        src_frame.grid_columnconfigure(1, weight=1)  # Make entry fields expand

        # --- Axes Selection ---
        tk.Label(main_frame, text="Select Configuration Axes to Include:").pack(
            anchor="w", pady=(0, 10)
        )

        for axis_name in MASTER_CONFIG_SPACE:
            if (
                axis_name == "compiler"
            ):  # The compiler axis is mandatory and not selectable
                continue

            self.vars[axis_name] = tk.BooleanVar(value=True)
            cb = tk.Checkbutton(
                main_frame, text=axis_name, variable=self.vars[axis_name]
            )
            cb.pack(anchor="w")

        generate_button = tk.Button(
            main_frame, text="Generate config_space.json", command=self.generate_json
        )
        generate_button.pack(pady=(20, 5))

    def generate_json(self):
        # Start with the source file configuration
        selected_config_space = {
            "main_src": self.main_src_entry.get(),
            "lib_src": self.lib_src_entry.get(),
            "compiler": MASTER_CONFIG_SPACE["compiler"],  # Always include compiler
        }

        for axis_name, var in self.vars.items():
            if var.get():
                selected_config_space[axis_name] = MASTER_CONFIG_SPACE[axis_name]

        try:
            with open("config_space.json", "w") as f:
                json.dump(selected_config_space, f, indent=4)

            messagebox.showinfo(
                "Success", "config_space.json has been generated successfully!"
            )
            self.root.destroy()
        except IOError as e:
            messagebox.showerror("Error", f"Failed to write file: {e}")


if __name__ == "__main__":
    root = tk.Tk()
    app = ConfigGeneratorApp(root)
    root.mainloop()
