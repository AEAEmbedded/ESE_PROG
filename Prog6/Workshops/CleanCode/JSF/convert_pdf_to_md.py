#!/usr/bin/env python3
"""Convert JSF-AV-rules.pdf (Lockheed Martin, Rev C, Dec 2005) to Markdown.

Usage:  python3 convert_pdf_to_md.py [JSF-AV-rules.pdf] [JSF-AV-rules.md]
Needs pdftotext (poppler). Headings: "## 4 C++ CODING STANDARDS", "### 4.9 Style",
"#### 4.10.1 ...", and one "##### AV Rule n" per rule, so tools can parse the rule list.
"""
import re
import subprocess
import sys
from datetime import date
from pathlib import Path

pdf = Path(sys.argv[1] if len(sys.argv) > 1 else "JSF-AV-rules.pdf")
out = Path(sys.argv[2] if len(sys.argv) > 2 else "JSF-AV-rules.md")
raw = subprocess.run(["pdftotext", str(pdf), "-"], check=True, capture_output=True, text=True).stdout
lines = raw.replace("\f", "\n").split("\n")

drop = re.compile(r"^\s*(Doc\. No\. 2RDU00001 Rev C|Date: December 2005|\d{1,3})\s*$")
toc = re.compile(r"\.{4,}\s*\d+\s*$")
lines = [l.rstrip() for l in lines if not drop.match(l) and not toc.search(l)]

# cut table of contents and the garbled change-log table
try:
    a = next(i for i, l in enumerate(lines) if l.strip() == "TABLE OF CONTENTS")
    b = next(i for i, l in enumerate(lines) if l.strip() == "1 INTRODUCTION")
    lines = lines[:a] + ["*(Table of contents and change log omitted in this conversion; see the PDF.)*", ""] + lines[b:]
except StopIteration:
    pass

# merge detached bullets: k lines of "•" followed by k text lines
merged, i = [], 0
while i < len(lines):
    if lines[i].strip() == "•":
        k = 0
        while i < len(lines) and lines[i].strip() == "•":
            k += 1
            i += 1
        while i < len(lines) and not lines[i].strip():
            i += 1
        items = []
        while i < len(lines) and len(items) < k and lines[i].strip():
            items.append("- " + lines[i].strip())
            i += 1
        merged.extend([""] + items + [""])
        continue
    m = re.match(r"^\s*•\s*(.+)$", lines[i])
    merged.append("- " + m.group(1) if m else lines[i])
    i += 1
lines = merged

h1 = re.compile(r"^(\d+)\s+([A-Z][A-Z0-9 ,&+/\-]+)$")
h2 = re.compile(r"^(\d+\.\d+)\s+([A-Z].*)$")
h3 = re.compile(r"^(\d+\.\d+\.\d+)\s+([A-Z].*)$")
rule = re.compile(r"^AV Rule (\d+(?:\.\d+)?)(\s*\(.*\))?\s*$")
misra_ref = re.compile(r"^\(MISRA Rule [^)]*\)\s*$")
appx = re.compile(r"^APPENDIX ([A-Z])\s*(\(.*\))?\s*$")
label = re.compile(r"^(Rationale|Exception|Exceptions|Note|See also|Reference|References|Examples?):\s*(.*)$")
md, seen, i = [], set(), 0
while i < len(lines):
    s = lines[i].strip()
    r = rule.match(s)
    if r:
        extra = r.group(2) or ""
        j = i + 1
        while j < len(lines) and not lines[j].strip():
            j += 1
        if j < len(lines) and misra_ref.match(lines[j].strip()):
            extra += " " + lines[j].strip()
            i = j
        md.append(f"\n##### AV Rule {r.group(1)}{extra}\n")
        seen.add(r.group(1))
    elif h3.match(s):
        md.append(f"\n#### {s}\n")
    elif h2.match(s) and not re.match(r"^\d+\.\d+\s+\w+\s+(shall|will|should|is|are)\b", s):
        md.append(f"\n### {s}\n")
    elif h1.match(s) and len(s) < 60:
        md.append(f"\n## {s}\n")
    elif appx.match(s):
        ap = appx.match(s)
        md.append(f"\n## Appendix {ap.group(1)} {ap.group(2) or ''}".rstrip() + "\n")
    elif label.match(s):
        lm = label.match(s)
        md.append(f"\n**{lm.group(1)}:** {lm.group(2)}")
    else:
        md.append(lines[i])
    i += 1

text = re.sub(r"\n{3,}", "\n\n", "\n".join(md))
header = f"""# Joint Strike Fighter Air Vehicle C++ Coding Standards

**Lockheed Martin Corporation, Document 2RDU00001 Rev C, December 2005**

Markdown conversion of the public PDF (https://www.stroustrup.com/JSF-AV-rules.pdf) for the
HAN Programming 6 Clean Code workshop, generated with `convert_pdf_to_md.py` (pdftotext) on
{date.today().isoformat()}. Tables and the code samples in Appendix A lost their layout in the
conversion; when in doubt, consult the PDF in this directory. Each rule is a level-5 heading
(`##### AV Rule n`), so a search for "AV Rule 71" lands on the rule. Rule numbers 161 and 172 do
not occur in Rev C. Rule types: **shall** = mandatory and verified, **will** = mandatory but not
verified, **should** = advisory (see 4.2.1).

---
"""
out.write_text(header + text.lstrip("\n"), encoding="utf-8")
print(f"{out}: {len(seen)} rules")
