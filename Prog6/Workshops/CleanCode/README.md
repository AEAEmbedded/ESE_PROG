# Clean Code & MISRA C++ Workshop

**HAN University of Applied Sciences**
**Software Engineering - Programming 6**
**Johan Korten - v1.1 2026 (2026-2027)**

---

## Workshop Overview

This workshop teaches you how to write clean, maintainable, and safe C++ code following industry-standard guidelines. You'll learn to identify code smells, apply MISRA C++ rules, and use automated tools to improve code quality.

This is workshop 4 of Programming 6 (period 2, 2026-2027), after CMake, Unit Testing and Commenting and before Patterns & Architecture and Zephyr.

> **Disclaimer.** The checkers in this workshop (`MisraChecker/`, `SmellScanner/`, `JSF/jsf_av_checker.py`
> and the VS Code extension) are an educational case study and are not for commercial use. They are
> regex-based approximations without type or data-flow analysis, not compliance tools, and give no
> evidence of MISRA or JSF conformance. See `vscode-extension/LICENSE`.

---

## 📦 Repository

**GitHub:** [https://github.com/AEAEmbedded/ESE_PROG](https://github.com/AEAEmbedded/ESE_PROG)

**Workshop Location:**
```
https://github.com/AEAEmbedded/ESE_PROG/tree/main/Prog6/Workshops/CleanCode
```

### Getting the Code

```bash
git clone https://github.com/AEAEmbedded/ESE_PROG.git
cd ESE_PROG/Prog6/Workshops/CleanCode/MISRA_CPP_23
```

---

### Learning Objectives

By the end of this workshop, you will be able to:
- ✅ Identify common code smells in C++ code
- ✅ Apply MISRA C++ 2023 guidelines
- ✅ Write clean, maintainable code following best practices
- ✅ Use automated code smell detection tools
- ✅ Refactor problematic code to meet quality standards
- ✅ Understand the importance of code quality in professional development

### Prerequisites

- Basic C++ programming knowledge
- Understanding of object-oriented programming
- Familiarity with compilation and build processes
- Text editor or IDE

---

## Workshop Structure

```
CleanCode/
├── README.md                    # This file - Workshop overview
├── Keynotes/                    # Presentation materials
│   ├── Workshop Clean Code 2026.key   # Keynote (macOS)
│   ├── Workshop Clean Code 2026.pdf   # PDF (universal)
│   └── Workshop Clean Code 2026.pptx  # PowerPoint (Windows)
├── JSF/                        # JSF AV C++ Coding Standards (Lockheed Martin, 2005)
│   ├── JSF-AV-rules.pdf        # The public PDF
│   ├── JSF-AV-rules.md         # Same text as Markdown (one heading per AV Rule)
│   ├── convert_pdf_to_md.py    # Regenerates the Markdown from the PDF (needs pdftotext)
│   └── jsf_av_checker.py       # Pattern-based checker for ~80 JSF rules
├── vscode-extension/           # VS Code extension: MISRA + JSF findings inline (releases/*.vsix)
└── MISRA_CPP_23/               # Workshop materials
    ├── MISRA Rules/            # MISRA C++ 2023 reference
    │   └── MISRA_CPP_2023.md
    ├── Example/                # Example code with violations
    │   ├── our_wonderful_code.cpp
    │   └── serialisation.cpp   # reinterpret_cast vs memcpy vs std::bit_cast (JSF 182 / MISRA 8.2.5)
    ├── MoreCode/               # Additional practice examples
    │   ├── rgtData/
    │   ├── algemeen/
    │   └── RGT.cmake
    ├── SmellScanner/           # Code smell detection tool
    │   ├── code_smell_scanner.py
    │   ├── CODE_SMELL_SCANNER_README.md
    │   ├── CODE_SMELL_SCANNER_GUIDE.md
    │   └── CODE_SMELL_QUICK_START.md
    ├── MisraChecker/           # Pattern-based MISRA C++:2023 checker
    │   ├── misra_cpp_checker_complete.py
    │   ├── misra_rules.txt     # Rule database (id, category, headline)
    │   ├── IGNORED_RULES_DOCUMENTATION.md
    │   └── README.md
    ├── scan_configurable.py    # MISRA scan of a directory -> Markdown report
    └── scan_all_and_summarize.py  # MISRA scan of a directory -> per-file text reports
```

All Python tools use only the standard library (Python 3.8 or newer). Run them from the
`MISRA_CPP_23/` directory, as in the examples below. Setting up a virtual environment first is
described under [Tools Setup](#tools-setup).

---

## Part 1: Code Smells

### What are Code Smells?

Code smells are indicators of poor code quality that suggest deeper problems. They don't necessarily mean the code doesn't work, but they make it:
- Harder to understand
- Harder to maintain
- More prone to bugs
- Difficult to extend

### Common Code Smells Covered

#### 🔴 Critical Severity
- **Missing destructors** - Memory leaks waiting to happen
- **Goto statements** - Unstructured control flow
- **Uninitialized variables** - Undefined behavior

#### 🟡 Major Severity
- **Long methods** - Methods doing too much
- **God objects** - Classes with too many responsibilities
- **Deep nesting** - Complex, hard-to-follow logic
- **Missing const** - Lack of immutability guarantees

#### 🔵 Minor Severity
- **Magic numbers** - Unexplained literal values
- **Long parameter lists** - Too many function parameters
- **Inconsistent naming** - Poor code readability

### Example: Spotting Code Smells

Look at `Example/our_wonderful_code.cpp`:

```cpp
class SensorArray {
    int* data;
    int size;
public:
    SensorArray(int s) {
        size = s;
        data = new int[size];  // ❌ Missing destructor - memory leak!
    }

    int getValue(int index) {  // ❌ Missing const
        return data[index];     // ❌ No bounds checking
    }

    void process() {
        int result;             // ❌ Uninitialized variable
        for (int i = 0; i <= size; i++) {  // ❌ Off-by-one error
            if (data[i] < 0)
                goto error;     // ❌ Goto statement!
            result = data[i] * 2;  // ❌ Magic number
        }
        return;
    error:                      // ❌ Error handling with goto
        result = -1;            // ❌ Magic number
    }
};

void main() {  // ❌ Should be 'int main()'
    SensorArray sensors(MAX_SENSORS);
    sensors.process();
}  // ❌ Memory leak - destructor never called
```

**How many code smells can you find?**

---

## Part 2: MISRA C++ Guidelines

### What is MISRA C++?

MISRA (Motor Industry Software Reliability Association) C++ is a set of coding guidelines designed to ensure:
- **Safety** - Avoid undefined behavior
- **Security** - Prevent common vulnerabilities
- **Portability** - Code works across platforms
- **Maintainability** - Code is easy to understand and modify

### MISRA C++ 2023

This workshop uses the latest MISRA C++ 2023 standard. Key improvements:
- Updated for modern C++ (C++17/20)
- Better alignment with C++ Core Guidelines
- Focus on zero-overhead abstractions
- Emphasis on RAII and modern idioms

### Key MISRA Rules Covered

See `MISRA_CPP_23/MISRA Rules/MISRA_CPP_2023.md` for complete reference.

**Essential rules include:**

- **Rule 3-9-1**: Explicit constructors and destructors
- **Rule 5-0-4**: Use fixed-width integer types (`uint8_t`, `int32_t`)
- **Rule 7-1-1**: Declare methods `const` where appropriate
- **Rule 7-3-1**: No uninitialized variables
- **Rule 16-2-2**: No magic numbers
- **Rule 18-0-3**: Avoid C-style casts

### Checking MISRA Compliance: The MISRA Checker

`MisraChecker/misra_cpp_checker_complete.py` is a pattern-based (regex) checker for MISRA C++:2023.
It is a teaching tool, not a certification tool: it catches the common violations in the examples
and explains which rules it cannot check without a real parser (see
`MisraChecker/IGNORED_RULES_DOCUMENTATION.md`). For professional work you would use a
commercial tool, or at least `cppcheck` and `clang-tidy` (see the slides).

```bash
cd MISRA_CPP_23

# Check one file (summary); -v lists every violation with rule id and line
python3 MisraChecker/misra_cpp_checker_complete.py Example/our_wonderful_code.cpp
python3 MisraChecker/misra_cpp_checker_complete.py Example/our_wonderful_code.cpp -v

# Only Required rules, or only chapter 8 (expressions), or specific rules
python3 MisraChecker/misra_cpp_checker_complete.py Example/our_wonderful_code.cpp --priority REQUIRED
python3 MisraChecker/misra_cpp_checker_complete.py Example/our_wonderful_code.cpp --chapter 8
python3 MisraChecker/misra_cpp_checker_complete.py Example/our_wonderful_code.cpp --rules 6.6.1,9.1.1

# Which rules can this checker not detect, and why?
python3 MisraChecker/misra_cpp_checker_complete.py --show-ignored

# Scan a whole directory and write a Markdown report (default: MISRA_SCAN_REPORT.md)
python3 scan_configurable.py MoreCode/ -o misra_report.md

# Scan a whole directory and write one text report per file into scan_results/
python3 scan_all_and_summarize.py MoreCode/
```

### VS Code Extension: Findings While You Type

`vscode-extension/` contains **HAN Coding Standards**, a small VS Code extension that runs both
checkers on open and save and shows the findings as squiggles and in the Problems panel. Hover a
flagged line for the rule text; the light-bulb offers "Open rule in the standard document" and
"Hide rule in this workspace". The status bar shows which standards are on; click it to switch.

Install: `vscode-extension/releases/han-coding-standards-<version>.vsix` via Extensions,
"..." menu, **Install from VSIX...** (or `code --install-extension <file>.vsix`). Python 3 must be
on the PATH or in a `.venv` in your workspace. The checkers and rule documents are bundled, so it
also works on code outside this repository. Settings are under `hanCodingStandards.*`
(for example `jsf.skipStyle`, `enabledStandards`, `pythonPath`). See `vscode-extension/README.md`
for the design: each standard is a strategy behind one `CodingStandard` interface.

### Static Analysis with cppcheck and clang-tidy

The slides also use two real static analyzers. Install them once (`brew install cppcheck llvm`
on macOS, `sudo apt install cppcheck clang-tidy` on Debian/Ubuntu; on Windows use the LLVM
installer and the cppcheck installer).

```bash
cd MISRA_CPP_23

# cppcheck: finds the missing destructor / copy constructor / operator= (rule of three),
# the non-explicit constructor and the dead store to 'result'
cppcheck --enable=all --std=c++17 --suppress=missingIncludeSystem Example/our_wonderful_code.cpp

# cppcheck on a whole tree; give it the include directories
cppcheck --enable=warning,style,performance,portability --std=c++17 \
         -I MoreCode/algemeen/h -I MoreCode/rgtData/h MoreCode/

# clang-tidy: the .clang-tidy file in this directory selects the C++ Core Guidelines,
# bugprone, cert, misc, modernize and readability checks
clang-tidy Example/our_wonderful_code.cpp -- -std=c++17
```

clang-tidy compiles the file before it checks it, so on the unmodified example it stops at
`void main()` with a compiler error. That is the point: fix `main` first, run again, and you get
about a dozen findings (macro instead of `constexpr`, member not initialized in the initializer
list, raw owning pointer, pointer arithmetic, `goto`, uninitialized `result`, missing braces).
Compare these with the MISRA checker output: different tool, different rule set, largely the same
underlying problems.

: Other C++ Coding Standards

MISRA is the standard you will meet most often in automotive and medical work, but it is not the only one, and the MISRA documents themselves are not free. It helps to know the alternatives:

| Standard | Origin | Free? | Notes |
|----------|--------|-------|-------|
| **JSF AV C++ Coding Standards** (Rev C, Dec 2005) | Lockheed Martin, for the F-35 Joint Strike Fighter air vehicle software | ✅ [PDF](https://www.stroustrup.com/JSF-AV-rules.pdf) | 221 rules, each with a rationale. Uses *shall* (mandatory, verified), *will* (mandatory, not verified) and *should* (advisory) instead of MISRA's Mandatory / Required / Advisory. Written for C++98/03, so no modern C++, but the reasoning still holds and many rules map directly onto MISRA rules. |
| **AUTOSAR C++14** | Automotive (AUTOSAR consortium) | ✅ | Guidelines for C++14 in automotive; merged into MISRA C++:2023. |
| **SEI CERT C++** | Carnegie Mellon Software Engineering Institute | ✅ [Online](https://wiki.sei.cmu.edu/confluence/pages/viewpage.action?pageId=88046682) | Security-oriented: undefined behaviour, memory safety, concurrency. |
| **C++ Core Guidelines** | Stroustrup & Sutter, ISO C++ | ✅ [Online](https://isocpp.github.io/CppCoreGuidelines/) | Modern C++ (C++17/20) best practices; many checks are available in clang-tidy (`cppcoreguidelines-*`). |

**Why JSF is worth a look:** it is the one safety-critical standard you can actually read in full for free. Pick a JSF rule (for example AV Rule 1, "Any one function (or method) will contain no more than 200 logical source lines of code"), find the matching MISRA C++:2023 rule, and compare the rationale. The full text is in this repository as [`JSF/JSF-AV-rules.md`](JSF/JSF-AV-rules.md) (one heading per rule, so "AV Rule 71" is searchable) next to the PDF.

**Teacher notes:** [`JSF/JSF_FINDINGS_MoreCode.md`](JSF/JSF_FINDINGS_MoreCode.md) lists the JSF findings in `MoreCode/` that are worth class time, and a table of where JSF and MISRA C++:2023 disagree.

**JSF checker:** `JSF/jsf_av_checker.py` is the JSF counterpart of the MISRA checker: a regex tool that implements about 80 of the 221 rules and quotes the rule text from the Markdown. Several JSF rules go the other way than MISRA C++:2023, which makes a nice discussion (AV Rule 175 wants `0` instead of `NULL`, MISRA wants `nullptr`; AV Rule 208 forbids exceptions; AV Rule 209 forbids `int`, `float` and `double` in favour of sized typedefs; AV Rule 126 forbids `/* */` comments).

```bash
cd MISRA_CPP_23

# One file, every finding with the rule text
python3 ../JSF/jsf_av_checker.py Example/our_wonderful_code.cpp -v

# A directory; --skip-style drops the section 4.9 rules (naming, brace placement, tabs, line length),
# which otherwise dominate any code that was not written to JSF style
python3 ../JSF/jsf_av_checker.py MoreCode/ --skip-style

# Only the mandatory, verified rules; or specific rules; or the list of implemented rules
python3 ../JSF/jsf_av_checker.py MoreCode/ --type shall
python3 ../JSF/jsf_av_checker.py MoreCode/ -v --rules 59,189,208
python3 ../JSF/jsf_av_checker.py MoreCode/ --skip-style --by-rule   # every finding listed under its rule
python3 ../JSF/jsf_av_checker.py --list
```

---

## Part 3: Code Smell Scanner Tool

### Overview

The Code Smell Scanner is a Python-based tool that automatically detects code quality issues in C++ files.

### Quick Start

```bash
# Run from the workshop materials directory
cd MISRA_CPP_23

# Scan a single file
python3 SmellScanner/code_smell_scanner.py MoreCode/rgtData/RGTData.cpp

# Scan entire directory
python3 SmellScanner/code_smell_scanner.py MoreCode/

# Detailed report
python3 SmellScanner/code_smell_scanner.py MoreCode/ -v

# Extra details with code snippets
python3 SmellScanner/code_smell_scanner.py MoreCode/ -vv
```

Note: `Example/our_wonderful_code.cpp` is a *MISRA* example. The code smell scanner finds nothing
in it (it is too short for the smell heuristics); use the MISRA checker from Part 2 on that file.

### Scanner Features

✅ **Detects:**
- Magic numbers
- Long methods (>50 lines)
- Deep nesting (>4 levels)
- Long parameter lists (>5 parameters)
- Missing destructors
- Goto statements
- Uninitialized variables
- Missing const qualifiers
- C-style casts

✅ **Provides:**
- Severity ratings (Critical/Major/Minor)
- File and line number references
- Code snippets showing violations
- Summary statistics
- Actionable recommendations

### Verbosity Levels

**Level 0: Summary (default)**
```bash
python3 SmellScanner/code_smell_scanner.py MoreCode/
```
Shows total counts and breakdown by severity/type

**Level 1: File Details (-v)**
```bash
python3 SmellScanner/code_smell_scanner.py MoreCode/ -v
```
Lists all issues with file names and line numbers

**Level 2: Code Snippets (-vv)**
```bash
python3 SmellScanner/code_smell_scanner.py MoreCode/ -vv
```
Shows actual code causing each violation

### Documentation

Detailed guides available in `MISRA_CPP_23/SmellScanner/`:
- **CODE_SMELL_QUICK_START.md** - Get started in 30 seconds
- **CODE_SMELL_SCANNER_GUIDE.md** - Complete usage guide
- **CODE_SMELL_SCANNER_README.md** - Technical documentation

---

## Part 4: Hands-On Exercises

### Exercise 1: Identify MISRA Violations and Code Smells

**Task:** Analyze `Example/our_wonderful_code.cpp`

1. Read the code manually
2. List all MISRA violations and code smells you can find (aim for 5 of each; which ones overlap?)
3. Run the MISRA checker to verify:
   ```bash
   cd MISRA_CPP_23
   python3 MisraChecker/misra_cpp_checker_complete.py Example/our_wonderful_code.cpp -v
   ```
4. Compare your findings with the checker results. What did it miss? What did you miss?

**Questions:**
- Which violations are most critical?
- What could go wrong at runtime?
- How would you fix each issue?

### Exercise 2: Refactor Bad Code

**Task:** Fix all violations in `our_wonderful_code.cpp`

Create a new file `our_wonderful_code_fixed.cpp` that:
- ✅ Has proper RAII (destructor, or use `std::vector`)
- ✅ Uses const where appropriate
- ✅ Eliminates goto statements
- ✅ Initializes all variables
- ✅ Replaces magic numbers with named constants
- ✅ Has proper error handling
- ✅ Uses `int main()` not `void main()`

**Verify your solution:**
```bash
python3 MisraChecker/misra_cpp_checker_complete.py Example/our_wonderful_code_fixed.cpp -v
python3 SmellScanner/code_smell_scanner.py Example/our_wonderful_code_fixed.cpp -vv
```
Goal: Zero violations, zero code smells!

### Exercise 3: Scan Real Code

**Task:** Analyze code in `MoreCode/` directory

1. Run summary scans (code smells and MISRA):
   ```bash
   python3 SmellScanner/code_smell_scanner.py MoreCode/
   python3 scan_configurable.py MoreCode/ -o misra_report.md
   ```

2. Analyze the results:
   - How many total code smells?
   - Which severity is most common?
   - Which files have the most issues?

3. Pick one file and refactor it to reduce smells by 50%

4. Verify improvement:
   ```bash
   python3 SmellScanner/code_smell_scanner.py MoreCode/[your_file] -vv
   python3 MisraChecker/misra_cpp_checker_complete.py MoreCode/[your_file] -v
   ```

### Exercise 4: Write Clean Code From Scratch

**Task:** Implement a new class following all guidelines

Create a `TemperatureSensor` class that:
- Reads temperature values
- Validates input ranges
- Filters outliers
- Follows MISRA C++ rules
- Has zero code smells

**Requirements:**
- Use RAII
- Use const correctness
- Use fixed-width types
- No magic numbers
- Proper error handling
- Well-documented

**Template:**
```cpp
#include <cstdint>
#include <vector>

/// @brief Temperature sensor with data validation
class TemperatureSensor {
public:
    TemperatureSensor();
    ~TemperatureSensor() = default;

    // Add your methods here

private:
    static constexpr float MIN_TEMP = -40.0F;
    static constexpr float MAX_TEMP = 85.0F;

    // Add your members here
};
```

---

## Part 5: Best Practices

### The Clean Code Principles

#### 1. **Meaningful Names**
```cpp
// ❌ Bad
int d;  // elapsed time in days

// ✅ Good
int elapsedTimeInDays;
```

#### 2. **Functions Should Do One Thing**
```cpp
// ❌ Bad - does too much
void processAndSaveData() {
    readSensor();
    validateData();
    filterData();
    saveToFile();
    sendToServer();
}

// ✅ Good - single responsibility
void processData() {
    SensorData data = readSensor();
    validateData(data);
    return filterData(data);
}
```

#### 3. **Don't Repeat Yourself (DRY)**
```cpp
// ❌ Bad - repetition
float tempC1 = (tempF1 - 32) * 5 / 9;
float tempC2 = (tempF2 - 32) * 5 / 9;

// ✅ Good - reusable function
float fahrenheitToCelsius(float tempF) {
    static constexpr float FAHRENHEIT_OFFSET = 32.0F;
    static constexpr float CONVERSION_RATIO = 5.0F / 9.0F;
    return (tempF - FAHRENHEIT_OFFSET) * CONVERSION_RATIO;
}
```

#### 4. **RAII - Resource Acquisition Is Initialization**
```cpp
// ❌ Bad - manual memory management
class Buffer {
    char* data;
public:
    Buffer(int size) { data = new char[size]; }
    void cleanup() { delete[] data; }  // Easy to forget!
};

// ✅ Good - automatic cleanup
class Buffer {
    std::vector<char> data;
public:
    Buffer(int size) : data(size) {}
    // Destructor automatic, no memory leaks!
};
```

#### 5. **Const Correctness**
```cpp
// ❌ Bad - missing const
class Sensor {
    float value;
public:
    float getValue() { return value; }  // Can modify object!
};

// ✅ Good - explicit const
class Sensor {
    float value;
public:
    float getValue() const { return value; }  // Read-only
};
```

---

## Part 6: MISRA Compliance Checklist

Use this checklist when writing C++ code:

### Memory Management
- [ ] All classes with `new` have destructors (or use RAII)
- [ ] No manual `new`/`delete` (use smart pointers or containers)
- [ ] No memory leaks (verified with tools)

### Type Safety
- [ ] Use fixed-width types (`uint8_t`, `int32_t`)
- [ ] No C-style casts (use `static_cast`, etc.)
- [ ] No implicit conversions

### Initialization
- [ ] All variables initialized before use
- [ ] Member variables initialized in constructor
- [ ] Use initialization lists where appropriate

### Functions
- [ ] Methods marked `const` where appropriate
- [ ] No more than 5 parameters
- [ ] No more than 50 lines per function

### Control Flow
- [ ] No `goto` statements
- [ ] Maximum nesting depth of 4
- [ ] No fall-through in switch statements (use `[[fallthrough]]` if intentional)

### Constants
- [ ] No magic numbers (use named constants)
- [ ] Use `constexpr` for compile-time constants
- [ ] Constants use UPPERCASE or clear names

### Error Handling
- [ ] No error codes (use exceptions or error objects)
- [ ] Validate all inputs
- [ ] Handle all error conditions

---

## Part 7: Common Violations and Fixes

### Violation 1: Missing Destructor
```cpp
// ❌ Violation
class Buffer {
    char* data;
public:
    Buffer(int size) { data = new char[size]; }
    // Missing destructor - memory leak!
};

// ✅ Fix 1: Add destructor (Rule of Five)
class Buffer {
    char* data;
public:
    Buffer(int size) : data(new char[size]) {}
    ~Buffer() { delete[] data; }
    Buffer(const Buffer&) = delete;  // Or implement properly
    Buffer& operator=(const Buffer&) = delete;
};

// ✅ Fix 2: Use RAII (Better!)
class Buffer {
    std::vector<char> data;
public:
    Buffer(int size) : data(size) {}
    // Automatic cleanup, no destructor needed
};
```

### Violation 2: Magic Numbers
```cpp
// ❌ Violation
float convertTemp(float f) {
    return (f - 32) * 5 / 9;  // What are 32, 5, 9?
}

// ✅ Fix
float convertTemp(float fahrenheit) {
    static constexpr float FAHRENHEIT_OFFSET = 32.0F;
    static constexpr float CELSIUS_TO_FAHRENHEIT_RATIO = 5.0F / 9.0F;
    return (fahrenheit - FAHRENHEIT_OFFSET) * CELSIUS_TO_FAHRENHEIT_RATIO;
}
```

### Violation 3: Missing Const
```cpp
// ❌ Violation
class Sensor {
    float temperature;
public:
    float getTemperature() {  // Should be const!
        return temperature;
    }
};

// ✅ Fix
class Sensor {
    float temperature;
public:
    float getTemperature() const {  // Read-only method
        return temperature;
    }
};
```

### Violation 4: Goto Statement
```cpp
// ❌ Violation
void process() {
    for (int i = 0; i < 10; i++) {
        if (error)
            goto cleanup;
    }
    return;
cleanup:
    handleError();
}

// ✅ Fix
void process() {
    for (int i = 0; i < 10; i++) {
        if (error) {
            handleError();
            return;
        }
    }
}
```

---

## Workshop Timeline

### Total Duration: 120 minutes (2 hours)

#### Part 1: Introduction (15 min)
- Code quality importance
- Code smells overview
- MISRA C++ introduction

#### Part 2: Theory (20 min)
- Common code smells with examples
- MISRA rules explained
- Clean code principles

#### Part 3: Tool Introduction (15 min)
- Code smell scanner demo
- How to use the tool
- Interpreting results

#### Part 4: Hands-On Practice (40 min)
- Exercise 1: Identify smells (10 min)
- Exercise 2: Refactor code (20 min)
- Exercise 3: Scan real code (10 min)

#### Part 5: Advanced Topics (20 min)
- Best practices discussion
- Real-world examples
- Q&A

#### Part 6: Wrap-up (10 min)
- Key takeaways
- Resources for further learning
- Next steps (Patterns & Architecture workshop)

---

## Additional Resources

### Documentation in This Workshop
- `MISRA_CPP_23/MISRA Rules/MISRA_CPP_2023.md` - Complete MISRA reference
- `MISRA_CPP_23/SmellScanner/CODE_SMELL_SCANNER_GUIDE.md` - Tool guide
- `Keynotes/` - Workshop presentation materials

### External Resources

#### MISRA C++ and Other Standards
- [MISRA C++ Official](https://misra.org.uk/)
- [MISRA C++ 2023 Guidelines](https://misra.org.uk/product/misra-cpp2023/)
- [JSF AV C++ Coding Standards (Lockheed Martin, 2005, free PDF)](https://www.stroustrup.com/JSF-AV-rules.pdf)
- [SEI CERT C++ Coding Standard](https://wiki.sei.cmu.edu/confluence/pages/viewpage.action?pageId=88046682)

#### Clean Code
- "Clean Code" by Robert C. Martin
- [C++ Core Guidelines](https://isocpp.github.io/CppCoreGuidelines/)
- [Google C++ Style Guide](https://google.github.io/styleguide/cppguide.html)

#### Tools
- Static analyzers: Clang-Tidy, Cppcheck
- Dynamic analyzers: Valgrind, AddressSanitizer
- Code formatters: clang-format

---

## Tools Setup

### Code Smell Scanner Requirements

**Python 3.6+** required:
```bash
# Check Python version
python3 --version

# macOS (Homebrew)
brew install python3

# Ubuntu/Debian
sudo apt-get install python3

# Windows
# Download from python.org
```

**No external dependencies required!** All tools use only the Python standard library.

### Virtual Environment (recommended)

Use a virtual environment anyway: it is the normal way to work with Python projects, and on a
Homebrew or recent Linux Python `pip install` outside a venv is refused ("externally-managed-environment")
as soon as you do need a package (for example `lizard` for complexity metrics, or `cpplint`).
The `.venv/` directory is ignored by git.

```bash
cd MISRA_CPP_23

# Create once
python3 -m venv .venv

# Activate (every new terminal)
source .venv/bin/activate          # macOS / Linux
.venv\Scripts\activate             # Windows (cmd / PowerShell)

# Inside the venv, "python" is the venv Python
python --version
python SmellScanner/code_smell_scanner.py MoreCode/

# Optional extras
pip install cpplint lizard

# Leave the venv
deactivate
```

### Running the Scanner

```bash
# From the MISRA_CPP_23 directory
cd MISRA_CPP_23

# Scan single file
python3 SmellScanner/code_smell_scanner.py path/to/file.cpp

# Scan directory recursively
python3 SmellScanner/code_smell_scanner.py path/to/directory/

# With verbosity
python3 SmellScanner/code_smell_scanner.py path/to/directory/ -v   # Detailed
python3 SmellScanner/code_smell_scanner.py path/to/directory/ -vv  # Extra detailed
```

---

## Assessment Criteria

Students will be evaluated on:

### Knowledge (40%)
- [ ] Can identify common code smells
- [ ] Understands MISRA C++ principles
- [ ] Knows when to apply specific rules

### Skills (40%)
- [ ] Can use the code smell scanner effectively
- [ ] Can refactor code to eliminate violations
- [ ] Writes clean code from scratch

### Application (20%)
- [ ] Applies principles to real code
- [ ] Makes informed decisions about code quality
- [ ] Can justify refactoring choices

---

## Next Steps

After completing this workshop:

1. **Practice** - Scan and refactor your own code, and the code of your Prog 6 challenge
2. **Patterns & Architecture Workshop** - Design patterns for embedded systems
3. **Zephyr Workshop** - Apply clean code in an RTOS project
4. **Real Projects** - Apply principles to your projects

---

## Troubleshooting

### Scanner Issues

**Problem:** Scanner not finding files
```bash
# Make sure you're in the right directory
cd MISRA_CPP_23

# Use absolute paths if needed
python3 SmellScanner/code_smell_scanner.py /full/path/to/file.cpp
```

**Problem:** Python not found
```bash
# Try python instead of python3
python SmellScanner/code_smell_scanner.py file.cpp

# Or specify full path
/usr/bin/python3 SmellScanner/code_smell_scanner.py file.cpp
```

### Common Questions

**Q: Do I need to fix ALL code smells?**
A: Prioritize by severity. Fix Critical first, then Major, then Minor as time permits.

**Q: Are there exceptions to MISRA rules?**
A: Yes, but they must be justified and documented. Use deviations sparingly.

**Q: Can I use modern C++ features?**
A: Yes! MISRA C++ 2023 embraces modern C++ (C++17/20) when used safely.

---

## Summary

### Key Takeaways

✅ **Code Quality Matters**
- Prevents bugs before they happen
- Makes code maintainable
- Reduces technical debt

✅ **MISRA C++ Provides Guidelines**
- Safety-critical standards
- Industry best practices
- Proven in embedded systems

✅ **Tools Help Enforce Quality**
- Automated detection
- Consistent standards
- Immediate feedback

✅ **Clean Code is Professional Code**
- Required in industry
- Expected by colleagues
- Valued by employers

---

## Questions?

If you have questions during the workshop:
1. Check the documentation in `MISRA_CPP_23/`
2. Ask your instructor
3. Consult the presentation in `Keynotes/`

---

**Write Clean Code!** ✨

---

*This workshop is part of the Software Engineering curriculum at HAN University of Applied Sciences. It builds on the CMake, Unit Testing and Commenting workshops and prepares students for the Patterns & Architecture workshop and professional C++ development.*
