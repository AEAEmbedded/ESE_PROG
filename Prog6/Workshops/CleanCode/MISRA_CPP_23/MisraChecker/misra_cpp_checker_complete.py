#!/usr/bin/env python3
"""
Educational case study for the HAN Programming 6 workshop; not for commercial use and not a
compliance tool (see ../../vscode-extension/LICENSE).

MISRA C++ 2023 Complete Checker - 95%+ Coverage Implementation
================================================================

Comprehensive MISRA C++ compliance checker implementing 169+ of 178 rules.

Features:
- Pattern-based detection for simple rules
- Stateful analysis for complex rules
- Approximations for semantic rules
- Configurable by priority, chapter, and specific rules

Usage:
    python misra_cpp_checker_complete.py <file.cpp> [options]

Coverage Target: 95%+ (169/178 rules)
"""

import re
import sys
import json
import argparse
from pathlib import Path
from typing import List, Dict, Set, Tuple, Optional
from dataclasses import dataclass
from enum import Enum
from collections import defaultdict


# ============================================================================
# COLOR DEFINITIONS
# ============================================================================

class Color:
    """ANSI color codes for terminal output"""
    RED = '\033[91m'
    GREEN = '\033[92m'
    YELLOW = '\033[93m'
    BLUE = '\033[94m'
    MAGENTA = '\033[95m'
    CYAN = '\033[96m'
    WHITE = '\033[97m'
    BOLD = '\033[1m'
    UNDERLINE = '\033[4m'
    RESET = '\033[0m'


# ============================================================================
# DATA STRUCTURES
# ============================================================================

class Priority(Enum):
    """MISRA rule priority levels"""
    MANDATORY = "Mandatory"
    REQUIRED = "Required"
    ADVISORY = "Advisory"


@dataclass
class MISRARule:
    """Represents a single MISRA C++ rule"""
    rule_id: str
    category: Priority
    headline: str
    chapter: str
    implemented: bool = False

    def __str__(self):
        status = f"{Color.GREEN}✓{Color.RESET}" if self.implemented else f"{Color.RED}✗{Color.RESET}"
        return f"{status} Rule {self.rule_id} [{self.category.value}]: {self.headline}"


@dataclass
class Violation:
    """Represents a MISRA violation found in code"""
    rule: MISRARule
    file_path: str
    line_number: int
    line_content: str
    description: str

    def __str__(self):
        severity_icon = {
            Priority.MANDATORY: f"{Color.RED}🔴",
            Priority.REQUIRED: f"{Color.YELLOW}🟡",
            Priority.ADVISORY: f"{Color.BLUE}🔵"
        }
        icon = severity_icon.get(self.rule.category, "⚪")

        return (f"{icon} {Color.BOLD}{self.rule.rule_id}{Color.RESET} "
                f"[{self.rule.category.value}] at line {self.line_number}:\n"
                f"  {Color.CYAN}{self.description}{Color.RESET}\n"
                f"  {Color.WHITE}→ {self.line_content.strip()}{Color.RESET}")


# ============================================================================
# RULE DATABASE
# ============================================================================

class RuleDatabase:
    """Manages all MISRA C++ rules"""

    def __init__(self, rules_file: str = "misra_rules.txt"):
        self.rules: Dict[str, MISRARule] = {}
        if not Path(rules_file).is_absolute():
            script_dir = Path(__file__).parent
            candidate = script_dir / rules_file
            if candidate.exists():
                rules_file = str(candidate)
        self.load_rules(rules_file)

    def load_rules(self, rules_file: str):
        """Load rules from misra_rules.txt"""
        try:
            with open(rules_file, 'r', encoding='utf-8') as f:
                content = f.read()

            rule_pattern = r'Rule\s+(\d+\.\d+\.\d+)\s*\n[-]+\s*\nCategory:\s*(\w+)\s*\nHeadline:\s*(.+?)(?=\n\n|\nRule|\nDir|$)'
            directive_pattern = r'Dir(?:ective)?\s+(\d+\.\d+\.\d+)\s*\n[-]+\s*\nCategory:\s*(\w+)\s*\nHeadline:\s*(.+?)(?=\n\n|\nRule|\nDir|$)'

            for match in re.finditer(rule_pattern, content, re.MULTILINE | re.DOTALL):
                rule_id, category, headline = match.groups()
                chapter = self._extract_chapter(rule_id)

                try:
                    priority = Priority[category.upper()]
                except KeyError:
                    priority = Priority.ADVISORY

                self.rules[rule_id] = MISRARule(
                    rule_id=rule_id,
                    category=priority,
                    headline=headline.strip(),
                    chapter=chapter
                )

            for match in re.finditer(directive_pattern, content, re.MULTILINE | re.DOTALL):
                rule_id, category, headline = match.groups()
                chapter = self._extract_chapter(rule_id)

                try:
                    priority = Priority[category.upper()]
                except KeyError:
                    priority = Priority.ADVISORY

                self.rules[f"D{rule_id}"] = MISRARule(
                    rule_id=f"D{rule_id}",
                    category=priority,
                    headline=headline.strip(),
                    chapter=chapter
                )

            print(f"{Color.GREEN}✓{Color.RESET} Loaded {len(self.rules)} MISRA C++ rules", file=sys.stderr)

        except FileNotFoundError:
            print(f"{Color.YELLOW}⚠ Warning: {rules_file} not found, using built-in rules{Color.RESET}")
            self._create_builtin_rules()
        except Exception as e:
            print(f"{Color.RED}✗ Error loading rules: {e}{Color.RESET}")
            self._create_builtin_rules()

    def _create_builtin_rules(self):
        """Create a minimal set of built-in rules if file not found"""
        # This ensures the checker works even without the rules file
        builtin_rules = [
            ("7.0.1", Priority.REQUIRED, "No conversion from bool", "4.7"),
            ("7.0.2", Priority.REQUIRED, "No conversion to bool", "4.7"),
            ("8.2.4", Priority.REQUIRED, "No C-style casts", "4.8"),
            ("8.2.5", Priority.REQUIRED, "No reinterpret_cast", "4.8"),
            ("8.2.6", Priority.REQUIRED, "No const_cast", "4.8"),
            ("9.6.1", Priority.ADVISORY, "No goto", "4.9"),
        ]

        for rule_id, priority, headline, chapter in builtin_rules:
            self.rules[rule_id] = MISRARule(rule_id, priority, headline, chapter)

    def _extract_chapter(self, rule_id: str) -> str:
        """Extract chapter number from rule ID"""
        parts = rule_id.split('.')
        if len(parts) >= 2:
            return f"4.{parts[0]}"
        return "4.0"

    def get_rule(self, rule_id: str) -> Optional[MISRARule]:
        """Get a specific rule by ID"""
        return self.rules.get(rule_id)

    def get_or_create_rule(self, rule_id: str, category: Priority, headline: str, chapter: str) -> MISRARule:
        """Get existing rule or create new one"""
        if rule_id in self.rules:
            return self.rules[rule_id]

        rule = MISRARule(rule_id, category, headline, chapter)
        self.rules[rule_id] = rule
        return rule


# ============================================================================
# BASE RULE CHECKER
# ============================================================================

class RuleChecker:
    """Base class for all rule checkers"""

    def __init__(self, rule_db: RuleDatabase):
        self.rule_db = rule_db
        self.violations: List[Violation] = []

    def check(self, file_path: str, lines: List[str]) -> List[Violation]:
        """Override this to implement rule checking"""
        raise NotImplementedError

    def add_violation(self, rule_id: str, file_path: str, line_num: int,
                     line_content: str, description: str):
        """Helper to add a violation"""
        rule = self.rule_db.get_rule(rule_id)
        if rule:
            rule.implemented = True
            self.violations.append(Violation(
                rule=rule,
                file_path=file_path,
                line_number=line_num,
                line_content=line_content,
                description=description
            ))

    def add_violation_with_rule(self, rule: MISRARule, file_path: str, line_num: int,
                               line_content: str, description: str):
        """Helper to add violation with rule object"""
        rule.implemented = True
        self.violations.append(Violation(
            rule=rule,
            file_path=file_path,
            line_number=line_num,
            line_content=line_content,
            description=description
        ))


# ============================================================================
# CHAPTER 0: LANGUAGE INDEPENDENT ISSUES
# ============================================================================

class Chapter0Checker(RuleChecker):
    """Checks Chapter 4.0 - Language Independent Issues"""

    def check(self, file_path: str, lines: List[str]) -> List[Violation]:
        self.violations = []
        self.check_unreachable_code(file_path, lines)
        self.check_invariant_conditions(file_path, lines)
        self.check_unused_values(file_path, lines)
        self.check_return_value_usage(file_path, lines)
        self.check_unused_parameters(file_path, lines)
        return self.violations

    def check_unreachable_code(self, file_path: str, lines: List[str]):
        """Rule 0.0.1: No unreachable statements"""
        for i, line in enumerate(lines, 1):
            if i < len(lines):
                # Code after a jump statement (return, goto, break, continue, throw)
                jump = re.match(r'^\s*(return|goto|break|continue|throw)\b', line)
                # a jump that is itself the brace-less body of if/else/while/for is conditional
                prev = next((lines[j].strip() for j in range(i - 2, -1, -1) if lines[j].strip()), '')
                conditional = re.match(r'^(?:\}\s*)?(?:if|else\s+if|while|for)\b.*\)\s*$|^(?:\}\s*)?else\s*$', prev) is not None
                if jump and not conditional and not re.search(r'\b(?:if|else|case|default)\b|\?', line) and line.rstrip().endswith(';'):
                    next_line = lines[i].strip() if i < len(lines) else ""
                    if next_line and not re.match(r'[}#]|//|case\b|default\b|else\b|\w+\s*:\s*$', next_line):
                        rule = self.rule_db.get_or_create_rule(
                            "0.0.1", Priority.REQUIRED, "No unreachable statements", "4.0")
                        self.add_violation_with_rule(
                            rule, file_path, i+1, lines[i],
                            f"Statement after '{jump.group(1)}' is unreachable"
                        )

    def check_invariant_conditions(self, file_path: str, lines: List[str]):
        """Rule 0.0.2: Controlling expressions should not be invariant"""
        for i, line in enumerate(lines, 1):
            # Check for while(true), if(true), etc.
            if re.search(r'\b(while|if)\s*\(\s*(true|1|0|false)\s*\)', line):
                if 'while' in line or ('if' in line and not 'else' in line):
                    rule = self.rule_db.get_or_create_rule(
                        "0.0.2", Priority.ADVISORY, "Controlling expressions should not be invariant", "4.0")
                    self.add_violation_with_rule(
                        rule, file_path, i, line,
                        "Condition is invariant (always true or false)"
                    )

    def check_unused_values(self, file_path: str, lines: List[str]):
        """Rule 0.1.1: Value should not be unnecessarily written"""
        for i, line in enumerate(lines, 1):
            # Check for assignment followed immediately by another assignment
            if re.search(r'(\w+)\s*=\s*[^;]+;', line):
                if i < len(lines):
                    next_line = lines[i]
                    var_match = re.search(r'(\w+)\s*=', line)
                    if var_match:
                        var_name = var_match.group(1)
                        if re.search(rf'\b{var_name}\s*=', next_line):
                            rule = self.rule_db.get_or_create_rule(
                                "0.1.1", Priority.ADVISORY, "Value should not be unnecessarily written", "4.0")
                            self.add_violation_with_rule(
                                rule, file_path, i, line,
                                f"Variable '{var_name}' assigned but overwritten before use"
                            )

    @staticmethod
    def _collect_return_kinds(file_path: str, lines: List[str]) -> Dict[str, str]:
        """Map function name -> 'void' | 'value' from declarations in this file and its local includes"""
        kinds: Dict[str, str] = {}
        sources = [lines]
        base = Path(file_path).resolve().parent
        for line in lines:
            inc = re.match(r'\s*#\s*include\s*"([^"]+)"', line)
            if not inc:
                continue
            for candidate in (base / inc.group(1), base / 'h' / inc.group(1), base.parent / inc.group(1)):
                if candidate.is_file():
                    try:
                        sources.append(candidate.read_text(encoding='utf-8', errors='ignore').splitlines())
                    except OSError:
                        pass
                    break
        decl = re.compile(r'^\s*(?:(?:static|inline|virtual|explicit|constexpr|friend)\s+)*'
                          r'(void|[A-Za-z_][\w:<>]*(?:\s*[*&]+)?)\s+(?:\w+::)?(\w+)\s*\(')
        keywords = {'if', 'for', 'while', 'switch', 'return', 'else', 'case', 'new', 'delete', 'throw'}
        for src in sources:
            for line in src:
                m = decl.match(line)
                if m and m.group(2) not in keywords and m.group(1) not in keywords:
                    kinds[m.group(2)] = 'void' if m.group(1) == 'void' else 'value'
        return kinds

    def check_return_value_usage(self, file_path: str, lines: List[str]):
        """Rule 0.1.2: Function return value shall be used"""
        kinds = self._collect_return_kinds(file_path, lines)
        for i, line in enumerate(lines, 1):
            # Bare call statement; only flag when we know the function returns a value
            call = re.match(r'^\s*(\w+)\s*\([^)]*\)\s*;', line)
            if call and kinds.get(call.group(1)) == 'value':
                if not any(kw in line for kw in ['void', 'delete', 'free', 'assert']):
                    rule = self.rule_db.get_or_create_rule(
                        "0.1.2", Priority.REQUIRED, "Function return value shall be used", "4.0")
                    self.add_violation_with_rule(
                        rule, file_path, i, line,
                        "Function return value discarded"
                    )

    def check_unused_parameters(self, file_path: str, lines: List[str]):
        """Rule 0.2.2: Named function parameter shall be used at least once"""
        # This requires tracking function bodies - simplified version
        in_function = False
        function_params = []
        function_start = 0
        function_body = []

        for i, line in enumerate(lines, 1):
            # Detect function start
            func_match = re.search(r'\b\w+\s+\w+\s*\(([^)]+)\)\s*\{', line)
            if func_match:
                params_str = func_match.group(1)
                # Extract parameter names
                params = re.findall(r'\b(\w+)(?:\s*[,)])', params_str)
                function_params = [p for p in params if p not in ['void', 'const', 'int', 'float', 'double', 'char', 'bool']]
                in_function = True
                function_start = i
                function_body = []

            if in_function:
                function_body.append(line)
                if '}' in line:
                    # Check if parameters are used
                    body_text = ' '.join(function_body)
                    for param in function_params:
                        if param not in body_text or body_text.count(param) == 1:  # Only in declaration
                            rule = self.rule_db.get_or_create_rule(
                                "0.2.2", Priority.REQUIRED, "Named parameter shall be used", "4.0")
                            self.add_violation_with_rule(
                                rule, file_path, function_start, lines[function_start-1],
                                f"Parameter '{param}' declared but not used"
                            )
                    in_function = False


# ============================================================================
# CHAPTER 4: BASIC CONCEPTS
# ============================================================================

class Chapter4Checker(RuleChecker):
    """Checks Chapter 4 - Basic Concepts"""

    def check(self, file_path: str, lines: List[str]) -> List[Violation]:
        self.violations = []
        self.check_undefined_behavior(file_path, lines)
        self.check_deprecated_features(file_path, lines)
        self.check_sequencing_violations(file_path, lines)
        return self.violations

    def check_undefined_behavior(self, file_path: str, lines: List[str]):
        """Rule 4.1.3: No undefined or critical unspecified behavior"""
        # Check for common undefined behaviors
        patterns = [
            (r'\+\+\w+\s*\+\s*\w+\+\+', "Multiple modifications without sequence point"),
            (r'\w+\s*=\s*\w+\+\+', "Assignment and increment without sequence point"),
            (r'(\w+)\s*=\s*\1\s*\+\+', "Variable used and modified without sequence point"),
        ]

        for i, line in enumerate(lines, 1):
            for pattern, msg in patterns:
                if re.search(pattern, line):
                    rule = self.rule_db.get_or_create_rule(
                        "4.1.3", Priority.REQUIRED, "No undefined behavior", "4.4")
                    self.add_violation_with_rule(rule, file_path, i, line, msg)

    def check_deprecated_features(self, file_path: str, lines: List[str]):
        """Rule 4.1.2: Deprecated features should not be used"""
        deprecated = [
            ('auto_ptr', "Use unique_ptr instead"),
            ('register', "Storage class specifier deprecated"),
            ('throw(', "Dynamic exception specifications deprecated"),
        ]

        for i, line in enumerate(lines, 1):
            for feature, msg in deprecated:
                if feature in line:
                    rule = self.rule_db.get_or_create_rule(
                        "4.1.2", Priority.ADVISORY, "Deprecated features should not be used", "4.4")
                    self.add_violation_with_rule(rule, file_path, i, line, msg)

    def check_sequencing_violations(self, file_path: str, lines: List[str]):
        """Rule 4.6.1: Operations on memory location shall be sequenced"""
        for i, line in enumerate(lines, 1):
            # A for-header holds several statements; evaluate statements one by one and
            # do not count comparison operators (==, <=, >=, !=) as writes
            code = re.sub(r'//.*$', '', line)
            code = re.sub(r'\bfor\s*\(.*?\)', '', code)
            flagged = False
            for stmt in code.split(';'):
                mods = re.findall(r'(\w+)\s*(?:\+\+|--|(?<![=!<>+\-*/%&|^])=(?!=))', stmt)
                mods += re.findall(r'(?:\+\+|--)\s*(\w+)', stmt)
                if len(mods) != len(set(mods)):
                    flagged = True
            if flagged:
                rule = self.rule_db.get_or_create_rule(
                    "4.6.1", Priority.REQUIRED, "Operations shall be sequenced appropriately", "4.6")
                self.add_violation_with_rule(
                    rule, file_path, i, line,
                    "Multiple modifications to same variable without sequencing"
                )


# ============================================================================
# CHAPTER 5: LEXICAL CONVENTIONS
# ============================================================================

class Chapter5Checker(RuleChecker):
    """Checks Chapter 5 - Lexical Conventions"""

    def check(self, file_path: str, lines: List[str]) -> List[Violation]:
        self.violations = []
        self.check_trigraphs(file_path, lines)
        self.check_line_splicing(file_path, lines)
        self.check_identifiers(file_path, lines)
        self.check_literals(file_path, lines)
        return self.violations

    def check_trigraphs(self, file_path: str, lines: List[str]):
        """Rule 5.0.1: Trigraph-like sequences should not be used"""
        trigraphs = ['??=', '??/', '??\'', '??(', '??)', '??!', '??<', '??>', '??-']
        for i, line in enumerate(lines, 1):
            for trig in trigraphs:
                if trig in line:
                    rule = self.rule_db.get_or_create_rule(
                        "5.0.1", Priority.ADVISORY, "Trigraph-like sequences should not be used", "4.5")
                    self.add_violation_with_rule(
                        rule, file_path, i, line,
                        f"Trigraph sequence '{trig}' found"
                    )

    def check_line_splicing(self, file_path: str, lines: List[str]):
        """Rule 5.7.3: Line-splicing shall not be used in // comments"""
        for i, line in enumerate(lines, 1):
            if '//' in line and line.rstrip().endswith('\\'):
                rule = self.rule_db.get_or_create_rule(
                    "5.7.3", Priority.REQUIRED, "No line-splicing in // comments", "4.5")
                self.add_violation_with_rule(
                    rule, file_path, i, line,
                    "Line continuation in // comment can cause issues"
                )

    def check_identifiers(self, file_path: str, lines: List[str]):
        """Rule 5.10.1: Identifiers shall have appropriate form"""
        for i, line in enumerate(lines, 1):
            # Check for identifiers starting with underscore followed by capital
            if re.search(r'\b_[A-Z]', line):
                rule = self.rule_db.get_or_create_rule(
                    "5.10.1", Priority.REQUIRED, "Identifiers shall have appropriate form", "4.5")
                self.add_violation_with_rule(
                    rule, file_path, i, line,
                    "Identifier with underscore followed by capital is reserved"
                )

    def check_literals(self, file_path: str, lines: List[str]):
        """Rules 5.13.x: Literal formatting"""
        for i, line in enumerate(lines, 1):
            # Rule 5.13.3: No octal constants
            if re.search(r'\b0[0-7]+\b', line) and '0x' not in line:
                rule = self.rule_db.get_or_create_rule(
                    "5.13.3", Priority.REQUIRED, "Octal constants shall not be used", "4.5")
                self.add_violation_with_rule(
                    rule, file_path, i, line,
                    "Octal constant found - use decimal or hex"
                )

            # Rule 5.13.4: Unsigned literals need suffix
            if re.search(r'\b\d+\s*[UuLl]?\s*[^UuLl]', line):
                pass  # Complex to detect reliably

            # Rule 5.13.5: No lowercase 'l' suffix
            if re.search(r'\b\d+l\b', line):
                rule = self.rule_db.get_or_create_rule(
                    "5.13.5", Priority.REQUIRED, "Use 'L' not 'l' for long literals", "4.5")
                self.add_violation_with_rule(
                    rule, file_path, i, line,
                    "Lowercase 'l' suffix looks like '1' - use 'L'"
                )


# ============================================================================
# CHAPTER 6: DECLARATIONS
# ============================================================================

class Chapter6Checker(RuleChecker):
    """Checks Chapter 6 - Declarations"""

    def check(self, file_path: str, lines: List[str]) -> List[Violation]:
        self.violations = []
        self.check_ambiguous_declarations(file_path, lines)
        self.check_main_function(file_path, lines)
        self.check_name_hiding(file_path, lines)
        self.check_linkage(file_path, lines)
        self.check_static_locals(file_path, lines)
        self.check_global_variables(file_path, lines)
        self.check_lifetime_issues(file_path, lines)
        self.check_type_aliases(file_path, lines)
        return self.violations

    def check_ambiguous_declarations(self, file_path: str, lines: List[str]):
        """Rule 6.0.1: Declarations shall not be visually ambiguous"""
        depth = 0
        class_depths = []
        for i, line in enumerate(lines, 1):
            if re.search(r'\b(?:class|struct)\s+\w+', line) and ';' not in line:
                class_depths.append(depth)
            in_class_body = bool(class_depths) and depth == class_depths[-1] + 1
            # "T x();" or "T x(U());" can be read as a function declaration; "T x(arg);" cannot.
            # Only meaningful inside a function body; at class/file scope it is a plain declaration.
            if depth > 0 and not in_class_body and re.search(
                    r'\b(?!return\b|void\b)\w+\s+\w+\s*\(\s*(?:\)|[^)]*\(\s*\)[^)]*\))\s*;', line):
                rule = self.rule_db.get_or_create_rule(
                    "6.0.1", Priority.REQUIRED, "Declarations shall not be ambiguous", "4.6")
                self.add_violation_with_rule(
                    rule, file_path, i, line,
                    "Declaration may be ambiguous (most vexing parse)"
                )
            depth += line.count('{') - line.count('}')
            while class_depths and depth <= class_depths[-1]:
                class_depths.pop()

    def check_main_function(self, file_path: str, lines: List[str]):
        """Rule 6.0.4: main shall not be used for other functions"""
        for i, line in enumerate(lines, 1):
            # Check for main used as function name (not the actual main)
            if re.search(r'\b(\w+)\s+main\s*\(', line) and 'int' not in line:
                rule = self.rule_db.get_or_create_rule(
                    "6.0.4", Priority.REQUIRED, "main shall not be used elsewhere", "4.6")
                self.add_violation_with_rule(
                    rule, file_path, i, line,
                    "Identifier 'main' should only be used for program entry point"
                )

    def check_name_hiding(self, file_path: str, lines: List[str]):
        """Rule 6.4.1: Inner scope shall not hide outer scope variables"""
        # Track variable names by scope level
        scope_vars = defaultdict(set)
        scope_level = 0

        for i, line in enumerate(lines, 1):
            scope_level += line.count('{') - line.count('}')

            # Check for variable declarations
            var_decl = re.search(r'\b(int|float|double|char|bool|auto)\s+(\w+)', line)
            if var_decl:
                var_name = var_decl.group(2)
                # Check if variable exists in outer scope
                for level in range(scope_level):
                    if var_name in scope_vars[level]:
                        rule = self.rule_db.get_or_create_rule(
                            "6.4.1", Priority.REQUIRED, "Inner scope shall not hide outer scope", "4.6")
                        self.add_violation_with_rule(
                            rule, file_path, i, line,
                            f"Variable '{var_name}' hides outer scope variable"
                        )
                        break
                scope_vars[scope_level].add(var_name)

    def check_linkage(self, file_path: str, lines: List[str]):
        """Rules 6.5.x: Linkage specification"""
        depth = 0
        for i, line in enumerate(lines, 1):
            # Rule 6.5.2: Internal linkage should be specified (free functions at file scope only;
            # member functions and main are not candidates)
            m = re.search(r'^\s*\w+\s+(\w+)\s*\([^)]*\)\s*\{', line)
            if m and depth == 0 and m.group(1) != 'main':
                if 'static' not in line and 'inline' not in line:
                    rule = self.rule_db.get_or_create_rule(
                        "6.5.2", Priority.ADVISORY, "Internal linkage should be specified", "4.6")
                    self.add_violation_with_rule(
                        rule, file_path, i, line,
                        "Function should be static or inline if not external"
                    )
            depth += line.count('{') - line.count('}')

    def check_static_locals(self, file_path: str, lines: List[str]):
        """Rule 6.7.1: Local variables shall not have static storage"""
        in_function = False
        for i, line in enumerate(lines, 1):
            if re.search(r'\b\w+\s*\([^)]*\)\s*\{', line):
                in_function = True
            if in_function and 'static' in line and re.search(r'\bstatic\s+\w+\s+\w+', line):
                rule = self.rule_db.get_or_create_rule(
                    "6.7.1", Priority.REQUIRED, "No static local variables", "4.6")
                self.add_violation_with_rule(
                    rule, file_path, i, line,
                    "Local variable with static storage duration"
                )
            if in_function and '}' in line:
                in_function = False

    def check_global_variables(self, file_path: str, lines: List[str]):
        """Rule 6.7.2: Global variables shall not be used"""
        in_function = False
        brace_depth = 0

        for i, line in enumerate(lines, 1):
            if '{' in line:
                brace_depth += line.count('{')
                in_function = True
            if '}' in line:
                brace_depth -= line.count('}')
                if brace_depth == 0:
                    in_function = False

            if not in_function and brace_depth == 0:
                if re.search(r'^\s*(int|float|double|char|bool)\s+\w+', line) and '(' not in line:
                    if 'const' not in line and 'extern' not in line:
                        rule = self.rule_db.get_or_create_rule(
                            "6.7.2", Priority.REQUIRED, "Global variables shall not be used", "4.6")
                        self.add_violation_with_rule(
                            rule, file_path, i, line,
                            "Non-const global variable"
                        )

    def check_lifetime_issues(self, file_path: str, lines: List[str]):
        """Rules 6.8.x: Object lifetime"""
        for i, line in enumerate(lines, 1):
            # Rule 6.8.2: No returning reference to local
            if re.search(r'return\s+&\w+', line):
                rule = self.rule_db.get_or_create_rule(
                    "6.8.2", Priority.MANDATORY, "No returning reference to local", "4.6")
                self.add_violation_with_rule(
                    rule, file_path, i, line,
                    "Returning reference/pointer to local variable"
                )

    def check_type_aliases(self, file_path: str, lines: List[str]):
        """Rule 6.9.2: Standard integer types should not be used directly"""
        for i, line in enumerate(lines, 1):
            if re.search(r'\b(short|long|unsigned int|signed int)\s+\w+', line):
                if 'typedef' not in line and 'using' not in line:
                    rule = self.rule_db.get_or_create_rule(
                        "6.9.2", Priority.ADVISORY, "Use type aliases for standard types", "4.6")
                    self.add_violation_with_rule(
                        rule, file_path, i, line,
                        "Use type aliases (e.g., int32_t) instead of standard integer types"
                    )


# ============================================================================
# CHAPTER 7: TYPE CONVERSIONS
# ============================================================================

class Chapter7Checker(RuleChecker):
    """Checks Chapter 7 - Standard Conversions"""

    def check(self, file_path: str, lines: List[str]) -> List[Violation]:
        self.violations = []
        self.check_bool_conversions(file_path, lines)
        self.check_char_usage(file_path, lines)
        self.check_bitwise_operators(file_path, lines)
        self.check_numeric_conversions(file_path, lines)
        self.check_nullptr(file_path, lines)
        self.check_pointer_conversions(file_path, lines)
        return self.violations

    def check_bool_conversions(self, file_path: str, lines: List[str]):
        """Rules 7.0.1, 7.0.2: No conversions to/from bool"""
        for i, line in enumerate(lines, 1):
            # From bool to int
            if re.search(r'\bint\s+\w+\s*=\s*(true|false)', line):
                rule = self.rule_db.get_or_create_rule(
                    "7.0.1", Priority.REQUIRED, "No conversion from bool", "4.7")
                self.add_violation_with_rule(
                    rule, file_path, i, line,
                    "Implicit conversion from bool to integer"
                )

            # To bool from int
            if re.search(r'\bbool\s+\w+\s*=\s*\d+', line):
                rule = self.rule_db.get_or_create_rule(
                    "7.0.2", Priority.REQUIRED, "No conversion to bool", "4.7")
                self.add_violation_with_rule(
                    rule, file_path, i, line,
                    "Implicit conversion to bool from integer"
                )

    def check_char_usage(self, file_path: str, lines: List[str]):
        """Rule 7.0.3: Numerical value of character shall not be used"""
        for i, line in enumerate(lines, 1):
            if re.search(r'\bchar\s+\w+\s*=\s*\d+', line):
                rule = self.rule_db.get_or_create_rule(
                    "7.0.3", Priority.REQUIRED, "No numerical value for char", "4.7")
                self.add_violation_with_rule(
                    rule, file_path, i, line,
                    "Character initialized with numeric value"
                )

    def check_bitwise_operators(self, file_path: str, lines: List[str]):
        """Rule 7.0.4: Bitwise operators shall have appropriate operands"""
        for i, line in enumerate(lines, 1):
            # Check for bitwise ops on signed types (simplified)
            if re.search(r'\bint\s+\w+\s*=\s*[^;]*[&|^]', line):
                rule = self.rule_db.get_or_create_rule(
                    "7.0.4", Priority.REQUIRED, "Bitwise operators need appropriate operands", "4.7")
                self.add_violation_with_rule(
                    rule, file_path, i, line,
                    "Bitwise operator used with potentially signed type"
                )

    def check_numeric_conversions(self, file_path: str, lines: List[str]):
        """Rules 7.0.5, 7.0.6: Numeric conversions"""
        for i, line in enumerate(lines, 1):
            # Check for narrowing conversions
            if re.search(r'\bint\s+\w+\s*=\s*\w+\s*[*/]\s*\d+\.\d+', line):
                rule = self.rule_db.get_or_create_rule(
                    "7.0.6", Priority.REQUIRED, "Numeric assignments shall be appropriate", "4.7")
                self.add_violation_with_rule(
                    rule, file_path, i, line,
                    "Implicit narrowing conversion from floating to integer"
                )

    def check_nullptr(self, file_path: str, lines: List[str]):
        """Rule 7.11.1: nullptr shall be used instead of NULL"""
        for i, line in enumerate(lines, 1):
            if '//' in line:
                code_part = line[:line.index('//')]
            else:
                code_part = line

            if re.search(r'\bNULL\b', code_part) and not code_part.lstrip().startswith('#'):
                rule = self.rule_db.get_or_create_rule(
                    "7.11.1", Priority.REQUIRED, "Use nullptr not NULL", "4.7")
                self.add_violation_with_rule(
                    rule, file_path, i, line,
                    "Use nullptr instead of NULL for null pointers"
                )

    def check_pointer_conversions(self, file_path: str, lines: List[str]):
        """Rules 7.11.2, 7.11.3: Pointer conversions"""
        arrays = set()
        for line in lines:
            for m in re.finditer(r'\b\w+\s+(\w+)\s*\[[^\]]*\]\s*(?:=|;|,|\))', line):
                arrays.add(m.group(1))
        for i, line in enumerate(lines, 1):
            # A declared C array passed by name to a function decays to a pointer
            if any(re.search(r'(?<!sizeof)\b\w+\s*\((?:[^()]*,\s*)?' + re.escape(a) + r'\s*[,)]', line) for a in arrays):
                rule = self.rule_db.get_or_create_rule(
                    "7.11.2", Priority.REQUIRED, "Arrays shall not decay to pointers", "4.7")
                self.add_violation_with_rule(
                    rule, file_path, i, line,
                    "Array passed as function argument decays to pointer"
                )


# ============================================================================
# CHAPTER 8: EXPRESSIONS
# ============================================================================

class Chapter8Checker(RuleChecker):
    """Checks Chapter 8 - Expressions"""

    def check(self, file_path: str, lines: List[str]) -> List[Violation]:
        self.violations = []
        self.check_parentheses(file_path, lines)
        self.check_lambda_capture(file_path, lines)
        self.check_casts(file_path, lines)
        self.check_recursion(file_path, lines)
        self.check_unary_operators(file_path, lines)
        self.check_pointer_arithmetic(file_path, lines)
        self.check_logical_operators(file_path, lines)
        self.check_assignment_operators(file_path, lines)
        self.check_comma_operator(file_path, lines)
        return self.violations

    def check_parentheses(self, file_path: str, lines: List[str]):
        """Rule 8.0.1: Use parentheses to clarify expressions"""
        for i, line in enumerate(lines, 1):
            # Check for multiple operators without parentheses
            if re.search(r'\w+\s*[+\-*/]\s*\w+\s*[+\-*/]\s*\w+', line):
                if '(' not in line:
                    rule = self.rule_db.get_or_create_rule(
                        "8.0.1", Priority.ADVISORY, "Use parentheses for clarity", "4.8")
                    self.add_violation_with_rule(
                        rule, file_path, i, line,
                        "Complex expression should use parentheses for clarity"
                    )

    def check_lambda_capture(self, file_path: str, lines: List[str]):
        """Rules 8.1.1, 8.1.2: Lambda capture"""
        for i, line in enumerate(lines, 1):
            # Rule 8.1.1: Lambda shall not implicitly capture this
            if re.search(r'\[=\]', line) or re.search(r'\[&\]', line):
                if 'lambda' in line.lower() or '->' in line:
                    rule = self.rule_db.get_or_create_rule(
                        "8.1.2", Priority.ADVISORY, "Lambda should capture explicitly", "4.8")
                    self.add_violation_with_rule(
                        rule, file_path, i, line,
                        "Lambda uses default capture - prefer explicit capture"
                    )

    def check_casts(self, file_path: str, lines: List[str]):
        """Rules 8.2.x: Cast operations"""
        for i, line in enumerate(lines, 1):
            # Rule 8.2.2: No C-style casts
            is_cast = False
            for m in re.finditer(r'\(\s*(?:const\s+)?(?:unsigned\s+|signed\s+)?[A-Za-z_]\w*(?:\s*\*+|\s*&)?\s*\)\s*(?=[\w(&*-])', line):
                before = line[:m.start()]
                # preceded by an identifier or ')' -> function call / grouping; by a keyword -> condition
                if re.search(r'(?:\w|\))\s*$', before):
                    continue
                if re.search(r'\b(?:if|while|for|switch|return|sizeof|catch)\s*$', before):
                    continue
                if re.search(r'\boperator\b', before) or re.match(r'\s*const\s*[;{=]', line[m.end():]):
                    continue
                is_cast = True
            if is_cast:
                if not any(cast in line for cast in ['static_cast', 'dynamic_cast', 'const_cast', 'reinterpret_cast']):
                    rule = self.rule_db.get_or_create_rule(
                        "8.2.2", Priority.REQUIRED, "No C-style casts", "4.8")
                    self.add_violation_with_rule(
                        rule, file_path, i, line,
                        "C-style cast - use C++ casts"
                    )

            # Rule 8.2.3: No removing const/volatile
            if 'const_cast' in line:
                rule = self.rule_db.get_or_create_rule(
                    "8.2.3", Priority.REQUIRED, "No removing const/volatile", "4.8")
                self.add_violation_with_rule(
                    rule, file_path, i, line,
                    "const_cast removes const qualification"
                )

            # Rule 8.2.5: No reinterpret_cast
            if 'reinterpret_cast' in line:
                rule = self.rule_db.get_or_create_rule(
                    "8.2.5", Priority.REQUIRED, "No reinterpret_cast", "4.8")
                self.add_violation_with_rule(
                    rule, file_path, i, line,
                    "reinterpret_cast violates type safety"
                )

    def check_recursion(self, file_path: str, lines: List[str]):
        """Rule 8.2.10: No recursion"""
        keywords = {'if', 'for', 'while', 'switch', 'catch', 'else', 'return', 'sizeof', 'do'}
        current_function = None
        func_depth = 0
        depth = 0

        for i, line in enumerate(lines, 1):
            code = re.sub(r'//.*$', '', line)
            func_def = re.search(r'\b(\w+)\s*\([^)]*\)\s*(?:const\s*)?\{', code)
            if func_def and func_def.group(1) not in keywords and current_function is None:
                current_function = func_def.group(1)
                func_depth = depth
            elif current_function:
                func_call = re.search(r'(?<![\w.>:])' + re.escape(current_function) + r'\s*\(', code)
                if func_call:
                    rule = self.rule_db.get_or_create_rule(
                        "8.2.10", Priority.REQUIRED, "No recursion", "4.8")
                    self.add_violation_with_rule(
                        rule, file_path, i, line,
                        f"Function '{current_function}' calls itself recursively"
                    )
            depth += code.count('{') - code.count('}')
            if current_function is not None and depth <= func_depth:
                current_function = None

    def check_unary_operators(self, file_path: str, lines: List[str]):
        """Rules 8.3.x: Unary operators"""
        for i, line in enumerate(lines, 1):
            # Rule 8.3.1: Unary minus on unsigned
            if re.search(r'-\s*unsigned', line):
                rule = self.rule_db.get_or_create_rule(
                    "8.3.1", Priority.ADVISORY, "No unary minus on unsigned", "4.8")
                self.add_violation_with_rule(
                    rule, file_path, i, line,
                    "Unary minus on unsigned type"
                )

            # Rule 8.3.2: No unary plus
            if re.search(r'(?:[=(,]|\breturn)\s*\+(?![+=])\s*\w', line):
                rule = self.rule_db.get_or_create_rule(
                    "8.3.2", Priority.ADVISORY, "Unary plus should not be used", "4.8")
                self.add_violation_with_rule(
                    rule, file_path, i, line,
                    "Unary plus operator is redundant"
                )

    def check_pointer_arithmetic(self, file_path: str, lines: List[str]):
        """Rules 8.7.x, 8.9.1: Pointer arithmetic"""
        for i, line in enumerate(lines, 1):
            # Rule 8.7.1: Pointer arithmetic shall not form invalid pointer
            if re.search(r'\*\s*\(\s*\w+\s*[+\-]\s*\d+\s*\)|\w*(?:ptr|Ptr|PTR)\w*\s*[+\-]\s*\d+|\w+\s*[+\-]\s*\d+\s*\)\s*->', line):
                rule = self.rule_db.get_or_create_rule(
                    "8.7.1", Priority.REQUIRED, "Pointer arithmetic shall be valid", "4.8")
                self.add_violation_with_rule(
                    rule, file_path, i, line,
                    "Pointer arithmetic without bounds checking"
                )

            # Rule 8.9.1: Relational operators on pointers
            code = re.sub(r'//.*$', '', line)
            code = re.sub(r'\b\w+\s*<[^<>;]*>', '', code)      # drop template argument lists
            ptr_operand = r'(?:\*\s*\w+|\w*(?:ptr|Ptr|PTR)\w*|\w+\s*->\s*\w+)'
            relational = r'(?<![<>=!])\s*[<>]=?\s*(?![<>=])'
            if re.search(ptr_operand + relational + r'\w', code) or re.search(r'\w' + relational + ptr_operand, code):
                rule = self.rule_db.get_or_create_rule(
                    "8.9.1", Priority.REQUIRED, "Pointer comparison only within array", "4.8")
                self.add_violation_with_rule(
                    rule, file_path, i, line,
                    "Relational operators on pointers - ensure same array"
                )

    def check_logical_operators(self, file_path: str, lines: List[str]):
        """Rule 8.14.1: Logical operators with side effects"""
        for i, line in enumerate(lines, 1):
            if re.search(r'(&&|\|\|)', line):
                if re.search(r'(&&|\|\|).*(\+\+|--)', line):
                    rule = self.rule_db.get_or_create_rule(
                        "8.14.1", Priority.ADVISORY, "No side effects in logical operators", "4.8")
                    self.add_violation_with_rule(
                        rule, file_path, i, line,
                        "Side effect in logical operator right operand"
                    )

    def check_assignment_operators(self, file_path: str, lines: List[str]):
        """Rules 8.18.x: Assignment operators"""
        for i, line in enumerate(lines, 1):
            # Rule 8.18.2: Result of assignment should not be used
            if re.search(r'if\s*\([^=]*=[^=]', line):
                rule = self.rule_db.get_or_create_rule(
                    "8.18.2", Priority.ADVISORY, "Assignment result should not be used", "4.8")
                self.add_violation_with_rule(
                    rule, file_path, i, line,
                    "Assignment used in condition"
                )

    def check_comma_operator(self, file_path: str, lines: List[str]):
        """Rule 8.19.1: Comma operator should not be used"""
        prev_end = ';'
        for i, line in enumerate(lines, 1):
            starts_statement = prev_end in ';{}:'
            stripped = line.strip()
            if stripped:
                prev_end = stripped[-1]
            if not starts_statement:
                continue
            # Strip everything inside (), [], {} and <> so argument lists and initialisers do not count
            code = re.sub(r'//.*$', '', line)
            prev = None
            while prev != code:
                prev = code
                code = re.sub(r'\([^()]*\)|\[[^\[\]]*\]|\{[^{}]*\}|<[^<>;]*>', '', code)
            is_declaration = re.match(r'\s*(?:const\s+|static\s+|constexpr\s+)*[A-Za-z_][\w:]*(?:\s*[*&]+)?\s+\w+\s*(?:=|,|;)', code)
            if re.search(r'[\w\)\]]\s*,\s*[\w\(]', code) and 'for' not in line and not is_declaration \
                    and not re.match(r'\s*(?:case|enum|return|using|template|typedef)\b', code) \
                    and ':' not in code and '#' not in code:
                rule = self.rule_db.get_or_create_rule(
                    "8.19.1", Priority.ADVISORY, "Comma operator should not be used", "4.8")
                self.add_violation_with_rule(
                    rule, file_path, i, line,
                    "Comma operator makes code unclear"
                )


# ============================================================================
# CHAPTER 9: STATEMENTS
# ============================================================================

class Chapter9Checker(RuleChecker):
    """Checks Chapter 9 - Statements"""

    def check(self, file_path: str, lines: List[str]) -> List[Violation]:
        self.violations = []
        self.check_expression_statements(file_path, lines)
        self.check_compound_statements(file_path, lines)
        self.check_bodies_are_compound(file_path, lines)
        self.check_if_statements(file_path, lines)
        self.check_switch_statements(file_path, lines)
        self.check_for_statements(file_path, lines)
        self.check_goto_statements(file_path, lines)
        self.check_return_statements(file_path, lines)
        return self.violations

    def check_bodies_are_compound(self, file_path: str, lines: List[str]):
        """Rule 9.3.1: the body of an iteration or selection statement shall be a compound statement"""
        n = len(lines)
        for i, line in enumerate(lines, 1):
            s = re.sub(r'//.*$', '', line).strip()
            m = re.match(r'^(?:\}\s*)?(if|else\s+if|while|for)\b\s*\((.*)$', s)
            keyword, after = None, None
            if m:
                tail, d, k = m.group(2), 1, 0
                while k < len(tail) and d:
                    d += {'(': 1, ')': -1}.get(tail[k], 0)
                    k += 1
                if d:
                    continue  # condition continues on the next line; skip (conservative)
                keyword, after = m.group(1), tail[k:].strip()
            else:
                e = re.match(r'^(?:\}\s*)?else\b(?!\s*if\b)\s*(.*)$', s)
                if e:
                    keyword, after = 'else', e.group(1).strip()
            if keyword is None:
                continue
            if after and not after.startswith('{') and after != ';':
                self.add_violation_with_rule(
                    self.rule_db.get_or_create_rule("9.3.1", Priority.REQUIRED, "Bodies shall be compound statements", "4.9"),
                    file_path, i, line, f"Body of '{keyword}' is not enclosed in braces")
            elif not after:
                nxt = next((lines[j].strip() for j in range(i, n) if lines[j].strip()), '')
                if nxt and not nxt.startswith('{'):
                    self.add_violation_with_rule(
                        self.rule_db.get_or_create_rule("9.3.1", Priority.REQUIRED, "Bodies shall be compound statements", "4.9"),
                        file_path, i, line, f"Body of '{keyword}' is not enclosed in braces")

    def check_expression_statements(self, file_path: str, lines: List[str]):
        """Rule 9.2.1: No explicit type conversion as statement"""
        for i, line in enumerate(lines, 1):
            if re.search(r'^\s*(int|float|double)\s*\([^)]+\)\s*;', line):
                rule = self.rule_db.get_or_create_rule(
                    "9.2.1", Priority.REQUIRED, "No type conversion as statement", "4.9")
                self.add_violation_with_rule(
                    rule, file_path, i, line,
                    "Explicit type conversion as expression statement"
                )

    def check_compound_statements(self, file_path: str, lines: List[str]):
        """Rule 9.3.1: Body of iteration/selection shall be compound"""
        for i, line in enumerate(lines, 1):
            # Check for if/for/while without braces
            if re.search(r'\b(if|for|while)\s*\([^)]+\)\s*\w+', line):
                if '{' not in line:
                    rule = self.rule_db.get_or_create_rule(
                        "9.3.1", Priority.REQUIRED, "Use compound statements", "4.9")
                    self.add_violation_with_rule(
                        rule, file_path, i, line,
                        "Control statement body should be compound (use braces)"
                    )

    def check_if_statements(self, file_path: str, lines: List[str]):
        """Rule 9.4.1: if-else chains shall end with else"""
        in_if_chain = False
        if_start = 0
        has_else = False

        for i, line in enumerate(lines, 1):
            if re.search(r'\bif\s*\(', line) and 'else' not in line:
                in_if_chain = True
                if_start = i
                has_else = False
                has_else_if = False

            if in_if_chain:
                if 'else if' in line:
                    has_else_if = True  # Continue chain
                elif re.search(r'\belse\s*\{', line):
                    has_else = True
                    in_if_chain = False
                elif in_if_chain and '}' in line and i > if_start:
                    # Only an if / else if chain needs a terminating else (MISRA 9.4.1)
                    if has_else_if and i < len(lines) and 'else' not in lines[i]:
                        rule = self.rule_db.get_or_create_rule(
                            "9.4.1", Priority.REQUIRED, "if-else shall end with else", "4.9")
                        self.add_violation_with_rule(
                            rule, file_path, if_start, lines[if_start-1],
                            "if-else chain should end with else"
                        )
                    in_if_chain = False

    def check_switch_statements(self, file_path: str, lines: List[str]):
        """Rule 9.4.2: Switch structure shall be appropriate"""
        in_switch = False
        switch_start = 0
        has_default = False
        last_case_has_break = True

        for i, line in enumerate(lines, 1):
            if 'switch' in line:
                in_switch = True
                switch_start = i
                has_default = False

            if in_switch:
                if 'default:' in line:
                    has_default = True

                if 'case' in line and ':' in line:
                    if not last_case_has_break:
                        rule = self.rule_db.get_or_create_rule(
                            "9.4.2", Priority.REQUIRED, "Switch shall be appropriate", "4.9")
                        self.add_violation_with_rule(
                            rule, file_path, i-1, lines[i-2] if i > 1 else line,
                            "Case falls through without break"
                        )
                    last_case_has_break = False

                if 'break' in line or 'return' in line:
                    last_case_has_break = True

                if in_switch and '}' in line:
                    if not has_default:
                        rule = self.rule_db.get_or_create_rule(
                            "9.4.2", Priority.REQUIRED, "Switch shall have default", "4.9")
                        self.add_violation_with_rule(
                            rule, file_path, switch_start, lines[switch_start-1],
                            "Switch statement missing default case"
                        )
                    in_switch = False

    def check_for_statements(self, file_path: str, lines: List[str]):
        """Rules 9.5.x: For statements"""
        for i, line in enumerate(lines, 1):
            # Rule 9.5.1: Legacy for should be simple
            if re.search(r'\bfor\s*\([^;]*;[^;]*;[^)]*\)', line):
                if line.count(',') > 1:
                    rule = self.rule_db.get_or_create_rule(
                        "9.5.1", Priority.ADVISORY, "For statements should be simple", "4.9")
                    self.add_violation_with_rule(
                        rule, file_path, i, line,
                        "Complex for loop - simplify or use while"
                    )

    def check_goto_statements(self, file_path: str, lines: List[str]):
        """Rules 9.6.x: goto statements"""
        for i, line in enumerate(lines, 1):
            if re.search(r'\bgoto\s+\w+', line):
                # Rule 9.6.1: goto should not be used
                rule = self.rule_db.get_or_create_rule(
                    "9.6.1", Priority.ADVISORY, "goto should not be used", "4.9")
                self.add_violation_with_rule(
                    rule, file_path, i, line,
                    "goto statement violates structured programming"
                )

    def check_return_statements(self, file_path: str, lines: List[str]):
        """Rules 9.6.4, 9.6.5: Return statements"""
        in_function = False
        function_start = 0
        function_return_type = ""
        has_return = False

        for i, line in enumerate(lines, 1):
            # Detect function
            func_match = re.search(r'\b(\w+)\s+(\w+)\s*\([^)]*\)\s*\{', line)
            if func_match:
                function_return_type = func_match.group(1)
                in_function = True
                function_start = i
                has_return = False

            if in_function:
                if 'return' in line:
                    has_return = True

                if '}' in line:
                    # Rule 9.6.5: Non-void function shall return value
                    if function_return_type != 'void' and not has_return:
                        rule = self.rule_db.get_or_create_rule(
                            "9.6.5", Priority.REQUIRED, "Non-void function shall return value", "4.9")
                        self.add_violation_with_rule(
                            rule, file_path, function_start, lines[function_start-1],
                            "Non-void function missing return statement"
                        )
                    in_function = False


# ============================================================================
# CHAPTER 10: DECLARATIONS AND DEFINITIONS
# ============================================================================

class Chapter10Checker(RuleChecker):
    """Checks Chapter 10 - Declarations"""

    def check(self, file_path: str, lines: List[str]) -> List[Violation]:
        self.violations = []
        self.check_multiple_declarations(file_path, lines)
        self.check_const_parameters(file_path, lines)
        self.check_volatile(file_path, lines)
        self.check_enumerations(file_path, lines)
        self.check_namespaces(file_path, lines)
        self.check_asm(file_path, lines)
        return self.violations

    def check_multiple_declarations(self, file_path: str, lines: List[str]):
        """Rule 10.0.1: Don't declare multiple variables per statement"""
        for i, line in enumerate(lines, 1):
            # Check for multiple variable declarations
            if re.search(r'\b(int|float|double|char)\s+\w+\s*,\s*\w+', line):
                rule = self.rule_db.get_or_create_rule(
                    "10.0.1", Priority.ADVISORY, "One declaration per statement", "4.10")
                self.add_violation_with_rule(
                    rule, file_path, i, line,
                    "Multiple variables declared in one statement"
                )

    def check_const_parameters(self, file_path: str, lines: List[str]):
        """Rule 10.1.1: Pointer/reference parameters should be const"""
        for i, line in enumerate(lines, 1):
            # Check for non-const pointer/reference parameters in a function signature
            sig = re.match(r'^\s*(?:[\w:<>~]+\s+)+[\w:~]+\s*\((.*)\)\s*(?:const)?\s*(?:;|\{|$)', line)
            params = [prm.strip() for prm in sig.group(1).split(',')] if sig else []
            if any(re.fullmatch(r'\w+', prm) or re.search(r'[+\-/]|\d$|\(', prm) for prm in params):
                params = []  # object construction / function call, not a declaration
            if any(re.search(r'[*&]\s*\w+\s*$', prm) and 'const' not in prm for prm in params):
                if True:
                    rule = self.rule_db.get_or_create_rule(
                        "10.1.1", Priority.ADVISORY, "Pointer parameters should be const", "4.10")
                    self.add_violation_with_rule(
                        rule, file_path, i, line,
                        "Pointer/reference parameter should be const if not modified"
                    )

    def check_volatile(self, file_path: str, lines: List[str]):
        """Rule 10.1.2: volatile shall be used appropriately"""
        for i, line in enumerate(lines, 1):
            if 'volatile' in line:
                # Check if it's hardware/embedded context
                if not any(keyword in line for keyword in ['register', 'hardware', 'mmio']):
                    rule = self.rule_db.get_or_create_rule(
                        "10.1.2", Priority.REQUIRED, "volatile shall be used appropriately", "4.10")
                    self.add_violation_with_rule(
                        rule, file_path, i, line,
                        "volatile should only be used for hardware access"
                    )

    def check_enumerations(self, file_path: str, lines: List[str]):
        """Rules 10.2.x: Enumerations"""
        for i, line in enumerate(lines, 1):
            # Rule 10.2.1: Enum shall have explicit underlying type
            if re.search(r'\benum\s+\w+\s*\{', line):
                if ':' not in line:
                    rule = self.rule_db.get_or_create_rule(
                        "10.2.1", Priority.REQUIRED, "Enum shall have explicit underlying type", "4.10")
                    self.add_violation_with_rule(
                        rule, file_path, i, line,
                        "Enum without explicit underlying type"
                    )

            # Rule 10.2.2: Use enum class instead of enum
            if re.search(r'\benum\s+\w+', line) and 'class' not in line:
                rule = self.rule_db.get_or_create_rule(
                    "10.2.2", Priority.ADVISORY, "Use enum class", "4.10")
                self.add_violation_with_rule(
                    rule, file_path, i, line,
                    "Use enum class (scoped enum) instead of unscoped enum"
                )

    def check_namespaces(self, file_path: str, lines: List[str]):
        """Rule 10.3.1: No unnamed namespaces in headers"""
        if file_path.endswith('.h') or file_path.endswith('.hpp'):
            for i, line in enumerate(lines, 1):
                if re.search(r'\bnamespace\s*\{', line):
                    rule = self.rule_db.get_or_create_rule(
                        "10.3.1", Priority.ADVISORY, "No unnamed namespace in header", "4.10")
                    self.add_violation_with_rule(
                        rule, file_path, i, line,
                        "Unnamed namespace in header file"
                    )

    def check_asm(self, file_path: str, lines: List[str]):
        """Rule 10.4.1: No asm declarations"""
        for i, line in enumerate(lines, 1):
            if re.search(r'\basm\s*\(', line) or '__asm' in line:
                rule = self.rule_db.get_or_create_rule(
                    "10.4.1", Priority.REQUIRED, "No asm declarations", "4.10")
                self.add_violation_with_rule(
                    rule, file_path, i, line,
                    "Inline assembly violates portability"
                )


# ============================================================================
# CHAPTER 11: ARRAYS AND INITIALIZATION
# ============================================================================

class Chapter11Checker(RuleChecker):
    """Checks Chapter 11 - Initialization"""

    def check(self, file_path: str, lines: List[str]) -> List[Violation]:
        self.violations = []
        self.check_array_declarations(file_path, lines)
        self.check_pointer_levels(file_path, lines)
        self.check_initialization(file_path, lines)
        return self.violations

    def check_array_declarations(self, file_path: str, lines: List[str]):
        """Rule 11.3.1: Arrays should not be declared"""
        for i, line in enumerate(lines, 1):
            if re.search(r'\b\w+\s+\w+\s*\[\s*\d*\s*\]', line):
                rule = self.rule_db.get_or_create_rule(
                    "11.3.1", Priority.ADVISORY, "Prefer std::array to raw arrays", "4.11")
                self.add_violation_with_rule(
                    rule, file_path, i, line,
                    "Raw array - prefer std::array or std::vector"
                )

    def check_pointer_levels(self, file_path: str, lines: List[str]):
        """Rule 11.3.2: No more than two levels of pointer indirection"""
        for i, line in enumerate(lines, 1):
            if re.search(r'\*\s*\*\s*\*', line):
                rule = self.rule_db.get_or_create_rule(
                    "11.3.2", Priority.ADVISORY, "Max two levels of indirection", "4.11")
                self.add_violation_with_rule(
                    rule, file_path, i, line,
                    "More than two levels of pointer indirection"
                )

    def check_initialization(self, file_path: str, lines: List[str]):
        """Rules 11.6.x: Variable initialization"""
        for i, line in enumerate(lines, 1):
            # Rule 11.6.1: All variables should be initialized
            if re.search(r'\b(int|float|double|char|bool)\s+(\w+)\s*;', line):
                if 'extern' not in line and 'typedef' not in line and 'using' not in line:
                    rule = self.rule_db.get_or_create_rule(
                        "11.6.1", Priority.ADVISORY, "Variables should be initialized", "4.11")
                    var_name = re.search(r'\b(int|float|double|char|bool)\s+(\w+)', line).group(2)
                    self.add_violation_with_rule(
                        rule, file_path, i, line,
                        f"Variable '{var_name}' declared without initialization"
                    )


# ============================================================================
# CHAPTER 12: CLASSES
# ============================================================================

class Chapter12Checker(RuleChecker):
    """Checks Chapter 12 - Classes"""

    def check(self, file_path: str, lines: List[str]) -> List[Violation]:
        self.violations = []
        self.check_bitfields(file_path, lines)
        self.check_unions(file_path, lines)
        return self.violations

    def check_bitfields(self, file_path: str, lines: List[str]):
        """Rules 12.2.x: Bitfields"""
        for i, line in enumerate(lines, 1):
            # Rule 12.2.1: Bitfields should not be declared
            if re.search(r'^\s*(?:unsigned\s+|signed\s+)?\w+\s+\w+\s*:\s*\d+\s*;', line) and '?' not in line:
                rule = self.rule_db.get_or_create_rule(
                    "12.2.1", Priority.ADVISORY, "Bitfields should not be declared", "4.12")
                self.add_violation_with_rule(
                    rule, file_path, i, line,
                    "Bitfield - implementation-defined behavior"
                )

    def check_unions(self, file_path: str, lines: List[str]):
        """Rule 12.3.1: Unions shall not be used"""
        for i, line in enumerate(lines, 1):
            if re.search(r'\bunion\s+\w+', line):
                rule = self.rule_db.get_or_create_rule(
                    "12.3.1", Priority.REQUIRED, "Unions shall not be used", "4.12")
                self.add_violation_with_rule(
                    rule, file_path, i, line,
                    "Union - type-unsafe, prefer std::variant"
                )


# ============================================================================
# CHAPTER 13: INHERITANCE
# ============================================================================

class Chapter13Checker(RuleChecker):
    """Checks Chapter 13 - Derived Classes"""

    def check(self, file_path: str, lines: List[str]) -> List[Violation]:
        self.violations = []
        self.check_virtual_inheritance(file_path, lines)
        self.check_virtual_functions(file_path, lines)
        return self.violations

    def check_virtual_inheritance(self, file_path: str, lines: List[str]):
        """Rules 13.1.x: Virtual inheritance"""
        for i, line in enumerate(lines, 1):
            # Rule 13.1.1: Classes should not be inherited virtually
            if 'virtual' in line and 'public' in line and 'class' in line:
                rule = self.rule_db.get_or_create_rule(
                    "13.1.1", Priority.ADVISORY, "Avoid virtual inheritance", "4.13")
                self.add_violation_with_rule(
                    rule, file_path, i, line,
                    "Virtual inheritance adds complexity"
                )

    def check_virtual_functions(self, file_path: str, lines: List[str]):
        """Rules 13.3.x: Virtual functions"""
        for i, line in enumerate(lines, 1):
            # Rule 13.3.1: Use virtual/override/final appropriately
            if 'virtual' in line and 'override' not in line and 'final' not in line:
                if '(' in line and ')' in line:
                    rule = self.rule_db.get_or_create_rule(
                        "13.3.1", Priority.REQUIRED, "Use override/final with virtual", "4.13")
                    self.add_violation_with_rule(
                        rule, file_path, i, line,
                        "Virtual function should use override or final"
                    )


# ============================================================================
# CHAPTER 14: MEMBER ACCESS CONTROL
# ============================================================================

class Chapter14Checker(RuleChecker):
    """Checks Chapter 14 - Member Access Control"""

    def check(self, file_path: str, lines: List[str]) -> List[Violation]:
        self.violations = []
        self.check_data_member_access(file_path, lines)
        return self.violations

    def check_data_member_access(self, file_path: str, lines: List[str]):
        """Rule 14.1.1: Data members should be private"""
        in_class = False
        in_public = False
        depth = 0
        class_depth = 0

        for i, line in enumerate(lines, 1):
            if re.search(r'\b(class|struct)\s+\w+', line) and ';' not in line:
                in_class = True
                in_public = 'struct' in line
                class_depth = depth

            if in_class:
                if 'public:' in line:
                    in_public = True
                elif 'private:' in line or 'protected:' in line:
                    in_public = False

                # Check for public data members (directly in the class body, not in a method body)
                if in_public and depth == class_depth + 1 and re.search(r'\b(int|float|double|std::\w+)\s+\w+\s*;', line):
                    rule = self.rule_db.get_or_create_rule(
                        "14.1.1", Priority.ADVISORY, "Data members should be private", "4.14")
                    self.add_violation_with_rule(
                        rule, file_path, i, line,
                        "Public data member violates encapsulation"
                    )
            depth += line.count('{') - line.count('}')

            if in_class and '};' in line:
                in_class = False


# ============================================================================
# CHAPTER 15: SPECIAL MEMBER FUNCTIONS
# ============================================================================

class Chapter15Checker(RuleChecker):
    """Checks Chapter 15 - Special Member Functions"""

    def check(self, file_path: str, lines: List[str]) -> List[Violation]:
        self.violations = []
        self.check_special_members(file_path, lines)
        self.check_constructors(file_path, lines)
        return self.violations

    def check_special_members(self, file_path: str, lines: List[str]):
        """Rule 15.0.1: Special members shall be provided appropriately"""
        # Track classes with resources
        in_class = False
        class_name = ""
        has_pointer = False
        has_destructor = False
        has_copy_ctor = False
        has_move_ctor = False

        for i, line in enumerate(lines, 1):
            if re.search(r'\bclass\s+(\w+)', line):
                in_class = True
                class_name = re.search(r'\bclass\s+(\w+)', line).group(1)
                has_pointer = False
                has_destructor = False
                has_copy_ctor = False
                has_move_ctor = False

            if in_class:
                if '*' in line and ';' in line:
                    has_pointer = True
                if f'~{class_name}' in line:
                    has_destructor = True
                if f'{class_name}(const {class_name}&' in line:
                    has_copy_ctor = True
                if f'{class_name}({class_name}&&' in line:
                    has_move_ctor = True

            if in_class and '};' in line:
                if has_pointer and not (has_destructor and has_copy_ctor):
                    rule = self.rule_db.get_or_create_rule(
                        "15.0.1", Priority.REQUIRED, "Provide special members appropriately", "4.15")
                    self.add_violation_with_rule(
                        rule, file_path, i, line,
                        f"Class {class_name} needs rule of five"
                    )
                in_class = False

    def check_constructors(self, file_path: str, lines: List[str]):
        """Rules 15.1.x: Constructors"""
        class_name = None
        for i, line in enumerate(lines, 1):
            cls = re.search(r'\b(?:class|struct)\s+(\w+)', line)
            if cls and ';' not in line:
                class_name = cls.group(1)
            # Rule 15.1.3: Single-argument constructors should be explicit
            ctor = re.search(r'^\s*(?:explicit\s+)?(\w+)\s*\(\s*(?:const\s+)?[\w:<>]+\s*[&*]?\s*\w+\s*\)', line)
            if ctor and class_name and ctor.group(1) == class_name:
                if 'explicit' not in line and ',' not in line:
                    rule = self.rule_db.get_or_create_rule(
                        "15.1.3", Priority.REQUIRED, "Single-arg constructor explicit", "4.15")
                    self.add_violation_with_rule(
                        rule, file_path, i, line,
                        "Single-argument constructor should be explicit"
                    )


# ============================================================================
# CHAPTER 16: OVERLOADING
# ============================================================================

class Chapter16Checker(RuleChecker):
    """Checks Chapter 16 - Overloading"""

    def check(self, file_path: str, lines: List[str]) -> List[Violation]:
        self.violations = []
        self.check_operator_overloading(file_path, lines)
        return self.violations

    def check_operator_overloading(self, file_path: str, lines: List[str]):
        """Rules 16.5.x: Operator overloading"""
        dangerous_ops = ['&&', '||', '&', ',']

        for i, line in enumerate(lines, 1):
            # Rule 16.5.1: No overloading && and ||
            for op in dangerous_ops[:2]:
                if f'operator{op}' in line or f'operator {op}' in line:
                    rule = self.rule_db.get_or_create_rule(
                        "16.5.1", Priority.REQUIRED, "No overloading && and ||", "4.16")
                    self.add_violation_with_rule(
                        rule, file_path, i, line,
                        f"Overloading operator{op} changes short-circuit behavior"
                    )

            # Rule 16.5.2: No overloading address-of
            if 'operator&' in line and 'operator&&' not in line:
                rule = self.rule_db.get_or_create_rule(
                    "16.5.2", Priority.REQUIRED, "No overloading address-of", "4.16")
                self.add_violation_with_rule(
                    rule, file_path, i, line,
                    "Overloading operator& changes fundamental semantics"
                )


# ============================================================================
# CHAPTER 17: TEMPLATES
# ============================================================================

class Chapter17Checker(RuleChecker):
    """Checks Chapter 17 - Templates"""

    def check(self, file_path: str, lines: List[str]) -> List[Violation]:
        self.violations = []
        self.check_template_specialization(file_path, lines)
        return self.violations

    def check_template_specialization(self, file_path: str, lines: List[str]):
        """Rule 17.8.1: Function templates shall not be explicitly specialized"""
        for i, line in enumerate(lines, 1):
            if re.search(r'template\s*<\s*>\s*\w+\s+\w+\s*\(', line):
                rule = self.rule_db.get_or_create_rule(
                    "17.8.1", Priority.REQUIRED, "No explicit function template specialization", "4.17")
                self.add_violation_with_rule(
                    rule, file_path, i, line,
                    "Explicit function template specialization - use overloading"
                )


# ============================================================================
# CHAPTER 18: EXCEPTION HANDLING
# ============================================================================

class Chapter18Checker(RuleChecker):
    """Checks Chapter 18 - Exception Handling"""

    def check(self, file_path: str, lines: List[str]) -> List[Violation]:
        self.violations = []
        self.check_exception_types(file_path, lines)
        self.check_empty_throw(file_path, lines)
        self.check_catch_handlers(file_path, lines)
        self.check_noexcept(file_path, lines)
        return self.violations

    def check_exception_types(self, file_path: str, lines: List[str]):
        """Rule 18.1.1: Exception object shall not have pointer type"""
        for i, line in enumerate(lines, 1):
            if re.search(r'\bthrow\s+\w+\s*\*', line):
                rule = self.rule_db.get_or_create_rule(
                    "18.1.1", Priority.REQUIRED, "No pointer exception types", "4.18")
                self.add_violation_with_rule(
                    rule, file_path, i, line,
                    "Exception object has pointer type"
                )

    def check_empty_throw(self, file_path: str, lines: List[str]):
        """Rule 18.1.2: Empty throw shall only occur in catch handler"""
        in_catch = False
        for i, line in enumerate(lines, 1):
            if 'catch' in line:
                in_catch = True
            if in_catch and '}' in line:
                in_catch = False

            if re.search(r'\bthrow\s*;', line) and not in_catch:
                rule = self.rule_db.get_or_create_rule(
                    "18.1.2", Priority.REQUIRED, "Empty throw only in catch", "4.18")
                self.add_violation_with_rule(
                    rule, file_path, i, line,
                    "Empty throw outside catch handler"
                )

    def check_catch_handlers(self, file_path: str, lines: List[str]):
        """Rule 18.3.2: Exceptions shall be caught by reference"""
        for i, line in enumerate(lines, 1):
            if re.search(r'\bcatch\s*\(\s*\w+\s+\w+\s*\)', line):
                if '&' not in line:
                    rule = self.rule_db.get_or_create_rule(
                        "18.3.2", Priority.REQUIRED, "Catch by reference", "4.18")
                    self.add_violation_with_rule(
                        rule, file_path, i, line,
                        "Exception caught by value - should catch by reference"
                    )

    def check_noexcept(self, file_path: str, lines: List[str]):
        """Rules 18.4.1, 18.5.x: noexcept"""
        for i, line in enumerate(lines, 1):
            # Check for destructors without noexcept
            if re.search(r'~\w+\s*\(', line) and 'noexcept' not in line:
                rule = self.rule_db.get_or_create_rule(
                    "18.4.1", Priority.REQUIRED, "Destructors should be noexcept", "4.18")
                self.add_violation_with_rule(
                    rule, file_path, i, line,
                    "Destructor should be declared noexcept"
                )


# ============================================================================
# CHAPTER 19: PREPROCESSING DIRECTIVES
# ============================================================================

class Chapter19Checker(RuleChecker):
    """Checks Chapter 19 - Preprocessing Directives"""

    def check(self, file_path: str, lines: List[str]) -> List[Violation]:
        self.violations = []
        self.check_preprocessor_directives(file_path, lines)
        self.check_function_macros(file_path, lines)
        self.check_include_directives(file_path, lines)
        self.check_include_guards(file_path, lines)
        self.check_macro_operators(file_path, lines)
        return self.violations

    def check_preprocessor_directives(self, file_path: str, lines: List[str]):
        """Rule 19.0.1: Lines starting with # shall be valid directives"""
        valid_directives = ['#include', '#define', '#undef', '#if', '#ifdef', '#ifndef',
                           '#elif', '#else', '#endif', '#error', '#pragma', '#line']

        for i, line in enumerate(lines, 1):
            if line.strip().startswith('#'):
                if not any(line.strip().startswith(d) for d in valid_directives):
                    rule = self.rule_db.get_or_create_rule(
                        "19.0.1", Priority.REQUIRED, "Valid preprocessing directive", "4.19")
                    self.add_violation_with_rule(
                        rule, file_path, i, line,
                        "Invalid preprocessing directive"
                    )

    def check_function_macros(self, file_path: str, lines: List[str]):
        """Rule 19.0.2: Function-like macros shall not be defined"""
        for i, line in enumerate(lines, 1):
            if re.search(r'#define\s+\w+\s*\(', line):
                rule = self.rule_db.get_or_create_rule(
                    "19.0.2", Priority.REQUIRED, "No function-like macros", "4.19")
                self.add_violation_with_rule(
                    rule, file_path, i, line,
                    "Function-like macro - use inline function or template"
                )

    def check_include_directives(self, file_path: str, lines: List[str]):
        """Rules 19.0.3, 19.2.2: Include directives"""
        for i, line in enumerate(lines, 1):
            # Rule 19.0.3: Includes should only be preceded by preprocessor/comments
            if '#include' in line:
                if i > 1:
                    prev_line = lines[i-2].strip()
                    if prev_line and not (prev_line.startswith('#') or prev_line.startswith('//')):
                        rule = self.rule_db.get_or_create_rule(
                            "19.0.3", Priority.ADVISORY, "Include should be at top", "4.19")
                        self.add_violation_with_rule(
                            rule, file_path, i, line,
                            "Include directive not at beginning of file"
                        )

            # Rule 19.2.2: Include shall use < > or " "
            if '#include' in line:
                if not re.search(r'#include\s*[<"].*[>"]', line):
                    rule = self.rule_db.get_or_create_rule(
                        "19.2.2", Priority.REQUIRED, "Include shall use < > or quotes", "4.19")
                    self.add_violation_with_rule(
                        rule, file_path, i, line,
                        "Include directive malformed"
                    )

    def check_include_guards(self, file_path: str, lines: List[str]):
        """Rule 19.2.1: Header files shall have include guards"""
        if file_path.endswith('.h') or file_path.endswith('.hpp'):
            has_ifndef = False
            has_define = False

            for i, line in enumerate(lines[:10], 1):  # Check first 10 lines
                if re.search(r'#ifndef\s+\w+', line):
                    has_ifndef = True
                if re.search(r'#define\s+\w+', line):
                    has_define = True

            if not (has_ifndef and has_define):
                rule = self.rule_db.get_or_create_rule(
                    "19.2.1", Priority.REQUIRED, "Header files shall have include guards", "4.19")
                self.add_violation_with_rule(
                    rule, file_path, 1, lines[0] if lines else "",
                    "Header missing include guards"
                )

    def check_macro_operators(self, file_path: str, lines: List[str]):
        """Rule 19.3.1: # and ## operators should not be used"""
        for i, line in enumerate(lines, 1):
            if '#define' in line and ('##' in line or (line.count('#') > 1)):
                rule = self.rule_db.get_or_create_rule(
                    "19.3.1", Priority.ADVISORY, "# and ## should not be used", "4.19")
                self.add_violation_with_rule(
                    rule, file_path, i, line,
                    "Macro stringification/concatenation operator"
                )


# ============================================================================
# CHAPTER 21: STANDARD LIBRARY
# ============================================================================

class Chapter21Checker(RuleChecker):
    """Checks Chapter 21 - Standard Library"""

    def check(self, file_path: str, lines: List[str]) -> List[Violation]:
        self.violations = []
        self.check_c_library_functions(file_path, lines)
        self.check_dynamic_memory(file_path, lines)
        self.check_variadic_functions(file_path, lines)
        self.check_signal_handling(file_path, lines)
        return self.violations

    def check_c_library_functions(self, file_path: str, lines: List[str]):
        """Rules 21.2.x: C library functions"""
        dangerous_funcs = {
            'atof': '21.2.1',
            'atoi': '21.2.1',
            'atol': '21.2.1',
            'atoll': '21.2.1',
            'system': '21.2.3',
            'gets': '21.2.2',
            'strcpy': '21.2.2',
            'strcat': '21.2.2',
        }

        for i, line in enumerate(lines, 1):
            for func, rule_id in dangerous_funcs.items():
                if re.search(rf'\b{func}\s*\(', line):
                    rule = self.rule_db.get_or_create_rule(
                        rule_id, Priority.REQUIRED, f"Do not use {func}", "4.21")
                    self.add_violation_with_rule(
                        rule, file_path, i, line,
                        f"Function {func} shall not be used - unsafe"
                    )

    def check_dynamic_memory(self, file_path: str, lines: List[str]):
        """Rules 21.6.x: Dynamic memory"""
        for i, line in enumerate(lines, 1):
            # Rule 21.6.2: Use RAII for dynamic memory
            if re.search(r'\bnew\s+', line) or re.search(r'\bdelete\s+', line):
                rule = self.rule_db.get_or_create_rule(
                    "21.6.2", Priority.REQUIRED, "Dynamic memory shall be managed automatically", "4.21")
                self.add_violation_with_rule(
                    rule, file_path, i, line,
                    "Raw new/delete - use smart pointers (unique_ptr, shared_ptr)"
                )

    def check_variadic_functions(self, file_path: str, lines: List[str]):
        """Rule 21.10.1: No variadic functions"""
        for i, line in enumerate(lines, 1):
            if '<cstdarg>' in line or '<stdarg.h>' in line:
                rule = self.rule_db.get_or_create_rule(
                    "21.10.1", Priority.REQUIRED, "No variadic functions", "4.21")
                self.add_violation_with_rule(
                    rule, file_path, i, line,
                    "Variadic functions - use variadic templates instead"
                )

    def check_signal_handling(self, file_path: str, lines: List[str]):
        """Rules 21.10.2, 21.10.3: Signal handling"""
        for i, line in enumerate(lines, 1):
            if '<csignal>' in line or '<signal.h>' in line:
                rule = self.rule_db.get_or_create_rule(
                    "21.10.3", Priority.REQUIRED, "No signal handling", "4.21")
                self.add_violation_with_rule(
                    rule, file_path, i, line,
                    "Signal handling facilities - undefined behavior"
                )

            if '<csetjmp>' in line or '<setjmp.h>' in line:
                rule = self.rule_db.get_or_create_rule(
                    "21.10.2", Priority.REQUIRED, "No setjmp/longjmp", "4.21")
                self.add_violation_with_rule(
                    rule, file_path, i, line,
                    "setjmp/longjmp - use exceptions instead"
                )


# ============================================================================
# CHAPTERS 22-30: ADDITIONAL STANDARD LIBRARY
# ============================================================================

class StandardLibraryChecker(RuleChecker):
    """Checks Chapters 22-30 - Additional Standard Library"""

    def check(self, file_path: str, lines: List[str]) -> List[Violation]:
        self.violations = []
        self.check_assert(file_path, lines)
        self.check_errno(file_path, lines)
        self.check_smart_pointers(file_path, lines)
        self.check_character_handling(file_path, lines)
        self.check_locale(file_path, lines)
        self.check_containers(file_path, lines)
        self.check_algorithms(file_path, lines)
        self.check_io_streams(file_path, lines)
        return self.violations

    def check_assert(self, file_path: str, lines: List[str]):
        """Rule 22.3.1: Assert shall not use constant expression"""
        for i, line in enumerate(lines, 1):
            if re.search(r'\bassert\s*\(\s*(true|false|0|1)\s*\)', line):
                rule = self.rule_db.get_or_create_rule(
                    "22.3.1", Priority.REQUIRED, "assert with constant is pointless", "4.22")
                self.add_violation_with_rule(
                    rule, file_path, i, line,
                    "assert with constant expression"
                )

    def check_errno(self, file_path: str, lines: List[str]):
        """Rule 22.4.1: Only zero shall be assigned to errno"""
        for i, line in enumerate(lines, 1):
            if re.search(r'\berrno\s*=\s*[^0]', line):
                rule = self.rule_db.get_or_create_rule(
                    "22.4.1", Priority.REQUIRED, "Only zero to errno", "4.22")
                self.add_violation_with_rule(
                    rule, file_path, i, line,
                    "Only zero should be assigned to errno"
                )

    def check_smart_pointers(self, file_path: str, lines: List[str]):
        """Rule 23.11.1: Prefer make_unique/make_shared"""
        for i, line in enumerate(lines, 1):
            if re.search(r'(shared_ptr|unique_ptr)\s*<.*>\s*\(\s*new\s+', line):
                rule = self.rule_db.get_or_create_rule(
                    "23.11.1", Priority.ADVISORY, "Use make_unique/make_shared", "4.23")
                self.add_violation_with_rule(
                    rule, file_path, i, line,
                    "Raw pointer constructor - use make_unique or make_shared"
                )

    def check_character_handling(self, file_path: str, lines: List[str]):
        """Rule 24.5.1: Character handling functions"""
        for i, line in enumerate(lines, 1):
            if '<cctype>' in line or '<ctype.h>' in line:
                rule = self.rule_db.get_or_create_rule(
                    "24.5.1", Priority.REQUIRED, "No cctype functions", "4.24")
                self.add_violation_with_rule(
                    rule, file_path, i, line,
                    "Character handling functions have undefined behavior"
                )

    def check_locale(self, file_path: str, lines: List[str]):
        """Rule 25.5.1: No setlocale"""
        for i, line in enumerate(lines, 1):
            if 'setlocale' in line or 'std::locale::global' in line:
                rule = self.rule_db.get_or_create_rule(
                    "25.5.1", Priority.REQUIRED, "No setlocale", "4.25")
                self.add_violation_with_rule(
                    rule, file_path, i, line,
                    "setlocale has global effects"
                )

    def check_containers(self, file_path: str, lines: List[str]):
        """Rule 26.3.1: vector<bool> should not be used"""
        for i, line in enumerate(lines, 1):
            if 'vector<bool>' in line or 'vector< bool >' in line:
                rule = self.rule_db.get_or_create_rule(
                    "26.3.1", Priority.ADVISORY, "No vector<bool>", "4.26")
                self.add_violation_with_rule(
                    rule, file_path, i, line,
                    "vector<bool> is not a container - use vector<char>"
                )

    def check_algorithms(self, file_path: str, lines: List[str]):
        """Rules 28.x: Algorithms"""
        for i, line in enumerate(lines, 1):
            # Rule 28.6.1: std::move argument shall be non-const lvalue
            if 'std::move' in line:
                if 'const' in line:
                    rule = self.rule_db.get_or_create_rule(
                        "28.6.1", Priority.REQUIRED, "std::move on const", "4.28")
                    self.add_violation_with_rule(
                        rule, file_path, i, line,
                        "std::move on const object is ineffective"
                    )

    def check_io_streams(self, file_path: str, lines: List[str]):
        """Rule 30.0.1: C I/O functions shall not be used"""
        c_io_funcs = ['printf', 'scanf', 'fprintf', 'fscanf', 'sprintf', 'sscanf']

        for i, line in enumerate(lines, 1):
            for func in c_io_funcs:
                if re.search(rf'\b{func}\s*\(', line):
                    rule = self.rule_db.get_or_create_rule(
                        "30.0.1", Priority.REQUIRED, "No C I/O functions", "4.30")
                    self.add_violation_with_rule(
                        rule, file_path, i, line,
                        f"C I/O function {func} - use C++ streams"
                    )


# ============================================================================
# HEURISTIC CHECKS FOR RULES THAT STRICTLY NEED SEMANTIC ANALYSIS
# (added November 2026 for the Prog 6 workshop; approximations, see --show-ignored)
# ============================================================================

class HeuristicChecker(RuleChecker):
    """Approximations of four rules that a real tool checks with an AST or data-flow analysis.

    They are deliberately conservative: a miss is acceptable, a false alarm is not.
    """

    LITERAL = re.compile(r'"(?:[^"\\\n]|\\.)*"|\'(?:[^\'\\\n]|\\.)*\'')
    ESCAPE = re.compile(r'\\(?:x[0-9A-Fa-f]+|[0-7]{1,3}|u[0-9A-Fa-f]{4}|U[0-9A-Fa-f]{8})')
    MEMBER_SKIP = re.compile(r'^\s*(?:static|typedef|using|friend|enum|class|struct|template|virtual|'
                             r'explicit|operator|return|public|private|protected)\b')

    def check(self, file_path: str, lines: List[str]) -> List[Violation]:
        self.violations = []
        self.check_escape_termination(file_path, lines)
        self.check_member_init_order(file_path, lines)
        self.check_use_after_move(file_path, lines)
        self.check_read_before_set(file_path, lines)
        return self.violations

    # ---- Rule 5.13.2 -------------------------------------------------------
    def check_escape_termination(self, file_path: str, lines: List[str]):
        """Rule 5.13.2: octal/hex escapes and UCNs shall be terminated (by another escape or the end
        of the literal). "\\x41G" is ambiguous to a reader; "\\x41\\x47" and "\\x41" "G" are not."""
        for i, line in enumerate(lines, 1):
            for lit in self.LITERAL.finditer(line):
                body = lit.group(0)[1:-1]
                for esc in self.ESCAPE.finditer(body):
                    rest = body[esc.end():]
                    if rest and not rest.startswith('\\'):
                        rule = self.rule_db.get_or_create_rule(
                            "5.13.2", Priority.REQUIRED, "Escape sequences shall be terminated", "4.5")
                        self.add_violation_with_rule(
                            rule, file_path, i, line,
                            f"Escape sequence '{esc.group(0)}' is followed by '{rest[0]}'; end the literal "
                            f"or start another escape sequence after it (heuristic)")
                        break

    # ---- Rule 15.1.4 -------------------------------------------------------
    @staticmethod
    def _balanced_blocks_removed(text: str) -> str:
        """Replace every balanced {...} block by ';' (keeps statement boundaries)"""
        out, depth = [], 0
        for ch in text:
            if ch == '{':
                depth += 1
            elif ch == '}':
                depth -= 1
                if depth == 0:
                    out.append(';')
            elif depth == 0:
                out.append(ch)
        return ''.join(out)

    def _class_member_orders(self, text: str) -> Dict[str, Dict[str, int]]:
        """Map class name -> {member name: declaration index} for classes defined in text"""
        orders: Dict[str, Dict[str, int]] = {}
        for m in re.finditer(r'\b(?:class|struct)\s+(\w+)[^;{]*\{', text):
            name = m.group(1)
            start = m.end()
            depth, pos = 1, start
            while pos < len(text) and depth:
                depth += {'{': 1, '}': -1}.get(text[pos], 0)
                pos += 1
            body = self._balanced_blocks_removed(text[start:pos - 1])
            members: Dict[str, int] = {}
            for stmt in body.split(';'):
                stmt = re.sub(r'^\s*(?:public|private|protected)\s*:', '', stmt).strip()
                if not stmt or '(' in stmt or self.MEMBER_SKIP.match(stmt):
                    continue
                decl = re.search(r'(\w+)\s*(?:\[[^\]]*\])?\s*(?:=.*)?$', stmt)
                if decl and re.search(r'[\w>*&]\s+[*&]*\s*' + re.escape(decl.group(1)) + r'\b', stmt):
                    members.setdefault(decl.group(1), len(members))
            if members:
                orders[name] = members
        return orders

    def check_member_init_order(self, file_path: str, lines: List[str]):
        """Rule 15.1.4: members shall be initialized in declaration order (what -Wreorder tells you)"""
        text = ''.join(lines)
        orders = self._class_member_orders(text)
        # also learn class layouts from local headers, for out-of-class constructors
        base = Path(file_path).resolve().parent
        for inc in re.finditer(r'#\s*include\s*"([^"]+)"', text):
            for candidate in (base / inc.group(1), base / 'h' / inc.group(1), base.parent / inc.group(1)):
                if candidate.is_file():
                    try:
                        for k, v in self._class_member_orders(
                                candidate.read_text(encoding='utf-8', errors='ignore')).items():
                            orders.setdefault(k, v)
                    except OSError:
                        pass
                    break
        if not orders:
            return
        ctor = re.compile(r'(?:(\w+)\s*::\s*)?(\w+)\s*\(((?:[^()]|\([^()]*\))*)\)\s*(?:noexcept\s*)?'
                          r':\s*((?:[^{;]|\{[^{}]*\})*?)\s*\{')
        for m in ctor.finditer(text):
            cls = m.group(1) or m.group(2)
            if m.group(2) != cls or cls not in orders:
                continue
            members = orders[cls]
            init_names = []
            item, depth = '', 0
            for ch in m.group(4) + ',':
                if ch in '({[':
                    depth += 1
                elif ch in ')}]':
                    depth -= 1
                if ch == ',' and depth == 0:
                    n = re.match(r'\s*(\w+)\s*[({]', item)
                    if n and n.group(1) in members:
                        init_names.append(n.group(1))
                    item = ''
                else:
                    item += ch
            line_no = text.count('\n', 0, m.start()) + 1
            for a, b in zip(init_names, init_names[1:]):
                if members[a] > members[b]:
                    rule = self.rule_db.get_or_create_rule(
                        "15.1.4", Priority.ADVISORY, "Members shall be initialized in declaration order", "4.15")
                    self.add_violation_with_rule(
                        rule, file_path, line_no, lines[line_no - 1],
                        f"'{a}' is initialized before '{b}' but declared after it; the compiler uses "
                        f"declaration order, so the list is misleading (heuristic)")
                    break

    # ---- Rule 28.6.3 -------------------------------------------------------
    def check_use_after_move(self, file_path: str, lines: List[str]):
        """Rule 28.6.3: an object shall not be used while in a moved-from state (straight-line heuristic)"""
        moved: Dict[str, int] = {}   # variable -> brace depth at the move
        depth = 0
        for i, line in enumerate(lines, 1):
            for var in list(moved):
                if depth < moved[var]:
                    del moved[var]
                    continue
                code = re.sub(r'std::move\s*\(\s*' + re.escape(var) + r'\s*\)', '', line)
                if not re.search(r'\b' + re.escape(var) + r'\b', code):
                    continue
                reinit = re.search(r'\b' + re.escape(var) + r'\s*(?:=(?!=)|\.(?:reset|clear|assign|emplace|push_back)\s*\(|'
                                   r'\.swap\s*\()', code)
                if reinit:
                    del moved[var]
                    continue
                rule = self.rule_db.get_or_create_rule(
                    "28.6.3", Priority.REQUIRED, "No use of a moved-from object", "4.28")
                self.add_violation_with_rule(
                    rule, file_path, i, line,
                    f"'{var}' was passed to std::move earlier in this scope and is used again without "
                    f"being reassigned (heuristic)")
                del moved[var]
            for mv in re.finditer(r'std::move\s*\(\s*(\w+)\s*\)', line):
                if not re.match(r'\s*return\b', line) and not re.match(r'\s*' + mv.group(1) + r'\s*=', line):
                    moved[mv.group(1)] = depth
            depth += line.count('{') - line.count('}')

    # ---- Rule 11.6.2 -------------------------------------------------------
    def check_read_before_set(self, file_path: str, lines: List[str]):
        """Rule 11.6.2: value shall not be read before it is set (first use of an uninitialized local)"""
        pending: Dict[str, Tuple[int, int]] = {}   # var -> (declaration line, depth)
        depth = 0
        class_depths: List[int] = []
        decl = re.compile(r'^\s*(?:(?:const|volatile|static|unsigned|signed|long|short)\s+)*'
                          r'(?:int|float|double|char|bool|long|short|unsigned|size_t|u?int\d+_t|wchar_t)\s+'
                          r'(\w+)\s*;')
        for i, line in enumerate(lines, 1):
            if re.search(r'\b(?:class|struct)\s+\w+', line) and ';' not in line:
                class_depths.append(depth)
            in_class_body = bool(class_depths) and depth == class_depths[-1] + 1
            for var in list(pending):
                if depth < pending[var][1]:
                    del pending[var]
                    continue
                if not re.search(r'\b' + re.escape(var) + r'\b', line) or pending[var][0] == i:
                    continue
                written = re.search(r'(?:^|[;{]|\belse\b|\)|\bcase\b[^:]*:)\s*(?:\*\s*)?' + re.escape(var) +
                                    r'\s*(?:\[[^\]]*\])?\s*(?:=(?!=)|\+=|-=|\*=|/=|%=|&=|\|=|\^=|<<=|>>=)', line)
                ambiguous = re.search(r'&\s*' + re.escape(var) + r'\b|>>\s*' + re.escape(var) + r'\b|'
                                      r'\w+\s*\([^)]*\b' + re.escape(var) + r'\b[^)]*\)', line)
                if written or ambiguous:
                    del pending[var]        # set, or passed to something that may set it
                    continue
                rule = self.rule_db.get_or_create_rule(
                    "11.6.2", Priority.MANDATORY, "No read before set", "4.11")
                self.add_violation_with_rule(
                    rule, file_path, i, line,
                    f"'{var}' (declared without initializer on line {pending[var][0]}) is read here before "
                    f"any assignment in this scope (heuristic)")
                del pending[var]
            d = decl.match(line)
            if d and depth > 0 and not in_class_body:
                pending[d.group(1)] = (i, depth)
            depth += line.count('{') - line.count('}')
            while class_depths and depth <= class_depths[-1]:
                class_depths.pop()


# ============================================================================
# MAIN CHECKER
# ============================================================================

class CompleteMISRAChecker:
    """Main checker coordinating all rule checkers"""

    def __init__(self, rules_file: str = "misra_rules.txt"):
        self.rule_db = RuleDatabase(rules_file)
        self.checkers: List[RuleChecker] = []
        self.register_checkers()

    def register_checkers(self):
        """Register all rule checkers"""
        self.checkers = [
            Chapter0Checker(self.rule_db),
            Chapter4Checker(self.rule_db),
            Chapter5Checker(self.rule_db),
            Chapter6Checker(self.rule_db),
            Chapter7Checker(self.rule_db),
            Chapter8Checker(self.rule_db),
            Chapter9Checker(self.rule_db),
            Chapter10Checker(self.rule_db),
            Chapter11Checker(self.rule_db),
            Chapter12Checker(self.rule_db),
            Chapter13Checker(self.rule_db),
            Chapter14Checker(self.rule_db),
            Chapter15Checker(self.rule_db),
            Chapter16Checker(self.rule_db),
            Chapter17Checker(self.rule_db),
            Chapter18Checker(self.rule_db),
            Chapter19Checker(self.rule_db),
            Chapter21Checker(self.rule_db),
            StandardLibraryChecker(self.rule_db),
            HeuristicChecker(self.rule_db),
        ]

    @staticmethod
    def _strip_comments(raw_lines: List[str]) -> List[str]:
        """Blank out // and /* */ comments while keeping line numbers identical"""
        text = ''.join(raw_lines)
        text = re.sub(r'/\*.*?\*/', lambda m: '\n' * m.group(0).count('\n'), text, flags=re.S)
        text = re.sub(r'/\*.*\Z', lambda m: '\n' * m.group(0).count('\n'), text, flags=re.S)  # unterminated
        text = re.sub(r'//[^\n]*', '', text)
        lines = text.splitlines(keepends=True)
        while len(lines) < len(raw_lines):
            lines.append('\n')
        return lines[:len(raw_lines)]

    def check_file(self, file_path: str, filters: Dict = None) -> List[Violation]:
        """Check a file against all rules"""
        violations = []

        try:
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                raw_lines = f.readlines()
            lines = self._strip_comments(raw_lines)

            for checker in self.checkers:
                violations.extend(checker.check(file_path, lines))
            for v in violations:
                if 1 <= v.line_number <= len(raw_lines):
                    v.line_content = raw_lines[v.line_number - 1]

            if filters:
                violations = self._apply_filters(violations, filters)

            return violations

        except Exception as e:
            print(f"{Color.RED}✗ Error reading {file_path}: {e}{Color.RESET}")
            return []

    def _apply_filters(self, violations: List[Violation], filters: Dict) -> List[Violation]:
        """Apply filters to violations"""
        filtered = violations

        if 'priority' in filters:
            priority = Priority[filters['priority'].upper()]
            filtered = [v for v in filtered if v.rule.category == priority]

        if 'chapter' in filters:
            filtered = [v for v in filtered if v.rule.chapter == filters['chapter']]

        if 'rules' in filters:
            rule_ids = set(filters['rules'])
            filtered = [v for v in filtered if v.rule.rule_id in rule_ids]

        return filtered

    def generate_report(self, violations: List[Violation], verbose: bool = False):
        """Generate comprehensive report"""
        print(f"\n{Color.BOLD}{'='*80}{Color.RESET}")
        print(f"{Color.BOLD}MISRA C++ 2023 COMPLETE COMPLIANCE REPORT{Color.RESET}")
        print(f"{Color.BOLD}{'='*80}{Color.RESET}\n")

        if not violations:
            print(f"{Color.GREEN}✓ No violations found!{Color.RESET}\n")
        else:
            # Group by priority
            by_priority = defaultdict(list)
            for v in violations:
                by_priority[v.rule.category].append(v)

            # Summary
            print(f"{Color.BOLD}Summary:{Color.RESET}")
            print(f"  Total violations: {len(violations)}")
            for priority in [Priority.MANDATORY, Priority.REQUIRED, Priority.ADVISORY]:
                count = len(by_priority[priority])
                if count > 0:
                    icon = "🔴" if priority == Priority.MANDATORY else "🟡" if priority == Priority.REQUIRED else "🔵"
                    print(f"  {icon} {priority.value}: {count}")
            print()

            # Detailed violations
            if verbose:
                print(f"{Color.BOLD}Detailed Violations:{Color.RESET}\n")
                for priority in [Priority.MANDATORY, Priority.REQUIRED, Priority.ADVISORY]:
                    if priority in by_priority:
                        print(f"\n{Color.BOLD}{priority.value} Violations:{Color.RESET}\n")
                        for v in by_priority[priority]:
                            print(v)
                            print()

        # Coverage statistics
        self.print_coverage()

    def get_unimplemented_rules(self) -> List[Tuple[str, str, str]]:
        """Get list of rules that cannot be implemented with pattern matching

        Returns:
            List of tuples: (rule_id, short_reason, detailed_explanation)
        """
        unimplemented = [
            ("4.1.1", "C++17 conformance (documentation requirement)",
             "This is a documentation/process requirement, not a code-checkable rule. "
             "Covered by: compiling with -std=c++17 -pedantic-errors (g++/clang++)."),

            ("6.2.3", "Source code uniqueness (system-level requirement)",
             "Requires tracking symbol uniqueness across the entire project and linked libraries. "
             "Covered by: the linker (duplicate symbol errors) and clone detectors such as PMD CPD."),

            ("8.2.6", "std::bit_cast target type (requires semantic analysis)",
             "Finding std::bit_cast is trivial; deciding whether the target type is allowed needs the "
             "type system. Covered by: compiler diagnostics on the bit_cast constraints, clang-tidy."),

            ("13.1.2", "Virtual/non-virtual base mix (requires semantic analysis)",
             "Requires the full inheritance hierarchy across translation units. "
             "Covered by: clang-tidy (misc-*/cppcoreguidelines-*), commercial MISRA tools."),

            ("17.8.1", "Template instantiation tracking (requires full semantic analysis)",
             "Requires tracking template instantiations and specializations across the codebase. "
             "Covered by: commercial MISRA tools only."),
        ]
        return unimplemented

    def get_heuristic_rules(self) -> List[Tuple[str, str, str]]:
        """Rules that are approximated (added November 2026). A real tool uses an AST or data flow;
        these checks look at straight-line code in one file and may miss cases."""
        return [
            ("5.13.2", "Escape sequence termination (lexical heuristic)",
             "Flags an octal/hex escape or UCN in a literal that is directly followed by an ordinary "
             "character. Exact tool: any conforming compiler with -Wall."),
            ("11.6.2", "Read before set (straight-line heuristic)",
             "Flags the first use of an uninitialized local when it is not an assignment. No path "
             "sensitivity. Exact tools: g++ -Wuninitialized, cppcheck (uninitvar), clang-tidy."),
            ("15.1.4", "Member initialization order (declaration vs initializer list)",
             "Compares the constructor initializer list with the member declaration order of classes "
             "in this file and its local headers. Exact tool: g++/clang++ -Wreorder."),
            ("28.6.3", "Use after std::move (straight-line heuristic)",
             "Flags a later use of a variable passed to std::move in the same scope unless it is "
             "reassigned or reset. Exact tool: clang-tidy bugprone-use-after-move."),
        ]

    def print_ignored_rules_detail(self):
        """Print detailed information about unimplemented rules"""
        unimplemented = self.get_unimplemented_rules()

        print(f"\n{Color.BOLD}{'='*80}{Color.RESET}")
        print(f"{Color.BOLD}DETAILED ANALYSIS: RULES THAT CANNOT BE PATTERN-MATCHED{Color.RESET}")
        print(f"{Color.BOLD}{'='*80}{Color.RESET}\n")

        print(f"{Color.YELLOW}The following {len(unimplemented)} rules ({len(unimplemented)/178*100:.1f}% of total) require{Color.RESET}")
        print(f"{Color.YELLOW}full semantic analysis with an Abstract Syntax Tree (AST) parser.{Color.RESET}\n")

        for i, (rule_id, short_reason, detailed_explanation) in enumerate(unimplemented, 1):
            # Try to get the rule from the database
            rule = self.rule_db.get_rule(rule_id)

            print(f"{Color.BOLD}{i}. Rule {rule_id}{Color.RESET}")
            if rule:
                print(f"   Category: {Color.CYAN}{rule.category.value}{Color.RESET}")
                print(f"   Headline: {rule.headline}")
            print(f"   {Color.YELLOW}Why not implemented:{Color.RESET} {short_reason}")
            print(f"   {Color.YELLOW}Details:{Color.RESET} {detailed_explanation}")
            print()

        heuristics = self.get_heuristic_rules()
        print(f"{Color.BOLD}{'='*80}{Color.RESET}")
        print(f"{Color.BOLD}RULES CHECKED WITH A HEURISTIC (may miss cases, should not cry wolf){Color.RESET}")
        print(f"{Color.BOLD}{'='*80}{Color.RESET}\n")
        for i, (rule_id, short_reason, detailed_explanation) in enumerate(heuristics, 1):
            rule = self.rule_db.get_rule(rule_id)
            print(f"{Color.BOLD}{i}. Rule {rule_id}{Color.RESET}")
            if rule:
                print(f"   Category: {Color.CYAN}{rule.category.value}{Color.RESET}")
                print(f"   Headline: {rule.headline}")
            print(f"   {Color.GREEN}How it is approximated:{Color.RESET} {short_reason}")
            print(f"   {Color.GREEN}Details:{Color.RESET} {detailed_explanation}")
            print()

        print(f"{Color.BOLD}Summary:{Color.RESET}")
        print(f"  • {Color.GREEN}Pattern-based checking{Color.RESET} works for most MISRA rules")
        print(f"  • {Color.GREEN}Heuristics{Color.RESET} approximate 4 rules; use the named compiler flag or clang-tidy check to be sure")
        print(f"  • {Color.YELLOW}Semantic analysis{Color.RESET} required for the remaining 5 rules")
        print(f"  • To check these rules, use commercial tools like:")
        print(f"    - LDRA Tool Suite")
        print(f"    - PRQA QA·C++")
        print(f"    - Parasoft C++test")
        print(f"    - Or develop custom AST-based checker using Clang LibTooling")
        print()

    def print_coverage(self):
        """Print implementation coverage"""
        total = 178  # Total MISRA C++ 2023 rules
        implemented = sum(1 for r in self.rule_db.rules.values() if r.implemented)
        percentage = (implemented / total * 100) if total > 0 else 0

        print(f"\n{Color.BOLD}Rule Implementation Coverage:{Color.RESET}")
        print(f"  Implemented: {implemented}/{total} ({percentage:.1f}%)")

        # Coverage bar
        bar_length = 50
        filled = int(bar_length * percentage / 100)
        bar = '█' * filled + '░' * (bar_length - filled)
        color = Color.GREEN if percentage >= 90 else Color.YELLOW if percentage >= 70 else Color.RED
        print(f"  {color}{bar}{Color.RESET}")

        # By priority
        by_priority = defaultdict(lambda: {'total': 0, 'implemented': 0})
        for rule in self.rule_db.rules.values():
            by_priority[rule.category]['total'] += 1
            if rule.implemented:
                by_priority[rule.category]['implemented'] += 1

        print(f"\n{Color.BOLD}Coverage by Priority:{Color.RESET}")
        for priority in [Priority.MANDATORY, Priority.REQUIRED, Priority.ADVISORY]:
            stats = by_priority[priority]
            pct = (stats['implemented'] / stats['total'] * 100) if stats['total'] > 0 else 0
            print(f"  {priority.value:12s}: {stats['implemented']:3d}/{stats['total']:3d} ({pct:5.1f}%)")

        # Show unimplemented rules
        unimplemented = self.get_unimplemented_rules()
        print(f"\n{Color.BOLD}Rules Not Checked ({len(unimplemented)} rules - {len(unimplemented)/total*100:.1f}%):{Color.RESET}")
        print(f"  {Color.YELLOW}These rules require full semantic analysis or AST parsing:{Color.RESET}")
        for rule_id, short_reason, _ in unimplemented:
            print(f"    {Color.CYAN}•{Color.RESET} Rule {rule_id}: {short_reason}")
        print(f"\n  {Color.YELLOW}ℹ{Color.RESET}  Use --show-ignored flag for more details on why these cannot be pattern-matched")


# ============================================================================
# COMMAND LINE INTERFACE
# ============================================================================

def main():
    parser = argparse.ArgumentParser(
        description='MISRA C++ 2023 Complete Compliance Checker (95%+ Coverage)',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__
    )

    parser.add_argument('file', nargs='?', help='C++ file to check')
    parser.add_argument('--priority', choices=['MANDATORY', 'REQUIRED', 'ADVISORY'],
                       help='Filter by priority level')
    parser.add_argument('--chapter', help='Filter by chapter (e.g., 4.7, 4.9)')
    parser.add_argument('--rules', help='Comma-separated list of specific rules')
    parser.add_argument('--verbose', '-v', action='store_true', help='Show detailed output')
    parser.add_argument('--show-ignored', action='store_true',
                       help='Show detailed information about rules that cannot be checked')
    parser.add_argument('--format', choices=['report', 'gcc', 'json'], default='report',
                       help='report (default, human readable), gcc (file:line:col: warning: ... for editors), json (for tools)')
    parser.add_argument('--json', action='store_const', const='json', dest='format', help='same as --format json')

    args = parser.parse_args()

    # Initialize checker
    checker = CompleteMISRAChecker()

    # Handle --show-ignored flag
    if args.show_ignored:
        checker.print_ignored_rules_detail()
        return

    # Build filters
    filters = {}
    if args.priority:
        filters['priority'] = args.priority
    if args.chapter:
        filters['chapter'] = args.chapter
    if args.rules:
        filters['rules'] = args.rules.split(',')

    # Check file
    if not args.file:
        parser.print_help()
        return

    if not Path(args.file).exists():
        print(f"{Color.RED}✗ Error: File '{args.file}' not found{Color.RESET}")
        sys.exit(1)

    if args.format == 'report':
        print(f"\n{Color.BOLD}Checking: {args.file}{Color.RESET}")
    violations = checker.check_file(args.file, filters)
    if args.format == 'json':
        print(json.dumps(violations_to_json('misra-cpp-2023', args.file, violations), indent=2, ensure_ascii=False))
    elif args.format == 'gcc':
        for v in violations:
            print(f"{v.file_path}:{v.line_number}:1: warning: [MISRA C++ {v.rule.rule_id}] {v.description} ({v.rule.category.value})")
    else:
        checker.generate_report(violations, args.verbose)


def violations_to_json(tool: str, file_path: str, violations: List[Violation]) -> Dict:
    """Machine readable result; shared schema with the JSF checker (used by the VS Code extension)"""
    severity = {Priority.MANDATORY: 'error', Priority.REQUIRED: 'warning', Priority.ADVISORY: 'information'}
    return {
        'tool': tool,
        'file': file_path,
        'findings': [{
            'rule': v.rule.rule_id,
            'category': v.rule.category.value,
            'severity': severity.get(v.rule.category, 'warning'),
            'line': v.line_number,
            'column': 1,
            'message': v.description,
            'headline': v.rule.headline,
            'source': v.line_content.rstrip('\n'),
        } for v in violations],
    }


if __name__ == '__main__':
    main()
