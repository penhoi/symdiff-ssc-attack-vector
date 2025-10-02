import subprocess
import re
import json
from collections import defaultdict

def extract_clang_options():
    """
    Extracts all options and their descriptions by running `clang --help` and `clang --help-hidden`.
    """
    all_options = {}
    # Regex to capture a Clang option and its description. Handles various formats.
    option_regex = re.compile(r'^\s+(-{1,2}[\w\-<>=]+)\s*(.*)')
    
    # List of commands to run to get all options
    help_commands = [
        ["clang", "--help"],
        ["clang", "--help-hidden"]
    ]

    for cmd in help_commands:
        command_str = ' '.join(cmd)
        print(f"Executing '{command_str}' to extract options...")
        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                check=True
            )
            # A simple state to skip non-option sections (like "OVERVIEW:")
            in_options_section = False
            for line in result.stdout.splitlines():
                # Options start after the "OPTIONS:" header
                if "OPTIONS:" in line:
                    in_options_section = True
                    continue
                
                if not in_options_section or not line.strip().startswith('-'):
                    continue

                match = option_regex.match(line)
                if match:
                    option_key = match.group(1).strip()
                    description = match.group(2).strip()
                    
                    # Don't overwrite existing descriptions, as --help is usually better than --help-hidden
                    if option_key not in all_options:
                        all_options[option_key] = description

        except FileNotFoundError:
            print("Error: 'clang' command not found. Please ensure Clang is installed and in your PATH.")
            return None
        except subprocess.CalledProcessError as e:
            print(f"Warning: Could not execute '{command_str}': {e}")
            
    return all_options

def classify_option(option, description):
    """
    Classifies a single Clang option into a category.
    Order is important: specific checks come before general ones.
    """
    desc_lower = description.lower()
    
    if option in ['-c', '-S', '-E']:
        return "BuildStageControl"
    if option == '--analyze' or option.startswith('-Xanalyzer'):
        return "StaticAnalysis"
    if option.startswith('-fvisibility') or 'symbol visibility' in desc_lower:
        return "VisibilityAndABI"
    if option in ['-fPIC', '-fpic', '-fPIE', '-fpie']:
        return "VisibilityAndABI"
    if option.startswith(('-shared', '-static', '-pie', '-fuse-ld=')):
        return "Linking"
    if option.startswith(('-l', '-L', '-Wl,')):
        return "Linking"
    if option.startswith('-fsanitize'):
        return "Sanitizers"
    if option.startswith('-g') or option == '--debug':
        return "Debugging"
    if option.startswith(('-Xclang', '-cc1', '--driver-mode')):
        return "DriverAndFrontend"
    if option.startswith('-O') or option.startswith('-f') or 'optimize' in desc_lower or 'optimization' in desc_lower:
        return "Optimization"
    if option.startswith(('-D', '-U', '-I')):
        return "Preprocessing"
    if option.startswith(('-m', '--target=')):
        return "TargetSpecific"
    if option.startswith('-W'):
        return "Warnings"
        
    return "Other"

def main():
    """
    Main function to run extraction, classification, and save to JSON.
    """
    unique_options = extract_clang_options()
    if unique_options is None:
        return

    print(f"\nFound {len(unique_options)} unique options.")

    classified_options = defaultdict(list)
    for option, description in unique_options.items():
        category = classify_option(option, description)
        classified_options[category].append({
            "option": option,
            "description": description
        })
    
    # Sort options within each category for consistent output
    for category in classified_options:
        classified_options[category] = sorted(classified_options[category], key=lambda x: x['option'])

    output_filename = "clang_options.json"
    with open(output_filename, "w") as f:
        json.dump(classified_options, f, indent=4)

    print(f"\nSuccessfully saved classified Clang options to '{output_filename}'")

if __name__ == "__main__":
    main()
