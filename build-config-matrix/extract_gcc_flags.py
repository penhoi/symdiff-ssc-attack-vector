import subprocess
import re
import json
from collections import defaultdict

def get_gcc_help_topics():
    """
    Runs `gcc --help` to discover all available help topics (e.g., common, C++, optimizers).
    """
    try:
        # We query for a non-existent topic to get the list of available ones.
        result = subprocess.run(
            ["gcc", "--help=foo"],
            capture_output=True,
            text=True,
            check=False # We expect an error
        )
        # stderr contains the list of topics on many systems
        output = result.stdout + result.stderr
        
        # Regex to find "--help=<topic>"
        topics = re.findall(r'--help=([\w\+-]+)', output)
        
        if not topics:
            # A fallback for some gcc versions
            topics = ['common', 'C', 'C++', 'optimizers', 'warnings', 'developer', 'target', 'params']
            print("Could not dynamically find topics, using a default list.")
        else:
            print(f"Discovered help topics: {topics}")
            
        return sorted(list(set(topics)))

    except FileNotFoundError:
        print("Error: 'gcc' command not found. Please ensure GCC is installed and in your PATH.")
        return []

def extract_gcc_options(topics):
    """
    Extracts all options and their descriptions from the given GCC help topics.
    """
    all_options = {}
    option_regex = re.compile(r'^\s+(-[\w\-=,.[\]]+(?:\[=\S+\])?)\s{2,}(.*)')

    for topic in topics:
        print(f"Extracting options from '--help={topic}'...")
        try:
            result = subprocess.run(
                ["gcc", f"--help={topic}"],
                capture_output=True,
                text=True,
                check=True
            )
            for line in result.stdout.splitlines():
                match = option_regex.match(line)
                if match:
                    # An option can have multiple aliases, e.g., -std=, --std=
                    # We process the first one as the canonical name.
                    option_key = match.group(1).split(',')[0].strip()
                    description = match.group(2).strip()
                    
                    if option_key not in all_options:
                        all_options[option_key] = description

        except (subprocess.CalledProcessError, FileNotFoundError) as e:
            print(f"Warning: Could not execute 'gcc --help={topic}': {e}")
            
    return all_options

def classify_option(option, description):
    """
    Classifies a single GCC option into a category based on its name and description.
    The order of checks is important (from most specific to most general).
    """
    desc_lower = description.lower()
    
    if option in ['-c', '-S', '-E']:
        return "BuildStageControl"
    if option.startswith('-fvisibility') or 'symbol visibility' in desc_lower:
        return "VisibilityAndABI"
    if option in ['-fPIC', '-fpic', '-fPIE', '-fpie']:
        return "VisibilityAndABI"
    if option.startswith(('-shared', '-static', '-pie')):
        return "Linking"
    if option.startswith(('-l', '-L', '-Wl,')):
        return "Linking"
    if option.startswith('-fsanitize'):
        return "Sanitizers"
    if option.startswith('-g'):
        return "Debugging"
    if option.startswith('-O') or option.startswith('-f') or 'optimize' in desc_lower or 'optimization' in desc_lower:
        return "Optimization"
    if option.startswith(('-D', '-U', '-I')):
        return "Preprocessing"
    if option.startswith('-m'):
        return "TargetSpecific"
    if option.startswith('-W'):
        return "Warnings"
        
    return "Other"

def main():
    """
    Main function to run the extraction, classification, and save to JSON.
    """
    topics = get_gcc_help_topics()
    if not topics:
        return

    unique_options = extract_gcc_options(topics)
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

    output_filename = "gcc_options.json"
    with open(output_filename, "w") as f:
        json.dump(classified_options, f, indent=4)

    print(f"\nSuccessfully saved classified GCC options to '{output_filename}'")

if __name__ == "__main__":
    main()
