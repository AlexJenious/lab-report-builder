"""Check a finished report .docx against rules.json. Works on generated reports and on reports edited by hand.

usage: python check_report.py <report.docx> [--rules ../rules.json]
exit code 1 when there are errors.
"""
import argparse
import json
import os
import re
import sys

from docx import Document

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL_DIR = os.path.dirname(HERE)
ALIGN_NAMES = {0: "left", 1: "center", 2: "right", 3: "justify", None: "left"}


def pattern_to_regex(pattern):
    out = ""
    i = 0
    tokens = re.split(r"(\{n\}|\{title\}|\{s\})", pattern)
    for t in tokens:
        if t == "{n}":
            out += r"(?P<n>\d+(?:\.\d+)?)"
        elif t == "{s}":
            out += r"\d+"
        elif t == "{title}":
            out += r"(?P<title>.+)"
        else:
            out += re.escape(t)
        i += 1
    return re.compile("^" + out + "$")


def loose_regex(pattern):
    """Recognize anything that looks like this kind of caption in any language, even with wrong punctuation:
    the letters of the pattern's prefix and the number, with any spaces/punctuation between them."""
    head = pattern.split("{title}")[0]
    out = r"^\s*"
    for token in re.split(r"(\{n\}|\{s\})", head):
        if token in ("{n}", "{s}"):
            out += r"\d+(?:[.\-]\d+)*"
        else:
            for part in re.split(r"[\W_]+", token):
                if part:
                    out += r"[\W_]*" + re.escape(part)
            out += r"[\W_]*"
    return re.compile(out, re.IGNORECASE)


def para_align(p):
    if p.alignment is not None:
        return ALIGN_NAMES.get(int(p.alignment), "left")
    style = p.style
    while style is not None:
        if style.paragraph_format.alignment is not None:
            return ALIGN_NAMES.get(int(style.paragraph_format.alignment), "left")
        style = style.base_style
    return "left"


def run_font(run, p):
    name = run.font.name
    size = run.font.size.pt if run.font.size else None
    style = p.style
    while style is not None and (name is None or size is None):
        name = name or style.font.name
        size = size or (style.font.size.pt if style.font.size else None)
        style = style.base_style
    return name, size


def has_image(p):
    return bool(p._p.xpath(".//*[local-name()='drawing' or local-name()='pict']"))


def has_page_break(p):
    return bool(p._p.xpath(".//*[local-name()='br'][@*[local-name()='type']='page']")) or bool(p.paragraph_format.page_break_before)


def body_items(doc):
    from docx.table import Table
    from docx.text.paragraph import Paragraph

    for child in doc.element.body.iterchildren():
        tag = child.tag.split("}")[1]
        if tag == "p":
            yield Paragraph(child, doc._body)
        elif tag == "tbl":
            yield Table(child, doc._body)


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("report")
    ap.add_argument("--rules", default=os.path.join(SKILL_DIR, "rules.json"))
    args = ap.parse_args()
    with open(args.rules, encoding="utf-8") as f:
        rules = json.load(f)
    doc = Document(args.report)
    errors, warnings = [], []

    margins = rules.get("page", {}).get("margins_cm")
    if margins:
        for i, s in enumerate(doc.sections):
            for side in ("top", "bottom", "left", "right"):
                actual = round(getattr(s, f"{side}_margin").cm, 2)
                if abs(actual - margins[side]) > 0.05:
                    errors.append(f"section {i}: {side} margin {actual} cm, rule {margins[side]} cm")

    el = rules.get("elements", {})
    font = rules.get("font", {})
    fig_cap = el.get("figure_caption", {})
    tab_cap = el.get("table_caption", {})
    fig_re = pattern_to_regex(fig_cap.get("pattern", "{n} {title}"))
    tab_re = pattern_to_regex(tab_cap.get("pattern", "{n} {title}"))
    fig_loose = loose_regex(fig_cap.get("pattern", "Fig {n}"))
    tab_loose = loose_regex(tab_cap.get("pattern", "Table {n}"))
    code_size = el.get("code", {}).get("size")
    allowed_sizes = {font.get("size"), code_size, el.get("table", {}).get("font_size")}
    allowed_sizes |= {v.get("size") for v in el.values() if isinstance(v, dict) and v.get("size")}
    allowed_fonts = {font.get("name"), el.get("code", {}).get("font")} | {v.get("font") for v in el.values() if isinstance(v, dict) and v.get("font")}
    allowed_fonts.discard(None)
    allowed_sizes.discard(None)
    placeholder_prefix = rules.get("placeholder_text", "[Screenshot: {what}]").split("{what}")[0].strip()

    items = list(body_items(doc))
    in_body = not any(has_page_break(x) for x in items if hasattr(x, "runs"))
    fig_numbers, tab_numbers = [], []
    body_aligns = {}
    for idx, item in enumerate(items):
        if not hasattr(item, "runs"):
            if in_body and tab_cap.get("pattern"):
                neighbor = items[idx - 1] if tab_cap.get("position", "above") == "above" else (items[idx + 1] if idx + 1 < len(items) else None)
                if neighbor is None or not hasattr(neighbor, "runs") or not tab_loose.match(neighbor.text):
                    warnings.append(f"table #{len(tab_numbers) + 1} has no caption {tab_cap.get('position', 'above')} it")
            continue
        p = item
        text = p.text.strip()
        if "{{" in text or "<<" in text:
            errors.append(f"unfilled placeholder: {text[:80]}")
        if not in_body:
            if has_page_break(p):
                in_body = True
                if not p.paragraph_format.page_break_before:
                    continue
            else:
                continue
        if placeholder_prefix and text.startswith(placeholder_prefix):
            warnings.append(f"screenshot still missing: {text[:100]}")
        if has_image(p):
            want = el.get("figure", {}).get("align", "center")
            if para_align(p) != want:
                errors.append(f"image paragraph #{idx} aligned {para_align(p)}, rule {want}")
            nxt = items[idx + 1] if idx + 1 < len(items) else None
            prv = items[idx - 1] if idx > 0 else None
            cap = nxt if fig_cap.get("position", "below") == "below" else prv
            if cap is None or not hasattr(cap, "runs") or not fig_loose.match(cap.text):
                errors.append(f"image paragraph #{idx} has no caption {fig_cap.get('position', 'below')} it")
            continue
        if not text:
            continue
        for kind, strict, loose, numbers, cap in (("figure", fig_re, fig_loose, fig_numbers, fig_cap), ("table", tab_re, tab_loose, tab_numbers, tab_cap)):
            if loose.match(text) and len(text) < 250:
                m = strict.match(text)
                if not m:
                    errors.append(f"{kind} caption format: '{text[:70]}' does not match '{cap.get('pattern')}'")
                else:
                    numbers.append(m.group("n"))
                if cap.get("align") and para_align(p) != cap["align"]:
                    errors.append(f"{kind} caption '{text[:40]}' aligned {para_align(p)}, rule {cap['align']}")
                break
        else:
            if len(text) > 120:
                a = para_align(p)
                body_aligns[a] = body_aligns.get(a, 0) + 1
                want = el.get("body", {}).get("align")
                if want and a != want:
                    warnings.append(f"long paragraph aligned {a}, rule {want}: '{text[:50]}...'")
        for run in p.runs:
            if not run.text.strip():
                continue
            name, size = run_font(run, p)
            if allowed_fonts and name and name not in allowed_fonts:
                errors.append(f"font '{name}' in '{run.text[:40]}' (allowed: {', '.join(sorted(allowed_fonts))})")
                break
            if allowed_sizes and size and size not in allowed_sizes:
                errors.append(f"font size {size} in '{run.text[:40]}' (allowed: {', '.join(str(s) for s in sorted(allowed_sizes))})")
                break

    for kind, numbers in (("figure", fig_numbers), ("table", tab_numbers)):
        flat = [n for n in numbers if "." not in n]
        if flat and [int(n) for n in flat] != list(range(1, len(flat) + 1)):
            errors.append(f"{kind} numbers are not sequential: {', '.join(flat)}")

    print(f"checked {args.report}")
    print(f"figures: {len(fig_numbers)}, tables: {len(tab_numbers)}")
    for e in errors:
        print(f"ERROR   {e}")
    for w in warnings:
        print(f"WARNING {w}")
    if not errors and not warnings:
        print("OK: no rule violations found")
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
