import tkinter as tk
from tkinter import messagebox
import json

# --- Define Compiler Applicability Vectors ---
# This makes the configuration table below easier to read and maintain.
GCC_ONLY = ["g++"]
CLANG_ONLY = ["clang++"]
GCC_AND_CLANG = ["g++", "clang++"]

# This is the complete master configuration with all axes.
# It now uses the variables above for better readability.
MASTER_CONFIG_SPACE = {
    "compiler": ["g++", "clang++"],
    "optimization_level": [
        {"flags": ["-O0"], "compilers": GCC_AND_CLANG},
        {"flags": ["-O2"], "compilers": GCC_AND_CLANG},
        {"flags": ["-O3"], "compilers": GCC_AND_CLANG},
        {"flags": ["-Os"], "compilers": GCC_AND_CLANG},
        {"flags": ["-Ofast"], "compilers": GCC_AND_CLANG},
        {"flags": ["-Og"], "compilers": GCC_AND_CLANG},
    ],
    "build_method": [
        {"name": "separated", "flags": [], "compilers": GCC_AND_CLANG},
        {"name": "combined", "flags": [], "compilers": GCC_AND_CLANG},
    ],
    "link_mode": [
        {"name": "executable", "flags": [], "compilers": GCC_AND_CLANG},
        {"name": "shared", "flags": ["-shared"], "compilers": GCC_AND_CLANG},
        {"name": "executable_with_lib", "flags": [], "compilers": GCC_AND_CLANG},
    ],
    "position_independence": [
        {"flags": [], "compilers": GCC_AND_CLANG},
        {"flags": ["-fPIE"], "compilers": GCC_AND_CLANG},
        {"flags": ["-fPIC"], "compilers": GCC_AND_CLANG},
    ],
    "lto_mode": [
        {"flags": [], "compilers": GCC_AND_CLANG},
        {"flags": ["-flto"], "compilers": GCC_AND_CLANG},
        {
            "flags": ["-flto=thin"],
            "compilers": CLANG_ONLY,
        },  # Example of a compiler-specific flag
    ],
    "visibility": [
        {"flags": [], "compilers": GCC_AND_CLANG},
        {"flags": ["-fvisibility=hidden"], "compilers": GCC_AND_CLANG},
    ],
    "sanitizer": [
        {"flags": [], "compilers": GCC_AND_CLANG},
        {"flags": ["-fsanitize=address"], "compilers": GCC_AND_CLANG},
        {"flags": ["-fsanitize=thread"], "compilers": GCC_AND_CLANG},
        {"flags": ["-fsanitize=undefined"], "compilers": GCC_AND_CLANG},
        {"flags": ["-fsanitize=vptr"], "compilers": GCC_AND_CLANG},  # C++ specific
    ],
    "misc_options": [
        {"flags": [], "compilers": GCC_AND_CLANG},
        {"flags": ["-fno-common"], "compilers": GCC_AND_CLANG},
        {
            "flags": ["-ffunction-sections", "-fdata-sections", "-Wl,--gc-sections"],
            "compilers": GCC_AND_CLANG,
        },
        # Disabling RTTI removes typeinfo and some vtable-related symbols.
        #{"flags": ["-fno-rtti"], "compilers": GCC_AND_CLANG},
        # Stack protectors add symbols like __stack_chk_fail.
        {"flags": ["-fstack-protector-strong"], "compilers": GCC_AND_CLANG},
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

        src_frame.grid_columnconfigure(1, weight=1)

        # --- Axes Selection ---
        tk.Label(main_frame, text="Select Configuration Axes to Include:").pack(
            anchor="w", pady=(0, 10)
        )

        for axis_name in MASTER_CONFIG_SPACE:
            if axis_name == "compiler":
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
        selected_config_space = {
            "main_src": self.main_src_entry.get(),
            "lib_src": self.lib_src_entry.get(),
            "compiler": MASTER_CONFIG_SPACE["compiler"],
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
