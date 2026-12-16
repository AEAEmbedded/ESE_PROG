#!/usr/bin/env python3
"""
JSF AV C++ Coding Standards checker (teaching tool)
===================================================

Educational case study for the HAN Programming 6 workshop; not for commercial use and not a
compliance tool (see ../vscode-extension/LICENSE).

Pattern-based checker for a subset of the Joint Strike Fighter Air Vehicle C++ Coding
Standards (Lockheed Martin, Doc. 2RDU00001 Rev C, December 2005). The rule texts and the
rule type (shall / will / should) are read from JSF-AV-rules.md in this directory, so the
report quotes the real rule.

Like the MISRA checker in ../MISRA_CPP_23/MisraChecker this is a regex tool for the
workshop, not a compliance tool: no type information, no data flow. It implements about
70 of the 221 rules, chosen because they are checkable line by line and because they show
how JSF differs from MISRA C++:2023 (for example AV Rule 175: use 0, not NULL; AV Rule 208:
no exceptions; AV Rule 209: no int/short/long/float/double).

Usage:
    python3 jsf_av_checker.py file.cpp
    python3 jsf_av_checker.py directory/ [-v] [--type shall|will|should] [--rules 59,189]
    python3 jsf_av_checker.py file.cpp --skip-style      # drop the 4.9 Style rules (naming, braces, tabs)
    python3 jsf_av_checker.py directory/ --by-rule       # summary with every finding listed under its rule
    python3 jsf_av_checker.py --list                     # rules this checker implements
"""

import argparse
import json
import re
import shutil
import sys
import textwrap
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Dict, List, Optional, Set, Tuple

HERE = Path(__file__).resolve().parent
RULES_MD = HERE / "JSF-AV-rules.md"

STYLE_RULES = {"41", "42", "43", "47", "50", "51", "52", "60", "62"}
TYPE_ORDER = {"shall": 0, "will": 1, "should": 2}
TYPE_ICON = {"shall": "🔴", "will": "🟡", "should": "🔵"}
TYPE_LABEL = {"shall": "Shall (mandatory, verified)",
              "will": "Will (mandatory, not verified)",
              "should": "Should (advisory)"}


class Color:
    RESET, BOLD, RED, YELLOW, BLUE, CYAN, GREEN, DIM = (
        '\033[0m', '\033[1m', '\033[91m', '\033[93m', '\033[94m', '\033[96m', '\033[92m', '\033[2m')

    @classmethod
    def off(cls):
        for name in ("RESET", "BOLD", "RED", "YELLOW", "BLUE", "CYAN", "GREEN", "DIM"):
            setattr(cls, name, "")


@dataclass
class Rule:
    rule_id: str
    rule_type: str      # shall | will | should
    headline: str
    section: str


@dataclass
class Violation:
    rule: Rule
    file_path: str
    line_number: int
    line_content: str
    description: str


# ============================================================================
# RULE DATABASE (from JSF-AV-rules.md)
# ============================================================================

def load_rules(md_path: Path = RULES_MD) -> Dict[str, Rule]:
    rules: Dict[str, Rule] = {}
    if not md_path.is_file():
        return rules
    text = md_path.read_text(encoding="utf-8", errors="ignore")
    section = ""
    chunks = re.split(r"\n(?=#{2,5} )", text)
    for chunk in chunks:
        head, _, body = chunk.partition("\n")
        if head.startswith("### ") or head.startswith("#### "):
            section = head.lstrip("# ").strip()
        m = re.match(r"##### AV Rule (\d+(?:\.\d+)?)", head)
        if not m or m.group(1) in rules:
            continue
        first = re.split(r"\n\s*\n|\n\*\*", body.strip())[0]
        first = re.sub(r"\s+", " ", first).strip()
        t = re.search(r"\b(shall|will|should)\b", first)
        rules[m.group(1)] = Rule(m.group(1), t.group(1) if t else "will", first, section)
    return rules


# ============================================================================
# HELPERS
# ============================================================================

def strip_comments(raw_lines: List[str]) -> List[str]:
    """Blank out comments, keep line count"""
    text = ''.join(raw_lines)
    text = re.sub(r'/\*.*?\*/', lambda m: '\n' * m.group(0).count('\n'), text, flags=re.S)
    text = re.sub(r'/\*.*\Z', lambda m: '\n' * m.group(0).count('\n'), text, flags=re.S)
    text = re.sub(r'//[^\n]*', '', text)
    lines = text.splitlines(keepends=True)
    while len(lines) < len(raw_lines):
        lines.append('\n')
    return lines[:len(raw_lines)]


def strip_strings(line: str) -> str:
    """Replace string and char literal contents by placeholders"""
    return re.sub(r'"(?:[^"\\\n]|\\.)*"|\'(?:[^\'\\\n]|\\.)*\'', '""', line)


KEYWORDS = {'if', 'for', 'while', 'switch', 'catch', 'else', 'return', 'sizeof', 'do', 'case',
            'new', 'delete', 'throw', 'default', 'typedef', 'using', 'namespace', 'class', 'struct'}
BASIC_TYPES = r'(?:int|short|long|float|double|char|bool|void|auto|unsigned|signed|size_t|u?int\d+_t|U?Int\d+|wchar_t)'
SIGNATURE = re.compile(r'^\s*(?:(?:static|inline|virtual|explicit|constexpr|friend|extern)\s+)*'
                       r'(?:const\s+)?[\w:<>]+(?:\s*[*&]+)?\s+(?:\w+::)?(~?\w+|operator\s*\S+)\s*\((.*)\)\s*'
                       r'(?:const\s*)?(?:noexcept\s*)?(?:override\s*)?(?:=\s*(?:0|default|delete)\s*)?(?:\{|;|$)')


def is_signature(code: str) -> Optional[re.Match]:
    m = SIGNATURE.match(code)
    if m and m.group(1) not in KEYWORDS:
        return m
    return None


def split_params(params: str) -> List[str]:
    out, item, depth = [], '', 0
    for ch in params:
        if ch in '(<[{':
            depth += 1
        elif ch in ')>]}':
            depth -= 1
        if ch == ',' and depth == 0:
            out.append(item.strip()); item = ''
        else:
            item += ch
    if item.strip():
        out.append(item.strip())
    return out


# ============================================================================
# CHECKER
# ============================================================================

class JsfChecker:
    def __init__(self, rules: Dict[str, Rule]):
        self.rules = rules
        self.violations: List[Violation] = []
        self.implemented: Set[str] = set()
        self.file_path = ""
        self.raw: List[str] = []
        self.code: List[str] = []

    # ---- bookkeeping --------------------------------------------------------
    def rule(self, rule_id: str) -> Rule:
        if rule_id not in self.rules:
            self.rules[rule_id] = Rule(rule_id, "will", "(rule text not found in JSF-AV-rules.md)", "")
        return self.rules[rule_id]

    def add(self, rule_id: str, line_no: int, description: str):
        self.implemented.add(rule_id)
        line_no = max(1, min(line_no, len(self.raw)))
        self.violations.append(Violation(self.rule(rule_id), self.file_path, line_no,
                                         self.raw[line_no - 1], description))

    def check_file(self, file_path: str) -> List[Violation]:
        self.file_path = file_path
        self.violations = []
        try:
            self.raw = Path(file_path).read_text(encoding='utf-8', errors='ignore').splitlines(keepends=True)
        except OSError as e:
            print(f"{Color.RED}✗ Cannot read {file_path}: {e}{Color.RESET}")
            return []
        self.code = [strip_strings(l) for l in strip_comments(self.raw)]
        for check in (self.check_file_level, self.check_simple_patterns, self.check_preprocessor,
                      self.check_functions, self.check_control_flow, self.check_classes,
                      self.check_declarations, self.check_comments, self.check_style):
            check()
        self.violations.sort(key=lambda v: (v.line_number, v.rule.rule_id))
        return self.violations

    # ---- file level ---------------------------------------------------------
    def check_file_level(self):
        p = Path(self.file_path)
        ext = p.suffix.lower()
        if ext in ('.hpp', '.hh', '.hxx', '.h++'):
            self.add("53", 1, f"Header file extension '{ext}' – JSF requires '.h'")
        if ext in ('.cc', '.cxx', '.c++', '.cp'):
            self.add("54", 1, f"Implementation file extension '{ext}' – JSF requires '.cpp'")
        if ext == '.h':
            text = ''.join(self.code)
            guard = re.search(r'#\s*ifndef\s+(\w+)\s*\n\s*#\s*define\s+\1\b', text)
            if not guard:
                if re.search(r'#\s*pragma\s+once', text):
                    self.add("35", 1, "Uses #pragma once; JSF only allows the #ifndef/#define/#endif guard (AV Rule 27)")
                else:
                    self.add("35", 1, "Header file has no include guard")
        # AV Rule 133: introductory comment
        for i, line in enumerate(self.raw, 1):
            if line.strip():
                if not line.lstrip().startswith(('//', '/*')):
                    self.add("133", i, "File does not start with an introductory comment (file name, contents, legal information)")
                break
        # AV Rule 98: nonlocal names outside a namespace
        if 'namespace' not in ''.join(self.code):
            depth = 0
            for i, line in enumerate(self.code, 1):
                if depth == 0:
                    sig = is_signature(line)
                    if (sig and sig.group(1) != 'main' and line.rstrip().endswith('{')) or \
                            re.match(r'\s*(?:class|struct)\s+\w+[^;]*$', line):
                        self.add("98", i, "Nonlocal name defined outside any namespace (first occurrence in this file)")
                        break
                depth += line.count('{') - line.count('}')

    # ---- simple per-line patterns ------------------------------------------
    SIMPLE: List[Tuple[str, str, str]] = [
        ("17", r'\berrno\b', "errno used"),
        ("18", r'\boffsetof\s*\(', "offsetof used"),
        ("19", r'<locale\.h>|<clocale>|\bsetlocale\s*\(', "<locale.h> / setlocale used"),
        ("20", r'\bsetjmp\b|\blongjmp\b|<setjmp\.h>|<csetjmp>', "setjmp/longjmp used"),
        ("21", r'<signal\.h>|<csignal>|\bsignal\s*\(\s*SIG', "<signal.h> facilities used"),
        ("22", r'<stdio\.h>|<cstdio>|\b(?:s?printf|f?printf|scanf|sscanf|fopen|fclose|puts|gets|fgets|putchar|getchar|perror)\s*\(',
         "<stdio.h> input/output used"),
        ("23", r'\b(?:atof|atoi|atol)\s*\(', "atof/atoi/atol used"),
        ("24", r'(?<![\w.])(?:abort|exit|getenv|system)\s*\(', "abort/exit/getenv/system used"),
        ("25", r'<time\.h>|<ctime>|(?<![\w.>])(?:time|clock|localtime|gmtime|strftime|difftime|mktime)\s*\(',
         "<time.h> time handling used"),
        ("108", r'\w\s*\([^()]*,\s*\.\.\.\s*\)', "Function with a variable number of arguments"),
        ("140", r'\bregister\b', "register storage class used"),
        ("153", r'\bunion\b', "union used"),
        ("170", r'\*\s*\*\s*\*', "More than two levels of pointer indirection"),
        ("175", r'\bNULL\b', "NULL used; JSF (2005) says plain 0, MISRA C++:2023 says nullptr – either way, not NULL"),
        ("189", r'\bgoto\b', "goto used"),
        ("190", r'\bcontinue\s*;', "continue used"),
        ("205", r'\bvolatile\b', "volatile used – only allowed when directly interfacing with hardware; document it"),
        ("206", r'\bnew\b(?!\s*\()|\bdelete\b|\b(?:malloc|calloc|realloc|free)\s*\(',
         "Free store allocation/deallocation – not allowed after initialization"),
        ("208", r'\b(?:try|catch|throw)\b', "C++ exceptions (try/catch/throw) used"),
        ("200", r'\bfor\s*\(\s*;|\bfor\s*\([^;]*;[^;]*;\s*\)', "for loop with empty initialization or increment expression – use while"),
        ("149", r'(?<![\w.])0[0-7]+\b(?![.xXeE])', "Octal constant"),
        ("150", r'\b0[xX][0-9A-Fa-f]*[a-f][0-9A-Fa-f]*\b', "Hexadecimal constant with lowercase digits"),
        ("182", r'\breinterpret_cast\s*<|\(\s*(?:const\s+)?\w+\s*\*+\s*\)\s*[\w(&]', "Cast to or from a pointer type"),
        ("197", r'\bfor\s*\(\s*(?:float|double)\s', "Floating point loop counter"),
        ("188", r'^\s*(?!case\b|default\b|public\b|private\b|protected\b|signals\b|slots\b)[A-Za-z_]\w*\s*:\s*$',
         "Label used outside a switch statement"),
    ]

    def check_simple_patterns(self):
        compiled = [(rid, re.compile(rx), msg) for rid, rx, msg in self.SIMPLE]
        for i, line in enumerate(self.code, 1):
            if line.lstrip().startswith('#') and not line.lstrip().startswith('#include'):
                continue
            for rid, rx, msg in compiled:
                if rid in ("20", "22", "25", "19", "21") and '#include' in line and not rx.search(line):
                    continue
                if rid == "182" and line.lstrip().startswith('#'):
                    continue
                if rx.search(line):
                    if rid == "188" and '::' in line:
                        continue
                    self.add(rid, i, msg)

    # ---- preprocessor -------------------------------------------------------
    def check_preprocessor(self):
        guard = None
        for line in self.code:
            m = re.match(r'\s*#\s*ifndef\s+(\w+)', line)
            if m:
                guard = m.group(1)
                break
        for i, line in enumerate(self.code, 1):
            s = line.strip()
            if not s.startswith('#'):
                continue
            d = re.match(r'#\s*(\w+)\s*(.*)$', s)
            if not d:
                continue
            directive, rest = d.group(1), d.group(2)
            if directive == 'define':
                name = re.match(r'(\w+)(\(?)', rest)
                if name and name.group(2) == '(':
                    self.add("29", i, "Function-like macro – use an inline function")
                elif name and re.match(r'\w+\s+(?:[-+]?\d|"|\'|\()', rest):
                    self.add("30", i, "Constant defined with #define – use const (or an enum)")
                elif name and name.group(1) != guard:
                    self.add("31", i, "#define used for something other than the include guard")
            elif directive == 'include':
                inc = re.match(r'([<"])([^>"]+)[>"]', rest)
                if inc:
                    if re.search(r'\.(?:cpp|cc|cxx|c|inl|ipp|tpp)$', inc.group(2)):
                        self.add("32", i, f"#include of a non-header file '{inc.group(2)}'")
                    if inc.group(1) == '"':
                        self.add("33", i, "#include with \"...\" – JSF wants the <filename.h> notation (and no relative paths)")
            elif directive == 'pragma':
                self.add("26", i, "#pragma is not one of the allowed pre-processor directives")
            elif directive in ('if', 'elif', 'else', 'ifdef', 'ifndef', 'endif'):
                if directive in ('ifdef', 'if', 'elif') and guard is not None:
                    self.add("28", i, "#if/#ifdef used for something other than the include guard")
            elif directive in ('undef', 'line', 'error', 'warning'):
                self.add("26", i, f"#{directive} is not one of the allowed pre-processor directives")

    # ---- functions ----------------------------------------------------------
    def check_functions(self):
        n = len(self.code)
        i = 0
        depth = 0
        class_depths: List[int] = []
        while i < n:
            line = self.code[i]
            if re.search(r'\b(?:class|struct)\s+\w+', line) and ';' not in line:
                class_depths.append(depth)
            sig = is_signature(line)
            in_class_body = bool(class_depths) and depth == class_depths[-1] + 1
            if sig and line.rstrip().endswith('{') and sig.group(1) not in KEYWORDS:
                name, params = sig.group(1), split_params(sig.group(2))
                start = i
                # find end of body
                d = line.count('{') - line.count('}')
                j = i + 1
                while j < n and d > 0:
                    d += self.code[j].count('{') - self.code[j].count('}')
                    j += 1
                body = self.code[i + 1:j]
                # AV Rule 110: > 7 parameters
                if len([p for p in params if p and p != 'void']) > 7:
                    self.add("110", start + 1, f"Function '{name}' has {len(params)} parameters (max 7)")
                # AV Rule 97: arrays in interfaces
                if any(re.search(r'\w\s*\[', p) for p in params):
                    self.add("97", start + 1, f"Function '{name}' takes an array parameter – use a container class")
                # AV Rule 1: size
                lsloc = sum(l.count(';') for l in body)
                if lsloc > 200:
                    self.add("1", start + 1, f"Function '{name}' has about {lsloc} logical source lines (max 200)")
                # AV Rule 3: cyclomatic complexity
                ccn = 1 + sum(len(re.findall(r'\b(?:if|for|while|case|catch)\b|&&|\|\||\?', l)) for l in body)
                if ccn > 20:
                    self.add("3", start + 1, f"Function '{name}' has cyclomatic complexity {ccn} (max 20)")
                # AV Rule 113: single exit point
                returns = [k for k, l in enumerate(body) if re.search(r'^\s*return\b|[;{}]\s*return\b', l)]
                if len(returns) > 1:
                    self.add("113", start + 1 + returns[1] + 1,
                             f"Function '{name}' has {len(returns)} return statements (single exit point)")
                # AV Rule 119: direct recursion
                for k, l in enumerate(body):
                    if re.search(r'(?<![\w.>:])' + re.escape(name) + r'\s*\(', l) and name != 'main':
                        self.add("119", start + 1 + k + 1, f"Function '{name}' calls itself")
                        break
                # AV Rule 109 / 39: function definition in a header or class body
                if Path(self.file_path).suffix.lower() == '.h' and depth == 0 and not re.search(r'\b(?:inline|template)\b', line) \
                        and (i == 0 or not re.search(r'\btemplate\s*<', self.code[i - 1])):
                    self.add("39", start + 1, f"Function '{name}' is defined (not just declared) in a header file")
                # AV Rule 142: locals declared without initializer
                for k, l in enumerate(body):
                    m = re.match(r'^\s*(?:const\s+)?' + BASIC_TYPES + r'\s+(\w+)\s*;', l)
                    if m:
                        self.add("142", start + 1 + k + 1, f"Variable '{m.group(1)}' declared without an initial value")
            depth += line.count('{') - line.count('}')
            while class_depths and depth <= class_depths[-1]:
                class_depths.pop()
            i += 1

    # ---- control flow -------------------------------------------------------
    def check_control_flow(self):
        n = len(self.code)
        stack: List[Tuple[str, int, int]] = []   # (kind, depth_at_open, line)
        depth = 0
        switch_info: Dict[int, Dict] = {}
        in_case: Optional[Tuple[int, bool, bool]] = None  # (case line, has statements, last was terminator)
        if_chain: Optional[Dict] = None
        prev_end = ';'
        for i, line in enumerate(self.code, 1):
            s = line.strip()
            starts_statement = prev_end in ';{}:'
            if s:
                prev_end = s[-1]
            # AV Rule 59: braces around bodies
            m = re.match(r'^(if|else\s+if|while|for)\b\s*\((.*)$', s)
            if m and m.group(2).count('(') + 1 == m.group(2).count(')'):
                after = re.sub(r'.*\)', '', m.group(2), count=1) if m.group(2).endswith(')') else ''
                tail = m.group(2)
                # text after the closing parenthesis of the condition
                d, k = 1, 0
                while k < len(tail) and d:
                    d += {'(': 1, ')': -1}.get(tail[k], 0)
                    k += 1
                after = tail[k:].strip()
                if after and after != '{' and not after.startswith('{'):
                    self.add("59", i, f"Body of '{m.group(1)}' is not enclosed in braces")
                elif not after:
                    nxt = next((self.code[j].strip() for j in range(i, n) if self.code[j].strip()), '')
                    if not nxt.startswith('{'):
                        self.add("59", i, f"Body of '{m.group(1)}' is not enclosed in braces")
            elif re.match(r'^(?:\}\s*)?else\s*(?!if\b)(\S.*)?$', s):
                rest = re.match(r'^(?:\}\s*)?else\s*(?!if\b)(\S.*)?$', s).group(1) or ''
                if rest and not rest.startswith('{'):
                    self.add("59", i, "Body of 'else' is not enclosed in braces")
                elif not rest:
                    nxt = next((self.code[j].strip() for j in range(i, n) if self.code[j].strip()), '')
                    if not nxt.startswith('{'):
                        self.add("59", i, "Body of 'else' is not enclosed in braces")
            # AV Rule 160: assignment inside a condition / nested assignment
            cond = re.search(r'\b(?:if|while)\s*\((.*)$', s)
            cond_text = ''
            if cond:
                tail, d, k = cond.group(1), 1, 0
                while k < len(tail) and d:
                    d += {'(': 1, ')': -1}.get(tail[k], 0)
                    k += 1
                cond_text = tail[:k]
            if re.search(r'(?<![=!<>])=(?!=)', cond_text) or \
                    re.search(r'\breturn\b[^;]*(?<![=!<>])=(?!=)', s) or \
                    re.search(r'(?<![=!<>+\-*/%&|^])=(?!=)[^;,]*(?<![=!<>+\-*/%&|^])=(?!=)', re.sub(r'\bfor\s*\(.*', '', s)):
                self.add("160", i, "Assignment used inside an expression")
            # AV Rule 157: side effects on the right of && / ||
            if re.search(r'(?:&&|\|\|)[^;]*?(?:\+\+|--|(?<![=!<>])=(?!=))', s):
                self.add("157", i, "Right-hand operand of && or || has a side effect")
            # AV Rule 202: float equality
            if re.search(r'(?:==|!=)\s*-?\d*\.\d+|\d*\.\d+[fF]?\s*(?:==|!=)', s):
                self.add("202", i, "Floating point value tested for exact (in)equality")
            # AV Rule 213: operator precedence below arithmetic without parentheses
            if re.search(r'&&[^()]*\|\||\|\|[^()]*&&', s) or re.search(r'(?<![<>])(?:<<|>>)(?![<>=])[^()]*[+\-](?!\s*\d)|[+\-][^()]*(?<![<>])(?:<<|>>)(?![<>=])', s):
                self.add("213", i, "Mixed logical/shift and arithmetic operators without clarifying parentheses")
            # AV Rule 168: comma operator (outside parentheses, brackets, braces, declarations)
            code = s
            prev = None
            while prev != code:
                prev = code
                code = re.sub(r'\([^()]*\)|\[[^\[\]]*\]|\{[^{}]*\}|<[^<>;]*>', '', code)
            if starts_statement and re.search(r'[\w\)\]]\s*,\s*[\w\(]', code) and not s.startswith('for') and \
                    not re.match(r'(?:const\s+|static\s+)*[\w:]+(?:\s*[*&]+)?\s+\w+\s*(?:=|,|;)', code) and \
                    not re.match(r'(?:case|enum|return|using|template|typedef|#|class|struct|friend|public|private|protected)\b', code) \
                    and ':' not in code:
                self.add("168", i, "Comma operator used")

            # loops / switches for AV Rules 191, 193, 194, 196
            opened = re.match(r'^(?:\}\s*)?(?:else\s+)?(for|while|do|switch)\b', s)
            if opened and ('{' in s or not s.endswith(';')):
                kind = opened.group(1)
                stack.append((kind, depth, i))
                if kind == 'switch':
                    switch_info[i] = {'cases': 0, 'default': False, 'depth': depth}
            if stack and stack[-1][0] == 'switch':
                info = switch_info[stack[-1][2]]
                cm = re.match(r'^(case\b.*?:|default\s*:)', s)
                if cm:
                    if in_case and in_case[1] and not in_case[2]:
                        self.add("193", in_case[0], "Non-empty case clause is not terminated with break (fall-through)")
                    if s.startswith('default'):
                        info['default'] = True
                    else:
                        info['cases'] += 1
                    rest = s[cm.end():].strip()
                    has_stmt = bool(rest) and rest != '{'
                    term = bool(re.search(r'\b(?:break|return|throw)\b\s*;|\[\[fallthrough\]\]', rest))
                    in_case = (i, has_stmt, term)
                elif in_case and s and s not in ('{', '}'):
                    term = bool(re.search(r'\b(?:break|return|throw)\b\s*;|\[\[fallthrough\]\]', s))
                    in_case = (in_case[0], True, term)
            # AV Rule 191: break outside switch
            if re.search(r'\bbreak\s*;', s):
                inner = next((k for k in reversed(stack)), None)
                if inner and inner[0] != 'switch':
                    self.add("191", i, f"break used to leave a '{inner[0]}' loop")
            # AV Rule 192: if / else if chain without final else
            if re.match(r'^(?:\}\s*)?if\s*\(', s) and if_chain is None:
                if_chain = {'line': i, 'else_if': False, 'depth': depth}
            elif if_chain is not None:
                if re.match(r'^(?:\}\s*)?else\s+if\b', s):
                    if_chain['else_if'] = True
                elif re.match(r'^(?:\}\s*)?else\b', s):
                    if_chain = None
            depth += line.count('{') - line.count('}')
            if if_chain is not None and depth <= if_chain['depth'] and not s.endswith('{') and i > if_chain['line']:
                nxt = next((self.code[j].strip() for j in range(i, n) if self.code[j].strip()), '')
                if not re.match(r'^(?:\}\s*)?else\b', nxt):
                    if if_chain['else_if']:
                        raw_next = self.raw[i].strip() if i < len(self.raw) else ''
                        if not raw_next.startswith('//'):
                            self.add("192", if_chain['line'], "if / else if chain has no final else (nor a comment saying why)")
                    if_chain = None
            while stack and depth <= stack[-1][1] and i > stack[-1][2]:
                kind, _, at = stack.pop()
                if kind == 'switch':
                    if in_case and in_case[1] and not in_case[2]:
                        self.add("193", in_case[0], "Non-empty case clause is not terminated with break (fall-through)")
                    in_case = None
                    info = switch_info[at]
                    if not info['default']:
                        self.add("194", at, "switch without a final default clause")
                    if info['cases'] < 2:
                        self.add("196", at, f"switch with {info['cases']} case(s); needs at least two cases and a default")

    # ---- classes ------------------------------------------------------------
    def check_classes(self):
        n = len(self.code)
        i = 0
        while i < n:
            m = re.match(r'\s*(class|struct)\s+(\w+)[^;{]*(\{)?\s*$', self.code[i])
            if not m or (';' in self.code[i]):
                i += 1
                continue
            kind, name = m.group(1), m.group(2)
            start = i
            j = i if m.group(3) else i + 1
            while j < n and '{' not in self.code[j]:
                j += 1
            d, k = 0, j
            while k < n:
                d += self.code[k].count('{') - self.code[k].count('}')
                k += 1
                if d <= 0:
                    break
            body = self.code[j:k]
            text = ''.join(body)
            # AV Rule 67: public data in a class
            if kind == 'class':
                section, depth = 'private', 0
                for off, l in enumerate(body):
                    s = l.strip()
                    if depth == 1:
                        if re.match(r'(public|protected|private)\s*:', s):
                            section = s.split(':')[0].strip()
                        elif section in ('public', 'protected') and '(' not in s and \
                                re.match(r'(?:const\s+|static\s+|mutable\s+)*[\w:<>]+(?:\s*[*&]+)?\s+\w+\s*(?:\[[^\]]*\])?\s*(?:=[^;]*)?;', s) \
                                and not re.match(r'(?:typedef|using|enum|friend|static\s+const|constexpr)\b', s):
                            self.add("67", start + off + 1 + (j - i), f"{section} data member in class '{name}' – use private data (or a struct)")
                    depth += l.count('{') - l.count('}')
            # AV Rule 76: pointer members need copy constructor and assignment operator
            has_ptr = re.search(r'\w\s*\*\s*\w+\s*(?:\[[^\]]*\])?\s*;', text) is not None
            if has_ptr:
                if not re.search(re.escape(name) + r'\s*\(\s*(?:const\s+)?' + re.escape(name) + r'\s*&', text) or \
                        'operator=' not in text.replace(' ', ''):
                    self.add("76", start + 1, f"Class '{name}' holds a pointer but does not declare both a copy constructor and an assignment operator")
            # AV Rule 78: virtual functions need a virtual destructor
            if re.search(r'\bvirtual\b', text) and not re.search(r'virtual\s+~', text):
                self.add("78", start + 1, f"Class '{name}' has virtual functions but no virtual destructor")
            # AV Rule 75: member initialization order
            members: List[str] = []
            depth = 0
            for l in body:
                s = l.strip()
                if depth == 1 and '(' not in s and not re.match(r'(public|protected|private)\s*:|typedef|using|enum|friend|static|class|struct', s):
                    dm = re.match(r'(?:const\s+|mutable\s+)*[\w:<>]+(?:\s*[*&]+)?\s+(\w+)\s*(?:\[[^\]]*\])?\s*(?:=[^;]*|\{[^;]*\})?;', s)
                    if dm:
                        members.append(dm.group(1))
                depth += l.count('{') - l.count('}')
            self._check_init_order(name, members)
            i = k if k > i else i + 1

    def _check_init_order(self, cls: str, members: List[str]):
        if not members:
            return
        order = {m: k for k, m in enumerate(members)}
        text = ''.join(self.code)
        for m in re.finditer(r'(?:' + re.escape(cls) + r'\s*::\s*)?' + re.escape(cls) +
                             r'\s*\(((?:[^()]|\([^()]*\))*)\)\s*(?:noexcept\s*)?:\s*((?:[^{;]|\{[^{}]*\})*?)\s*\{', text):
            names = [re.match(r'\s*(\w+)', p).group(1) for p in split_params(m.group(2)) if re.match(r'\s*(\w+)\s*[({]', p)]
            names = [x for x in names if x in order]
            for a, b in zip(names, names[1:]):
                if order[a] > order[b]:
                    line_no = text.count('\n', 0, m.start()) + 1
                    self.add("75", line_no, f"'{a}' initialized before '{b}' but declared after it")
                    break

    # ---- declarations and expressions ---------------------------------------
    def check_declarations(self):
        unsigned_vars: Set[str] = set()
        float_vars: Set[str] = set()
        ptr_vars: Set[str] = set()
        for line in self.code:
            for m in re.finditer(r'\b(?:unsigned(?:\s+\w+)?|uint\d+_t|size_t|UInt\d+)\s+(\w+)\s*[;=,)]', line):
                unsigned_vars.add(m.group(1))
            for m in re.finditer(r'\b(?:float|double)\s+(\w+)\s*[;=,)]', line):
                float_vars.add(m.group(1))
            for m in re.finditer(r'\w\s*\*\s*(\w+)\s*[;=,)]', line):
                ptr_vars.add(m.group(1))
        depth = 0
        class_depths: List[int] = []
        for i, line in enumerate(self.code, 1):
            s = line.strip()
            if re.search(r'\b(?:class|struct)\s+\w+', line) and ';' not in line:
                class_depths.append(depth)
            # AV Rule 209: basic types
            if not s.startswith('#'):
                bt = re.search(r'(?<![\w:])(?:unsigned\s+|signed\s+)?(int|short|long|float|double)\b(?!\s+main\b)', s)
                if bt and not re.search(r'\btypedef\b|\busing\b', s):
                    self.add("209", i, f"Basic type '{bt.group(0).strip()}' used – use a project typedef with an explicit size (e.g. int32_t)")
            # AV Rule 152: multiple declarations on one line
            if re.match(r'(?:const\s+|static\s+)*' + BASIC_TYPES + r'(?:\s*[*&]+)?\s+\w+\s*(?:=[^,;()]*)?,\s*[*&]?\s*\w+', s) and '(' not in s.split(',')[0]:
                self.add("152", i, "Multiple variable declarations on one line")
            # AV Rule 151: magic numbers
            if not re.match(r'(?:#|case\b|enum\b|typedef\b|using\b)', s) and not re.search(r'\b(?:const|constexpr|static const)\b', s) \
                    and not re.match(r'(?:return\s+)?[01]\s*;', s):
                nums = [x for x in re.findall(r'(?<![\w.])(\d+(?:\.\d+)?)(?![\w.])', re.sub(r'\[\s*\d+\s*\]|<\s*\d+\s*>', '', s))
                        if x not in ('0', '1')]
                if nums and not re.match(r'(?:\w+\s*::\s*)?\w+\s*\(\s*\)\s*:', s):
                    self.add("151", i, f"Numeric literal {nums[0]} in code – use a named constant")
            # AV Rule 163: unsigned arithmetic
            for v in unsigned_vars:
                if re.search(r'\b' + re.escape(v) + r'\s*[-+/](?![=>])|(?<![-+/=<>*])[-+/]\s*\b' + re.escape(v) + r'\b|\w\s*\*\s*' + re.escape(v) + r'\b|\b' + re.escape(v) + r'\s*\*\s*\w', s):
                    self.add("163", i, f"Arithmetic on unsigned variable '{v}'")
                    break
            # AV Rule 202 with known float variables
            for v in float_vars:
                if re.search(r'\b' + re.escape(v) + r'\s*(?:==|!=)|(?:==|!=)\s*\b' + re.escape(v) + r'\b', s):
                    self.add("202", i, f"Floating point variable '{v}' tested for exact (in)equality")
                    break
            # AV Rule 197: float loop counters (known variables)
            fm = re.match(r'for\s*\(\s*(\w+)\s*=', s)
            if fm and fm.group(1) in float_vars:
                self.add("197", i, f"Floating point variable '{fm.group(1)}' used as loop counter")
            # AV Rule 215: pointer arithmetic
            for v in ptr_vars:
                if re.search(r'\b' + re.escape(v) + r'\s*(?:\+\+|--|[+\-]=|[+\-]\s*\w)', s) or re.search(r'(?:\+\+|--)\s*' + re.escape(v) + r'\b', s):
                    self.add("215", i, f"Pointer arithmetic on '{v}'")
                    break
            if re.search(r'\*\s*\(\s*\w+\s*[+\-]\s*\d+\s*\)', s):
                self.add("215", i, "Pointer arithmetic")
            # AV Rule 185: C-style casts
            for m in re.finditer(r'\(\s*(?:const\s+)?(?:unsigned\s+|signed\s+)?[A-Za-z_]\w*(?:\s*\*+|\s*&)?\s*\)\s*(?=[\w(&*-])', s):
                before = s[:m.start()]
                if re.search(r'(?:\w|\))\s*$', before) or re.search(r'\b(?:if|while|for|switch|return|sizeof|catch)\s*$', before) \
                        or re.search(r'\boperator\b', before) or re.match(r'\s*const\s*[;{=]', s[m.end():]):
                    continue
                if not s.startswith('#'):
                    self.add("185", i, "C-style cast – use static_cast / const_cast / reinterpret_cast")
                break
            # AV Rule 159: overloading && || unary &
            if re.search(r'\boperator\s*(?:&&|\|\|)\s*\(', s) or re.search(r'\boperator\s*&\s*\(\s*\)', s):
                self.add("159", i, "Overloading of &&, || or unary &")
            # AV Rule 186: unreachable code after return
            jump = re.match(r'(return|goto|break|continue|throw)\b', s)
            prev = next((self.code[j].strip() for j in range(i - 2, -1, -1) if self.code[j].strip()), '')
            conditional = re.match(r'^(?:\}\s*)?(?:if|else\s+if|while|for)\b.*\)\s*$|^(?:\}\s*)?else\s*$', prev) is not None
            if jump and not conditional and s.endswith(';') and i < len(self.code):
                nxt = self.code[i].strip()
                if nxt and not re.match(r'[}#]|case\b|default\b|else\b|\w+\s*:\s*$', nxt):
                    self.add("186", i + 1, f"Statement after '{jump.group(1)}' is unreachable")
            depth += line.count('{') - line.count('}')
            while class_depths and depth <= class_depths[-1]:
                class_depths.pop()

    # ---- comments -----------------------------------------------------------
    def check_comments(self):
        for i, raw in enumerate(self.raw, 1):
            code_part = strip_strings(raw)
            if '/*' in code_part:
                self.add("126", i, "C-style /* */ comment – only // comments are allowed")
            c = re.search(r'//(.*)$', code_part)
            if c:
                txt = c.group(1).strip()
                if re.search(r';\s*$|^\s*[{}]\s*$|^\s*(?:if|for|while|return|switch)\s*[\(;]|^\s*#\s*(?:include|define)\b|\)\s*\{\s*$', txt) \
                        and not re.search(r'\b(?:e\.g\.|i\.e\.|see|note|todo)\b', txt, re.I):
                    self.add("127", i, "Commented-out code – delete it (version control remembers)")

    # ---- style (section 4.9) -----------------------------------------------
    def check_style(self):
        for i, raw in enumerate(self.raw, 1):
            line = raw.rstrip('\n')
            code = self.code[i - 1]
            s = code.strip()
            if len(line) > 120:
                self.add("41", i, f"Line is {len(line)} characters long (max 120)")
            if '\t' in line:
                self.add("43", i, "Tab character used for indentation")
            # AV Rule 42: more than one expression-statement on a line
            stmts = re.sub(r'\bfor\s*\([^)]*\)', '', s).count(';')
            if stmts > 1 and not re.match(r'(?:const\s+)?' + BASIC_TYPES, s):
                self.add("42", i, "More than one statement on a line")
            # AV Rule 60: opening brace on the same line as code
            if re.search(r'[^\s{=(,]\s*\{\s*$', s) and not re.search(r'=\s*\{|\benum\b|\bnamespace\b|\bextern\b', s) \
                    and not re.search(r'\)\s*\{\s*\}|\{\s*\}', s):
                self.add("60", i, "Opening brace on the same line as the statement – JSF puts braces on their own line")
            # AV Rule 62: * and & attached to the name instead of the type
            if re.search(r'(?:^|[(,;])\s*(?:const\s+)?(?:' + BASIC_TYPES + r'|[A-Z]\w*)\s+[*&]+\s*[a-z_]\w*\s*(?:[=;,)]|\[)', s):
                self.add("62", i, "Put * and & with the type specifier (int* p), not the name (int *p)")
            # AV Rule 47: identifiers starting with underscore
            m = re.search(r'\b(?:' + BASIC_TYPES + r'|[A-Z]\w*)\s*[*&]?\s*(_\w*)\s*[=;,)(\[]', s)
            if m and not m.group(1).isupper():
                self.add("47", i, f"Identifier '{m.group(1)}' begins with an underscore")
            # AV Rule 50: type names start with uppercase
            m = re.search(r'\b(?:class|struct|enum|namespace)\s+([a-z]\w*)', s)
            if m and m.group(1) not in ('final', 'alignas'):
                self.add("50", i, f"Type/namespace name '{m.group(1)}' should begin with an uppercase letter")
            m = re.match(r'typedef\b.*\b([a-z]\w*)\s*;', s)
            if m:
                self.add("50", i, f"typedef name '{m.group(1)}' should begin with an uppercase letter")
            # AV Rule 51: function and variable names lowercase (with underscores, AV Rule 45)
            sig = is_signature(code)
            if sig and re.search(r'[A-Z]', sig.group(1)) and not sig.group(1)[0].isupper() and not sig.group(1).startswith('operator'):
                self.add("51", i, f"Function name '{sig.group(1)}' is not all lowercase (JSF wants lower_case_with_underscores)")
            else:
                m = re.match(r'(?:const\s+|static\s+)*(?:' + BASIC_TYPES + r'|[A-Z]\w*(?:<[^>]*>)?)(?:\s*[*&]+)?\s+([a-z]\w*[A-Z]\w*)\s*(?:=|;|,|\[|\{)', s)
                if m and not s.startswith('return'):
                    self.add("51", i, f"Variable name '{m.group(1)}' is not all lowercase (JSF wants lower_case_with_underscores)")
            # AV Rule 52: constants / enumerators lowercase
            m = re.search(r'\b(?:const|constexpr)\s+[\w:<>]+\s+([A-Z][A-Z0-9_]{2,})\s*=', s)
            if m:
                self.add("52", i, f"Constant '{m.group(1)}' should be lowercase")


# ============================================================================
# REPORTING
# ============================================================================

def find_sources(path: Path) -> List[Path]:
    if path.is_file():
        return [path]
    exts = {'.cpp', '.h', '.hpp', '.cc', '.cxx', '.hh', '.hxx', '.c++', '.h++', '.ino'}
    return sorted(p for p in path.rglob('*') if p.suffix.lower() in exts and p.is_file()
                  and not any(part in ('build', '.git', '.venv') for part in p.parts))


def wrap(text: str, indent: int, first_indent: Optional[int] = None) -> str:
    """Wrap rule text to the terminal width instead of cutting it off"""
    width = max(60, shutil.get_terminal_size((100, 24)).columns - 2)
    return textwrap.fill(text, width=width, initial_indent=' ' * (indent if first_indent is None else first_indent),
                         subsequent_indent=' ' * indent)


def print_file_report(file_path: str, violations: List[Violation], verbose: bool):
    print(f"\n{Color.BOLD}{file_path}{Color.RESET}")
    if not violations:
        print(f"  {Color.GREEN}✓ no findings{Color.RESET}")
        return
    by_type: Dict[str, List[Violation]] = defaultdict(list)
    for v in violations:
        by_type[v.rule.rule_type].append(v)
    counts = "  ".join(f"{TYPE_ICON[t]} {t}: {len(by_type[t])}" for t in ('shall', 'will', 'should') if by_type[t])
    print(f"  {len(violations)} finding(s)   {counts}")
    if verbose:
        for t in ('shall', 'will', 'should'):
            for v in by_type[t]:
                print(f"\n  {TYPE_ICON[t]} {Color.BOLD}AV Rule {v.rule.rule_id}{Color.RESET} [{t}] line {v.line_number}: "
                      f"{Color.CYAN}{v.description}{Color.RESET}")
                print(f"{Color.DIM}{wrap(v.rule.headline, 5)}{Color.RESET}")
                print(f"     → {v.line_content.strip()}")


def print_summary(all_violations: List[Violation], files: int, checker: JsfChecker, by_rule_detail: bool = False):
    print(f"\n{Color.BOLD}{'=' * 80}{Color.RESET}")
    print(f"{Color.BOLD}JSF AV C++ SUMMARY{Color.RESET}   files: {files}   findings: {len(all_violations)}")
    print(f"{Color.BOLD}{'=' * 80}{Color.RESET}")
    by_type = defaultdict(int)
    by_rule: Dict[str, int] = defaultdict(int)
    for v in all_violations:
        by_type[v.rule.rule_type] += 1
        by_rule[v.rule.rule_id] += 1
    for t in ('shall', 'will', 'should'):
        print(f"  {TYPE_ICON[t]} {TYPE_LABEL[t]:34s} {by_type[t]:5d}")
    if by_rule:
        print(f"\n{Color.BOLD}Per rule:{Color.RESET}")
        for rid, cnt in sorted(by_rule.items(), key=lambda kv: (-kv[1], float(kv[0]))):
            r = checker.rule(rid)
            head = f"  {TYPE_ICON[r.rule_type]} AV Rule {rid:6s} {cnt:4d}  "
            print(head + wrap(r.headline, len(head) + 1, 0).lstrip())
            if by_rule_detail:
                common = Path(all_violations[0].file_path).parent if files == 1 else None
                for v in sorted((v for v in all_violations if v.rule.rule_id == rid),
                                key=lambda v: (v.file_path, v.line_number)):
                    where = Path(v.file_path).name if files == 1 else v.file_path
                    print(f"        {Color.CYAN}{where}:{v.line_number}{Color.RESET}  {v.description}")
                    print(f"        {Color.DIM}→ {v.line_content.strip()}{Color.RESET}")
                print()
    print(f"\n{Color.DIM}Pattern-based teaching tool: it checks about 70 of the 221 JSF rules and has no type or "
          f"data-flow information. Rule texts: JSF-AV-rules.md (Lockheed Martin, 2005).{Color.RESET}")


def list_rules(checker: JsfChecker):
    ids = set()
    for rid, _, _ in JsfChecker.SIMPLE:
        ids.add(rid)
    ids |= {"1", "3", "26", "28", "29", "30", "31", "32", "33", "35", "39", "41", "42", "43", "47", "50", "51", "52",
            "53", "54", "59", "60", "62", "67", "75", "76", "78", "97", "98", "110", "113", "119", "126", "127",
            "133", "142", "151", "152", "157", "159", "160", "163", "168", "185", "186", "191", "192", "193",
            "194", "196", "197", "202", "209", "213", "215"}
    print(f"{Color.BOLD}Rules implemented ({len(ids)}):{Color.RESET}")
    for rid in sorted(ids, key=float):
        r = checker.rule(rid)
        style = " (style, skipped with --skip-style)" if rid in STYLE_RULES else ""
        head = f"  {TYPE_ICON[r.rule_type]} AV Rule {rid:6s} [{r.rule_type:6s}] "
        print(head + wrap(r.headline + style, len(head) + 1, 0).lstrip())


def main():
    ap = argparse.ArgumentParser(description="JSF AV C++ Coding Standards checker (teaching tool)",
                                 formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__)
    ap.add_argument('path', nargs='?', help='C++ file or directory')
    ap.add_argument('-v', '--verbose', action='store_true', help='list every finding with rule text and code line')
    ap.add_argument('--type', choices=['shall', 'will', 'should'], help='only this rule type')
    ap.add_argument('--rules', help='comma-separated rule numbers, e.g. 59,189,208')
    ap.add_argument('--by-rule', action='store_true', help='in the summary, list every finding (file:line, code) under its rule')
    ap.add_argument('--skip-style', action='store_true', help='skip the section 4.9 style rules (naming, braces, tabs, line length)')
    ap.add_argument('--list', action='store_true', help='list the rules this checker implements')
    ap.add_argument('--format', choices=['report', 'gcc', 'json'], default='report',
                    help='report (default), gcc (file:line:col: warning: ... for editors), json (for tools)')
    ap.add_argument('--json', action='store_const', const='json', dest='format', help='same as --format json')
    ap.add_argument('--no-color', action='store_true')
    args = ap.parse_args()
    if args.no_color or not sys.stdout.isatty():
        Color.off()

    rules = load_rules()
    if not rules:
        print(f"{Color.YELLOW}Warning: {RULES_MD.name} not found next to this script; rule texts will be missing.{Color.RESET}", file=sys.stderr)
    checker = JsfChecker(rules)
    if args.list:
        list_rules(checker)
        return
    if not args.path:
        ap.print_help()
        return
    path = Path(args.path)
    if not path.exists():
        print(f"{Color.RED}✗ '{args.path}' not found{Color.RESET}")
        sys.exit(1)
    files = find_sources(path)
    wanted = set(args.rules.split(',')) if args.rules else None
    everything: List[Violation] = []
    for f in files:
        vs = checker.check_file(str(f))
        if args.skip_style:
            vs = [v for v in vs if v.rule.rule_id not in STYLE_RULES]
        if args.type:
            vs = [v for v in vs if v.rule.rule_type == args.type]
        if wanted:
            vs = [v for v in vs if v.rule.rule_id in wanted]
        everything.extend(vs)
        if args.format == 'report':
            print_file_report(str(f), vs, args.verbose)
    if args.format == 'json':
        print(json.dumps(findings_to_json(everything, [str(f) for f in files]), indent=2, ensure_ascii=False))
    elif args.format == 'gcc':
        for v in everything:
            print(f"{v.file_path}:{v.line_number}:1: warning: [JSF AV Rule {v.rule.rule_id}] {v.description} ({v.rule.rule_type})")
    else:
        print_summary(everything, len(files), checker, args.by_rule)


def findings_to_json(violations: List[Violation], files: List[str]) -> Dict:
    """Machine readable result; same schema as the MISRA checker (used by the VS Code extension)"""
    severity = {'shall': 'error', 'will': 'warning', 'should': 'information'}
    return {
        'tool': 'jsf-av-cpp',
        'file': files[0] if len(files) == 1 else None,
        'files': files,
        'findings': [{
            'rule': v.rule.rule_id,
            'category': v.rule.rule_type,
            'severity': severity.get(v.rule.rule_type, 'warning'),
            'line': v.line_number,
            'column': 1,
            'message': v.description,
            'headline': v.rule.headline,
            'source': v.line_content.rstrip('\n'),
            'file': v.file_path,
        } for v in violations],
    }


if __name__ == '__main__':
    main()
