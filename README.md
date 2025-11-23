## SymDiff: Unveiling Symbol Visibility Inconsistencies as a Supply Chain Attack Vector


**SymDiff** is an automated framework designed to validate whether C/C++ compilers preserve symbol visibility consistency across different build environments. It addresses the security threat where divergent symbol binding behaviors allow malicious logic to exist in a **Release** build while appearing benign during the auditing of a **Debug** build.



## 📖 Overview



Software supply chain security relies on the assumption that compiled binaries faithfully reflect audited source code. **SymDiff** demonstrates that this assumption is fragile.

By systematically analyzing compiler outputs, SymDiff detects "Build-time Polymorphism"—a phenomenon where specific combinations of compiler options (e.g., optimization levels, linking flags) alter symbol visibility. This allows attackers to inject invisible logic that evades standard source-code auditing.



### Key Capabilities



- **Configuration Matrix Generation:** Automatically constructs a comprehensive set of build permutations based on compiler options.
- **Differential Binary Analysis:** Isolates visibility-induced discrepancies between build artifacts.
- **Compiler Support:** Evaluated and effective on **GCC** and **Clang**.
- **Threat Mitigation:** Identifies inconsistencies that could be weaponized for logic injection.