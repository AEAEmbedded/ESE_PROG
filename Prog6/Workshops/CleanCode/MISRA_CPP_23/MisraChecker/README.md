# MISRA C++:2023 Checker (teaching tool)

> Educational case study, not for commercial use and not a compliance tool. See `../../vscode-extension/LICENSE`.

`misra_cpp_checker_complete.py` is a single-file, pattern-based checker for MISRA C++:2023.
It needs only Python 3.8+ and the standard library. The rule database (`misra_rules.txt`:
rule id, category, headline) is loaded from this directory, so the script works from any
working directory.

It is a **teaching tool**: regular expressions cannot do type analysis, data-flow analysis or
template instantiation, so some rules are approximated and five rules are deliberately not
checked. Four rules that strictly need semantic analysis (5.13.2, 11.6.2, 15.1.4, 28.6.3) are
covered by a conservative heuristic; their output is marked "(heuristic)" and the exact check is a
compiler flag or clang-tidy check. Run `--show-ignored` or read `IGNORED_RULES_DOCUMENTATION.md`
for the list and the reasons. Do not treat its output as a compliance statement; certification work needs a
commercial MISRA tool.

## Usage

```bash
cd MISRA_CPP_23

python3 MisraChecker/misra_cpp_checker_complete.py Example/our_wonderful_code.cpp        # summary
python3 MisraChecker/misra_cpp_checker_complete.py Example/our_wonderful_code.cpp -v     # every violation
python3 MisraChecker/misra_cpp_checker_complete.py file.cpp --priority REQUIRED          # Mandatory | Required | Advisory
python3 MisraChecker/misra_cpp_checker_complete.py file.cpp --chapter 8                  # one chapter
python3 MisraChecker/misra_cpp_checker_complete.py file.cpp --rules 6.6.1,9.1.1          # specific rules
python3 MisraChecker/misra_cpp_checker_complete.py --show-ignored                        # what it cannot check
```

Directory scans live one level up:

```bash
python3 scan_configurable.py MoreCode/ -o misra_report.md   # Markdown report, same filters as above
python3 scan_all_and_summarize.py MoreCode/                 # one text report per file in scan_results/
```

## Output

Violations are grouped by priority (🔴 Mandatory, 🟡 Required, 🔵 Advisory) with rule id,
line number, the offending line and a short explanation. The report ends with the
implementation coverage: how many of the 178 MISRA C++:2023 guidelines this checker actually
exercised on the given file.

## Files

| File | Purpose |
|------|---------|
| `misra_cpp_checker_complete.py` | The checker (CLI and importable `CompleteMISRAChecker` class) |
| `misra_rules.txt` | Rule database used for ids, categories and headlines |
| `IGNORED_RULES_DOCUMENTATION.md` | The rules that cannot be pattern-matched, and why |
