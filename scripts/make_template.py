"""Make assets/template.docx from one example report: keep the title page (and all styles, margins, headers/footers),
replace the per-lab values with {{PLACEHOLDERS}}, drop the body, and leave a {{BODY}} marker where the body starts.

usage:
  python make_template.py example.docx template.docx --title-end 25 --replace replace.json
  python make_template.py example.docx --list 40        # print paragraph indexes to find --title-end

replace.json: a list of replacements applied inside the title page (and headers/footers):
  [{"find": "5", "placeholder": "LAB_NUMBER", "paragraph": 7},
   {"find": "Реалізація фронтенд частини...", "placeholder": "TOPIC"},
   {"find": "2026", "placeholder": "YEAR"}]
"paragraph" is optional; without it the first occurrence in the title page is replaced.
"""
import argparse
import json
import sys

from docx import Document
from docx.oxml.ns import qn


def replace_once(p, find, placeholder):
    runs = list(p.runs)
    text = "".join(r.text for r in runs)
    start = text.find(find)
    if start < 0:
        return False
    end = start + len(find)
    pos = 0
    first = True
    for r in runs:
        r_start, r_end = pos, pos + len(r.text)
        pos = r_end
        if r_end <= start or r_start >= end:
            continue
        a = max(start, r_start) - r_start
        b = min(end, r_end) - r_start
        if first:
            r.text = r.text[:a] + "{{" + placeholder + "}}" + r.text[b:]
            first = False
        else:
            r.text = r.text[b:]
    return True


def strip_page_breaks(p):
    for br in p._p.xpath(".//*[local-name()='br'][@*[local-name()='type']='page']"):
        br.getparent().remove(br)
    p.paragraph_format.page_break_before = False


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("example")
    ap.add_argument("out", nargs="?")
    ap.add_argument("--title-end", type=int, help="index of the LAST title-page paragraph (see --list)")
    ap.add_argument("--replace", help="replace.json")
    ap.add_argument("--list", type=int, metavar="N", help="print the first N paragraphs with indexes and exit")
    args = ap.parse_args()
    doc = Document(args.example)
    paras = doc.paragraphs

    if args.list:
        for i, p in enumerate(paras[: args.list]):
            br = " [PAGE BREAK]" if p._p.xpath(".//*[local-name()='br'][@*[local-name()='type']='page']") or p.paragraph_format.page_break_before else ""
            print(f"{i:3d}: {p.text[:90]!r}{br}")
        return
    if not args.out or args.title_end is None:
        ap.error("out and --title-end are required (use --list to find the title page end)")

    title = paras[: args.title_end + 1]
    reps = []
    if args.replace:
        with open(args.replace, encoding="utf-8") as f:
            reps = json.load(f)
    for rep in reps:
        targets = [paras[rep["paragraph"]]] if "paragraph" in rep else title
        done = any(replace_once(p, rep["find"], rep["placeholder"]) for p in targets)
        if not done:
            for sec in doc.sections:
                for part in (sec.header, sec.footer, sec.first_page_header, sec.first_page_footer):
                    if any(replace_once(p, rep["find"], rep["placeholder"]) for p in part.paragraphs):
                        done = True
                        break
        print(("replaced " if done else "NOT FOUND ") + f"{rep['find'][:50]!r} -> {{{{{rep['placeholder']}}}}}")

    for p in title:
        strip_page_breaks(p)
    last = title[-1]._p
    body = doc.element.body
    started = False
    for child in list(body.iterchildren()):
        if child is last:
            started = True
            continue
        if not started or child.tag == qn("w:sectPr"):
            continue
        ppr = child.find(qn("w:pPr")) if child.tag == qn("w:p") else None
        if ppr is not None and ppr.find(qn("w:sectPr")) is not None:
            for c in list(child):
                if c.tag != qn("w:pPr"):
                    child.remove(c)
            continue
        body.remove(child)
    marker = doc.add_paragraph("{{BODY}}")
    doc.save(args.out)
    left = [p.text for p in doc.paragraphs if "{{" in p.text]
    print(f"saved {args.out}; placeholders: " + ", ".join(sorted({x for t in left for x in __import__('re').findall(r'\{\{[A-Z0-9_]+\}\}', t)})))


if __name__ == "__main__":
    main()
