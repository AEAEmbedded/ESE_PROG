# HAN Coding Standards (MISRA C++ & JSF AV) for VS Code

Shows the findings of the Programming 6 workshop checkers inline while you edit C++:

- **MISRA C++:2023** via `MISRA_CPP_23/MisraChecker/misra_cpp_checker_complete.py`
- **JSF AV C++ Coding Standards (2005)** via `JSF/jsf_av_checker.py`

Findings appear as squiggles and in the Problems panel (source "MISRA C++" or "JSF AV"), with the
rule number as a clickable code. Hover a flagged line for the rule headline and rationale; the
light-bulb offers "Open rule in the standard document" and "Hide rule in this workspace".
The status bar shows which standards are on and the number of findings; click it to switch.

## Disclaimer

**Educational case study only, not for commercial use.** This extension and the two checkers were
written for the HAN Programming 6 workshop to show how coding standards work and how a rule-based
checker is built (strategy pattern, SOLID). They are regex-based teaching tools without type or
data-flow analysis: they miss violations and occasionally report false ones. They are **not** a
compliance tool and give no evidence of MISRA or JSF conformance. For real projects use a
qualified tool (for example LDRA, Helix QAC, Parasoft, Axivion, or at least clang-tidy and
cppcheck with a reviewed configuration). Treat every finding as a question to ask about the code,
not as a verdict. License: see `LICENSE` (educational use, no commercial use).

## Install

1. Get `han-coding-standards-<version>.vsix` (built with `npm run package` in this folder).
2. In VS Code: Extensions view, "..." menu, **Install from VSIX...**, or
   `code --install-extension han-coding-standards-<version>.vsix`.
3. Python 3.8+ must be available. The extension uses, in this order: the setting
   `hanCodingStandards.pythonPath`, a `.venv`/`venv` in the workspace folder, `python3` or `python`.

The checker scripts and rule documents are bundled with the extension (`tools/`), so it works on
any C++ file. If the file lives inside a checkout of the workshop (a folder containing
`MISRA_CPP_23/` and `JSF/`), that checkout is used instead, so edits to the checkers are picked up.

## Commands (Command Palette, "HAN Coding Standards")

| Command | What it does |
|---------|--------------|
| Check current file | Run the enabled standards on the active editor |
| Check all C++ files in the workspace folder | Run on every source file (limit: `maxFilesPerFolderCheck`) |
| Choose standards (MISRA / JSF) | Quick pick; also reachable from the status bar |
| Clear findings | Remove all diagnostics |
| Open rule in the standard document | Jumps to the rule in `MISRA_CPP_2023.md` or `JSF-AV-rules.md` |

## Settings

| Setting | Default | Meaning |
|---------|---------|---------|
| `hanCodingStandards.enabledStandards` | `["misra","jsf"]` | Which strategies run |
| `hanCodingStandards.runOn` | `open-and-save` | `save`, `open-and-save` or `manual` |
| `hanCodingStandards.pythonPath` | `""` | Interpreter; empty = auto |
| `hanCodingStandards.workshopRoot` | `""` | Folder with `MISRA_CPP_23/` and `JSF/`; empty = auto |
| `hanCodingStandards.jsf.skipStyle` | `true` | Skip JSF section 4.9 style rules |
| `hanCodingStandards.ignoredRules` | `{}` | Per standard list of rule ids to hide |

## Design

The extension is organised so that a standard can be added without touching the engine:

```
src/
  domain/          Finding, RuleInfo and the CodingStandard strategy interface (no VS Code imports)
  standards/       MisraStandard, JsfStandard (strategies), rule text sources, shared JSON parser,
                   StandardRegistry
  infrastructure/  ProcessRunner (child_process behind an interface), tool and Python locators
  application/     CheckService (runs strategies, filters ignored rules), Settings
  presentation/    DiagnosticsPublisher, RuleHoverProvider, RuleCodeActionProvider, StatusBar
  extension.ts     composition root: builds the graph and wires VS Code events
  test/            node:test unit tests for the VS Code-free parts
```

- **Strategy**: `CodingStandard` = build the command, parse the output, provide rule texts.
- **Single responsibility**: parsing, running, publishing and configuration are separate classes.
- **Open/closed**: a third standard (say CERT C++) is one class plus one `register()` call.
- **Liskov**: both strategies are used only through the interface; the service never checks the id.
- **Interface segregation**: hover and code actions depend on `RuleTextSource`, not on the strategy.
- **Dependency inversion**: `CheckService` depends on the `ProcessRunner` interface; tests inject a fake.

## Develop

```bash
npm install
npm run sync-tools      # copy the checkers and rule documents into tools/
npm run compile
npm test                # unit tests (node:test)
npm run package         # -> han-coding-standards-<version>.vsix
```

Press F5 in VS Code with this folder open to launch an Extension Development Host.
