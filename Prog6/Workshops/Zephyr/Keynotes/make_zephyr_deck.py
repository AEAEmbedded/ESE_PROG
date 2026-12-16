#!/usr/bin/env python3
"""Generate 'Workshop Zephyr 2026.pptx' from the CMake deck's Keynote theme.

HAN University of Applied Sciences - Programming 6 - Johan Korten

The CMake deck is used as a template: its slide master, layouts, theme and
notes master are copied unchanged, all 53 CMake slides are dropped, and the
Zephyr slides below are written in their place. Import the result in Keynote
and save as .key; the theme (Avenir Next Condensed, HAN pink E50856, logo on
the master) survives the round trip.

Usage:  python3 make_zephyr_deck.py
"""

import os
import re
import shutil
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
TEMPLATE = os.path.normpath(
    os.path.join(HERE, "..", "..", "CMake", "Keynotes", "Workshop CMake 2026.pptx")
)
OUTPUT = os.path.join(HERE, "Workshop Zephyr 2026.pptx")

FOOTER = "Prog 6 - Zephyr"

# ---------------------------------------------------------------- slide data
# (title, [body lines], section label top right, speaker notes)
# Section labels and notes are for the teacher; the notes follow DEMO.md.

TITLE_SLIDE = {
    "title": "Workshop on Zephyr",
    "kicker": "Programming 6",
    "lines": ["johan.korten@han.nl", "V1.0 Dec 2026"],
    "notes": "Intro van 30 minuten, daarna hands-on. Schrijf meteen op het bord: "
             "QEMU verlaten met Ctrl-A, dan X.",
}

SLIDES = [
    (
        "Today",
        [
            "30 minutes: what an RTOS is, what Zephyr is, the six steps",
            "Then hands-on, all six steps on your own laptop",
            "Everything runs on QEMU, nobody needs hardware",
        ],
        "",
        "Vraag wie de setup thuis heeft gedaan. Wie het niet gelukt is: laat meekijken "
        "bij de buurman, de concepten zijn het leerdoel, niet de installatie.",
    ),
    (
        "Workshop topics overview",
        [
            "CMake",
            "Unit testing",
            "Commenting",
            "Clean code (beyond SOLID)",
            "Patterns (Clean architecture)",
            "Zephyr: your first RTOS (today)",
        ],
        "",
        "Zephyr is de laatste workshop van de reeks en leunt op CMake.",
    ),
    (
        "The loop you already know",
        [
            "Arduino loop(): one loop, every job in turn",
            "The cyclic executive from the patterns workshop",
            "It works as long as every job is short",
        ],
        "Why an RTOS",
        "Begin bij wat ze kennen. Laat ze het probleem zelf aan zien komen.",
    ),
    (
        "Two jobs, one loop",
        [
            "Heartbeat: must tick every 100 ms",
            "Heavy work: takes 1 s, runs every 3 s",
            "What happens to the heartbeat while the heavy work runs?",
        ],
        "Why an RTOS",
        "Stel de vraag en laat stilte vallen. Het antwoord zien ze straks in "
        "02_superloop: gaten van ongeveer 1100 ms.",
    ),
    (
        "What an RTOS adds",
        [
            "Threads: each job gets its own flow of control",
            "Priorities: you declare what matters most",
            "Scheduler: runs the highest-priority thread that is ready",
            "Preemption: the slow thread is interrupted, not asked politely",
        ],
        "Why an RTOS",
        "Beeld op het bord: een chef die de belangrijkste taak voorrang geeft. "
        "Preemption is het woord dat ze moeten onthouden.",
    ),
    (
        "Why this matters here",
        [
            "Medical device: a measurement that freezes for a second is a safety problem",
            "Timing becomes a design decision instead of a side effect",
            "You will have to defend that decision in the final interview",
        ],
        "Why an RTOS",
        "Koppel aan de eindopdracht: prioriteiten zijn ontwerpkeuzes die ze moeten "
        "kunnen uitleggen.",
    ),
    (
        "What is Zephyr",
        [
            "An RTOS of the Linux Foundation: open source, vendor neutral",
            "Used by Nordic, ST, NXP and many medical device companies",
            "One source tree, hundreds of supported boards",
            "Built with CMake and Ninja, driven by the west tool",
        ],
        "Zephyr",
        "Vendor-neutraal is het verkoopargument: je code blijft bij een "
        "leverancierswissel overeind.",
    ),
    (
        "west is CMake with superpowers",
        [
            "west build -b qemu_cortex_m3",
            "equals cmake -S . -B build && cmake --build build",
            "plus board selection, Kconfig, devicetree, flashing and QEMU",
            "west build -p is pristine: the Zephyr rm -rf build",
        ],
        "Zephyr",
        "De brug naar de CMake-workshop. Verwijs naar de Zephyr-preview-slide uit dat "
        "deck.",
    ),
    (
        "Today's target: no hardware needed",
        [
            "qemu_cortex_m3, an emulated ARM Cortex-M3",
            "Workspace ~/zephyrproject, Zephyr v4.2.0",
            "Use a path without spaces. Not in iCloud, not in OneDrive",
            "Leave QEMU with Ctrl-A, then X",
        ],
        "Zephyr",
        "Het pad zonder spaties is de meest voorkomende oorzaak van rare build-fouten. "
        "Ctrl-A, X op het bord laten staan.",
    ),
    (
        "A Zephyr app is three files",
        [
            "CMakeLists.txt: four lines",
            "prj.conf: which software features are compiled in (Kconfig)",
            "src/main.c: your own code",
            "Result: one image with the whole RTOS and your app linked together",
        ],
        "Zephyr",
        "Vergelijk de vier regels CMakeLists.txt met wat ze in de CMake-workshop "
        "zelf moesten schrijven.",
    ),
    (
        "Six steps",
        [
            "01_hello: the toolflow",
            "02_superloop: the problem",
            "03_threads: the solution",
            "04_sensor_queue: threads that cooperate",
            "05_devicetree: hardware and configuration as data",
            "06_blinky: the same code on real hardware",
        ],
        "Hands-on",
        "Dit is de rode draad van de middag. Elke stap staat uitgewerkt in README.md.",
    ),
    (
        "01_hello: the toolflow",
        [
            "west build -b qemu_cortex_m3, then west build -t run",
            "Point out CMake configure and Ninja build in the output",
            "Goal: everyone has a working toolchain before we go on",
        ],
        "Hands-on",
        "Loop rond. Wie vastloopt: venv actief? Anders west build -p.",
    ),
    (
        "02_superloop: the problem",
        [
            "Heartbeat every 100 ms, heavy work of 1 s every 3 s",
            "Watch the timestamps: gaps of about 1100 ms",
            "This is your Arduino loop under pressure",
        ],
        "Hands-on",
        "Laat de output staan zodat iedereen het gat ziet. De QEMU-klok loopt sneller "
        "dan echte tijd; de onderlinge stempels kloppen wel.",
    ),
    (
        "03_threads: the solution",
        [
            "Each job becomes a thread: K_THREAD_DEFINE",
            "Priority: the lower the number, the more important",
            "The heartbeat now ticks right through the heavy work",
            "Experiment: swap the priorities and run again",
        ],
        "Hands-on",
        "Het omwisselen van de prioriteiten is de kern: de heartbeat verhongert, en dat "
        "is een ontwerpfout, geen toeval.",
    ),
    (
        "04_sensor_queue: threads that cooperate",
        [
            "Sensor thread writes readings into a k_msgq",
            "Monitor thread reads them and alarms above 38 degrees C",
            "No shared globals, so no race conditions",
            "Producer/consumer keeps the parts of a system decoupled",
        ],
        "Hands-on",
        "Knipoog naar de eindopdracht: de thermometer is er niet voor niets.",
    ),
    (
        "05_devicetree: hardware as data",
        [
            "Devicetree answers: what hardware is there and where? (.dts, app.overlay)",
            "Kconfig answers: which software features are compiled in? (prj.conf)",
            "Change the fever threshold in the overlay, rebuild, no C touched",
            "build/zephyr/zephyr.dts is the merged truth. Check it before you believe anything",
        ],
        "Hands-on",
        "Twee vragen uit elkaar houden, op het bord. Daarna menuconfig live tonen en "
        "met / naar PRINTK zoeken.",
    ),
    (
        "06_blinky: the same code on two boards",
        [
            "main.c never names a pin, it asks for DT_ALIAS(led0)",
            "XIAO nRF52840 and Pi Pico 2 W, flashed by dragging zephyr.uf2 onto a USB drive",
            "On the Pico 2 W the onboard LED hangs on the WiFi chip, so the overlay maps led0 to GP15",
            "A board difference solved in data, zero lines of C changed",
        ],
        "Hands-on",
        "Live op de XIAO: dubbel-tik reset, sleep zephyr.uf2, rode LED knippert. "
        "Dertig seconden, geen flasher, geen drivers.",
    ),
    (
        "Using an LLM with Zephyr",
        [
            "State version and board: Zephyr v4.2.0, qemu_cortex_m3",
            "Paste the complete error. Devicetree errors are cryptic and models are good at those",
            "Verify every CONFIG_ symbol in menuconfig. Models invent plausible ones",
            "Verify devicetree claims against build/zephyr/zephyr.dts",
            "Ask why, not just fix it. You explain your own code in the interview",
        ],
        "AI tips",
        "Deze vijf regels staan ook in README.md. Punt 3 en 4 zijn de twee waar ze "
        "zonder uitzondering tegenaan lopen.",
    ),
    (
        "Commands you need",
        [
            "source ~/zephyrproject/.venv/bin/activate",
            "west build -b qemu_cortex_m3",
            "west build -t run, quit with Ctrl-A then X",
            "west build -p after switching app or board",
            "west build -t menuconfig, search with /",
        ],
        "Hands-on",
        "Laat deze slide staan tijdens het zelfstandige deel.",
    ),
    (
        "Your turn",
        [
            "README.md has all six steps plus a troubleshooting table",
            "Start at 01_hello and work through in order",
            "Group assignment: blinky on both boards, green LED on the XIAO, "
            "another pin on the Pico by editing only the overlay",
        ],
        "Hands-on",
        "Plus: de experimenten uit 03 afmaken en in 04 een derde thread toevoegen die "
        "de alarmen telt.",
    ),
]

# ------------------------------------------------------------------ XML bits
NS = (
    'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
    'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
    'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"'
)
FONT = "Avenir Next Condensed Regular"
PINK = "E50856"


def esc(text):
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def font_tags(name):
    return (
        f'<a:latin typeface="{name}"/><a:ea typeface="{name}"/>'
        f'<a:cs typeface="{name}"/><a:sym typeface="{name}"/>'
    )


def footer_shape(shape_id):
    """Pink workshop name, bottom left, next to the HAN logo on the master."""
    return (
        f'<p:sp><p:nvSpPr><p:cNvPr id="{shape_id}" name="footer"/>'
        '<p:cNvSpPr txBox="1"/><p:nvPr/></p:nvSpPr>'
        '<p:spPr><a:xfrm><a:off x="1676400" y="12530000"/>'
        '<a:ext cx="9000000" cy="800000"/></a:xfrm>'
        '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></p:spPr>'
        '<p:txBody><a:bodyPr lIns="45719" rIns="45719" anchor="ctr"/><a:lstStyle/>'
        '<a:p><a:pPr algn="l"><a:buNone/></a:pPr>'
        f'<a:r><a:rPr lang="en-US" sz="3000" b="0" i="0">'
        f'<a:solidFill><a:srgbClr val="{PINK}"/></a:solidFill>{font_tags(FONT)}</a:rPr>'
        f"<a:t>{esc(FOOTER)}</a:t></a:r></a:p></p:txBody></p:sp>"
    )


def section_shape(shape_id, label):
    """Italic section name, top right, as used in the CMake deck."""
    return (
        f'<p:sp><p:nvSpPr><p:cNvPr id="{shape_id}" name="{esc(label)}"/>'
        '<p:cNvSpPr txBox="1"/><p:nvPr/></p:nvSpPr>'
        '<p:spPr><a:xfrm><a:off x="13000000" y="1796780"/>'
        '<a:ext cx="10899418" cy="900000"/></a:xfrm>'
        '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></p:spPr>'
        '<p:txBody><a:bodyPr lIns="45719" rIns="45719"/><a:lstStyle/>'
        '<a:p><a:pPr algn="r"><a:buNone/></a:pPr>'
        '<a:r><a:rPr lang="en-US" sz="3800" i="1">'
        '<a:solidFill><a:srgbClr val="000000"/></a:solidFill>'
        f"{font_tags('Arial')}</a:rPr><a:t>{esc(label)}</a:t></a:r></a:p>"
        "</p:txBody></p:sp>"
    )


def content_slide_xml(title, lines, section):
    """Layout 'Titel en Tekst': title placeholder plus one body placeholder."""
    paragraphs = "".join(
        '<a:p><a:pPr><a:lnSpc><a:spcPct val="110000"/></a:lnSpc><a:buNone/></a:pPr>'
        f'<a:r><a:rPr lang="en-US"/><a:t>{esc(line)}</a:t></a:r></a:p>'
        for line in lines
    )
    shapes = (
        f'<p:sp><p:nvSpPr><p:cNvPr id="102" name="{esc(title)}"/>'
        '<p:cNvSpPr txBox="1"/><p:nvPr><p:ph type="title"/></p:nvPr></p:nvSpPr>'
        '<p:spPr><a:prstGeom prst="rect"><a:avLst/></a:prstGeom></p:spPr>'
        "<p:txBody><a:bodyPr/><a:lstStyle/><a:p><a:pPr/>"
        f"<a:r><a:t>{esc(title)}</a:t></a:r></a:p></p:txBody></p:sp>"
        '<p:sp><p:nvSpPr><p:cNvPr id="103" name="body"/>'
        '<p:cNvSpPr txBox="1"/><p:nvPr><p:ph type="body" idx="1"/></p:nvPr></p:nvSpPr>'
        '<p:spPr><a:xfrm><a:off x="1688592" y="3069576"/>'
        '<a:ext cx="21824355" cy="9296401"/></a:xfrm>'
        '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></p:spPr>'
        f"<p:txBody><a:bodyPr><a:normAutofit/></a:bodyPr><a:lstStyle/>{paragraphs}"
        "</p:txBody></p:sp>"
    )
    if section:
        shapes += section_shape(104, section)
    shapes += footer_shape(105)
    return wrap_slide(shapes)


def title_slide_xml(data):
    lines = "".join(
        '<a:p><a:pPr><a:lnSpc><a:spcPct val="80000"/></a:lnSpc>'
        '<a:spcBef><a:spcPts val="1000"/></a:spcBef></a:pPr>'
        f'<a:r><a:rPr lang="en-US" sz="3000">{font_tags(FONT)}</a:rPr>'
        f"<a:t>{esc(line)}</a:t></a:r></a:p>"
        for line in data["lines"]
    )
    shapes = (
        '<p:sp><p:nvSpPr><p:cNvPr id="91" name="title"/><p:cNvSpPr txBox="1"/>'
        '<p:nvPr><p:ph type="body" sz="quarter" idx="1"/></p:nvPr></p:nvSpPr>'
        '<p:spPr><a:prstGeom prst="rect"><a:avLst/></a:prstGeom></p:spPr>'
        "<p:txBody><a:bodyPr/><a:lstStyle/><a:p><a:pPr/>"
        f"<a:r><a:t>{esc(data['title'])}</a:t></a:r></a:p></p:txBody></p:sp>"
        '<p:sp><p:nvSpPr><p:cNvPr id="92" name="kicker"/><p:cNvSpPr/>'
        '<p:nvPr><p:ph type="body" idx="21"/></p:nvPr></p:nvSpPr>'
        '<p:spPr><a:prstGeom prst="rect"><a:avLst/></a:prstGeom></p:spPr>'
        "<p:txBody><a:bodyPr/><a:lstStyle/>"
        '<a:p><a:pPr lvl="1" marL="0" indent="457200"><a:buSzTx/><a:buNone/>'
        f'<a:defRPr sz="5200"><a:solidFill><a:srgbClr val="{PINK}"/></a:solidFill>'
        f"{font_tags(FONT)}</a:defRPr></a:pPr>"
        f"<a:r><a:t>{esc(data['kicker'])}</a:t></a:r></a:p></p:txBody></p:sp>"
        '<p:sp><p:nvSpPr><p:cNvPr id="94" name="byline"/><p:cNvSpPr txBox="1"/>'
        "<p:nvPr/></p:nvSpPr>"
        '<p:spPr><a:xfrm><a:off x="1800225" y="11121881"/>'
        '<a:ext cx="20828000" cy="1609726"/></a:xfrm>'
        '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></p:spPr>'
        '<p:txBody><a:bodyPr lIns="45719" rIns="45719" anchor="ctr"/><a:lstStyle/>'
        f"{lines}</p:txBody></p:sp>"
    )
    return wrap_slide(shapes)


def wrap_slide(shapes):
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<p:sld {NS} showMasterSp="1" showMasterPhAnim="1"><p:cSld><p:spTree>'
        '<p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>'
        '<p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/>'
        '<a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>'
        f"{shapes}</p:spTree></p:cSld>"
        "<p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:sld>"
    )


def notes_xml(text):
    paragraphs = "".join(
        f'<a:p><a:r><a:rPr lang="nl-NL"/><a:t>{esc(part)}</a:t></a:r></a:p>'
        for part in text.split("\n")
    )
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        f"<p:notes {NS}><p:cSld><p:spTree>"
        '<p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>'
        '<p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/>'
        '<a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>'
        '<p:sp><p:nvSpPr><p:cNvPr id="2" name="Notes Placeholder"/>'
        '<p:cNvSpPr><a:spLocks noGrp="1"/></p:cNvSpPr>'
        '<p:nvPr><p:ph type="body"/></p:nvPr></p:nvSpPr><p:spPr/>'
        f"<p:txBody><a:bodyPr/><a:lstStyle/>{paragraphs}</p:txBody></p:sp>"
        "</p:spTree></p:cSld>"
        "<p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:notes>"
    )


def rels_xml(pairs):
    body = "".join(
        f'<Relationship Id="{rid}" Type="http://schemas.openxmlformats.org/'
        f'officeDocument/2006/relationships/{kind}" Target="{target}"/>'
        for rid, kind, target in pairs
    )
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/'
        f'relationships">{body}</Relationships>'
    )


# --------------------------------------------------------------- validation
def verify(parts):
    """Keynote refuses a package with one dangling reference, without saying which.

    So check three things before writing: every content-type override points at a
    part that exists, every relationship target exists, and every r:id used in a
    part is declared in that part's .rels.
    """
    errors = []

    types = parts["[Content_Types].xml"].decode("utf-8")
    for name in re.findall(r'<Override PartName="/([^"]+)"', types):
        if name not in parts:
            errors.append(f"content type override for missing part: {name}")

    for name, data in parts.items():
        if not name.endswith(".rels"):
            continue
        owner_dir = os.path.dirname(os.path.dirname(name))
        declared = set()
        for rid, target in re.findall(
            r'<Relationship Id="([^"]+)"[^>]*Target="([^"]+)"', data.decode("utf-8")
        ):
            declared.add(rid)
            if target.startswith("http") or "TargetMode" in target:
                continue
            resolved = os.path.normpath(os.path.join(owner_dir, target))
            if resolved not in parts:
                errors.append(f"{name}: target does not exist: {target}")

        owner = os.path.join(owner_dir, os.path.basename(name)[: -len(".rels")])
        if owner in parts:
            used = set(re.findall(rb'r:(?:id|embed|link)="([^"]+)"', parts[owner]))
            for rid in used:
                if rid.decode() not in declared:
                    errors.append(f"{owner}: uses undeclared {rid.decode()}")

    for name in parts:
        if name.startswith("ppt/slides/slide") and name.endswith(".xml"):
            if f"ppt/slides/_rels/{os.path.basename(name)}.rels" not in parts:
                errors.append(f"{name}: no .rels, so no layout")

    if errors:
        raise SystemExit("package is broken:\n  " + "\n  ".join(errors))


# -------------------------------------------------------------------- build
def main():
    with zipfile.ZipFile(TEMPLATE) as zin:
        parts = {name: zin.read(name) for name in zin.namelist()}

    # Keep everything except the CMake slides themselves.
    kept = {
        name: data
        for name, data in parts.items()
        if not name.startswith("ppt/slides/")
    }

    # Media referenced only by the dropped slides can go too.
    referenced = set()
    for name, data in kept.items():
        if name.endswith(".rels"):
            referenced.update(re.findall(rb'Target="\.\./media/([^"]+)"', data))
    kept = {
        name: data
        for name, data in kept.items()
        if not name.startswith("ppt/media/")
        or os.path.basename(name).encode() in referenced
    }

    deck = [(title_slide_xml(TITLE_SLIDE), TITLE_SLIDE["notes"], 7)]
    deck += [(content_slide_xml(t, b, s), n, 2) for t, b, s, n in SLIDES]

    slide_rids = []
    for index, (slide_xml, notes, layout) in enumerate(deck, start=1):
        kept[f"ppt/slides/slide{index}.xml"] = slide_xml.encode("utf-8")
        kept[f"ppt/notesSlides/notesSlide{index}.xml"] = notes_xml(notes).encode("utf-8")
        kept[f"ppt/slides/_rels/slide{index}.xml.rels"] = rels_xml(
            [
                ("rId1", "slideLayout", f"../slideLayouts/slideLayout{layout}.xml"),
                ("rId2", "notesSlide", f"../notesSlides/notesSlide{index}.xml"),
            ]
        ).encode("utf-8")
        kept[f"ppt/notesSlides/_rels/notesSlide{index}.xml.rels"] = rels_xml(
            [
                ("rId1", "notesMaster", "../notesMasters/notesMaster1.xml"),
                ("rId2", "slide", f"../slides/slide{index}.xml"),
            ]
        ).encode("utf-8")
        slide_rids.append(f"rId{100 + index}")

    # presentation.xml: replace the slide id list.
    pres = kept["ppt/presentation.xml"].decode("utf-8")
    ids = "".join(
        f'<p:sldId id="{256 + i}" r:id="{rid}"/>' for i, rid in enumerate(slide_rids)
    )
    pres = re.sub(r"<p:sldIdLst>.*?</p:sldIdLst>", f"<p:sldIdLst>{ids}</p:sldIdLst>", pres, flags=re.S)
    kept["ppt/presentation.xml"] = pres.encode("utf-8")

    # presentation.xml.rels: keep rId1..rId7 (props, master, theme, notes master),
    # then point rId101.. at the new slides.
    rels = kept["ppt/_rels/presentation.xml.rels"].decode("utf-8")
    keep_rels = re.findall(r'<Relationship Id="rId[1-7]"[^>]*/>', rels)
    if len(keep_rels) != 7:
        raise SystemExit(f"expected 7 non-slide relationships, found {len(keep_rels)}")
    new_rels = "".join(
        f'<Relationship Id="{rid}" Type="http://schemas.openxmlformats.org/'
        'officeDocument/2006/relationships/slide" '
        f'Target="slides/slide{i + 1}.xml"/>'
        for i, rid in enumerate(slide_rids)
    )
    kept["ppt/_rels/presentation.xml.rels"] = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/'
        f'relationships">{"".join(keep_rels)}{new_rels}</Relationships>'
    ).encode("utf-8")

    # [Content_Types].xml: one override per slide and per notes slide.
    types = kept["[Content_Types].xml"].decode("utf-8")
    types = re.sub(r'<Override PartName="/ppt/slides/slide\d+\.xml"[^>]*/>', "", types)
    # Drop overrides for media that only the CMake slides used.
    types = re.sub(
        r'<Override PartName="/([^"]+)"[^>]*/>',
        lambda m: m.group(0) if m.group(1) in kept else "",
        types,
    )
    overrides = "".join(
        f'<Override PartName="/ppt/slides/slide{i}.xml" ContentType='
        '"application/vnd.openxmlformats-officedocument.presentationml.slide+xml"/>'
        f'<Override PartName="/ppt/notesSlides/notesSlide{i}.xml" ContentType='
        '"application/vnd.openxmlformats-officedocument.presentationml.notesSlide+xml"/>'
        for i in range(1, len(deck) + 1)
    )
    types = types.replace("</Types>", overrides + "</Types>")
    kept["[Content_Types].xml"] = types.encode("utf-8")

    verify(kept)

    if os.path.exists(OUTPUT):
        shutil.copyfile(OUTPUT, OUTPUT + ".bak")
    with zipfile.ZipFile(OUTPUT, "w", zipfile.ZIP_DEFLATED) as zout:
        for name in sorted(kept):
            zout.writestr(name, kept[name])

    print(f"{OUTPUT}: {len(deck)} slides, {len(kept)} parts")


if __name__ == "__main__":
    main()
