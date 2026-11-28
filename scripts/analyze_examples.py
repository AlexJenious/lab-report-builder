"""Compare several example reports (.docx) and summarize their formatting: what is the same in all of them
(-> a rule) and what differs (-> ask the user).

usage: python analyze_examples.py report1.docx report2.docx ... [--json out.json]
"""
import argparse
import json
import re
import sys
from collections import Counter, defaultdict

from docx import Document

ALIGN = {0: "left", 1: "center", 2: "right", 3: "justify"}
WORD_FIRST = re.compile(
    r"^\s*(?P<word>[^\W\d_]+)(?P<dot>\.?)(?P<sp1>\s*)(?P<num>\d+(?:[.\-]\d+)*)(?P<sep>\s*[.:–—\-]?\s*)(?P<title>.*)$"
)
NUMBER_FIRST = re.compile(
    r"^\s*(?P<num>\d+(?:[.\-]\d+)*)(?P<dot>\.?)\s*(?P<word>[^\W\d_]+)(?P<sep>\s*[.:–—\-]?\s*)(?P<title>.*)$"
)


def eff_align(p):
    if p.alignment is not None:
        return ALIGN.get(int(p.alignment), "left")
    s = p.style
    while s is not None:
        if s.paragraph_format.alignment is not None:
            return ALIGN.get(int(s.paragraph_format.alignment), "left")
        s = s.base_style
    return "left"


def eff(p, attr):
    v = getattr(p.paragraph_format, attr)
    s = p.style
    while v is None and s is not None:
        v = getattr(s.paragraph_format, attr)
        s = s.base_style
    return v


def cm(v):
    return None if v is None else round(v.cm, 2)


def pt(v):
    return None if v is None else round(v.pt, 1)


def run_props(p):
    names, sizes, bold, italic = Counter(), Counter(), Counter(), Counter()
    for r in p.runs:
        if not r.text.strip():
            continue
        n = len(r.text)
        name, size = r.font.name, r.font.size
        s = p.style
        while s is not None and (name is None or size is None):
            name = name or s.font.name
            size = size or s.font.size
            s = s.base_style
        names[name] += n
        sizes[pt(size)] += n
        bold[bool(r.font.bold if r.font.bold is not None else (p.style.font.bold if p.style is not None else False))] += n
        italic[bool(r.font.italic)] += n
    top = lambda c: c.most_common(1)[0][0] if c else None
    return {"font": top(names), "size": top(sizes), "bold": top(bold), "italic": top(italic)}


def has_image(p):
    return bool(p._p.xpath(".//*[local-name()='drawing' or local-name()='pict']"))


def has_break(p):
    return bool(p._p.xpath(".//*[local-name()='br'][@*[local-name()='type']='page']")) or bool(p.paragraph_format.page_break_before)


def items(doc):
    from docx.table import Table
    from docx.text.paragraph import Paragraph

    for child in doc.element.body.iterchildren():
        tag = child.tag.split("}")[1]
        if tag == "p":
            yield "p", Paragraph(child, doc._body)
        elif tag == "tbl":
            yield "t", Table(child, doc._body)


def sep_string(sep):
    norm = sep.strip()
    if not norm:
        return " "
    return (" " if sep.startswith(" ") else "") + norm + " "


def match_caption(text):
    """Language-independent caption shape: '<word>[.] <number><sep> <title>' or '<number>[.] <word><sep> <title>'."""
    m = WORD_FIRST.match(text)
    if m:
        pattern = f"{m.group('word')}{m.group('dot')}{' ' if m.group('sp1') else ''}{{n}}{sep_string(m.group('sep'))}{{title}}"
        return m.group("word"), pattern, "word_first", m.group("title").strip()
    m = NUMBER_FIRST.match(text)
    if m:
        return m.group("word"), f"{{n}}{m.group('dot')} {m.group('word')}{sep_string(m.group('sep'))}{{title}}", "number_first", m.group("title").strip()
    return None, None, None, ""


def analyze(path):
    doc = Document(path)
    res = {"file": path}
    s = doc.sections[0]
    res["margins_cm"] = {k: cm(getattr(s, f"{k}_margin")) for k in ("top", "bottom", "left", "right")}
    res["page_cm"] = [cm(s.page_width), cm(s.page_height)]
    res["page_numbers"] = any(
        part._element.xpath(".//*[local-name()='instrText' and contains(., 'PAGE')] | .//*[local-name()='fldSimple' and contains(@*[local-name()='instr'], 'PAGE')]")
        for sec in doc.sections for part in (sec.footer, sec.header)
    )
    res["different_first_page"] = any(sec.different_first_page_header_footer for sec in doc.sections)
    seq = list(items(doc))
    title, body_start = [], None
    for i, (kind, x) in enumerate(seq):
        if kind == "p" and has_break(x):
            if x.paragraph_format.page_break_before:
                body_start = i
            else:
                if x.text.strip():
                    title.append(x.text.strip())
                body_start = i + 1
            break
        if kind == "p" and x.text.strip():
            title.append(x.text.strip())
    res["title_page"] = title if body_start is not None else []
    res["title_page_found"] = body_start is not None
    body = seq[body_start or 0:]

    long_paras, headings, candidates, images, tables, short_lines = [], [], [], [], [], []
    for i, (kind, x) in enumerate(body):
        if kind == "t":
            hdr = x.rows[0].cells[0].paragraphs[0] if x.rows else None
            fill = x.rows[0].cells[0]._tc.xpath(".//*[local-name()='shd']/@*[local-name()='fill']") if x.rows else []
            sizes = Counter()
            for row in x.rows[1:3]:
                for c in row.cells:
                    for p in c.paragraphs:
                        sizes[run_props(p)["size"]] += 1
            tables.append({
                "cols": len(x.columns), "rows": len(x.rows),
                "header_bold": run_props(hdr)["bold"] if hdr else None,
                "header_fill": fill[0] if fill else None,
                "cell_size": sizes.most_common(1)[0][0] if sizes else None,
                "prev": body[i - 1][1].text.strip()[:80] if i and body[i - 1][0] == "p" else None,
                "next": body[i + 1][1].text.strip()[:80] if i + 1 < len(body) and body[i + 1][0] == "p" else None,
            })
            continue
        p = x
        text = p.text.strip()
        if has_image(p):
            images.append({"align": eff_align(p), "next": body[i + 1][1].text.strip()[:80] if i + 1 < len(body) and body[i + 1][0] == "p" else None,
                           "prev": body[i - 1][1].text.strip()[:80] if i and body[i - 1][0] == "p" else None})
            continue
        if not text:
            continue
        props = run_props(p)
        info = {"text": text[:90], "align": eff_align(p), "first_indent_cm": cm(eff(p, "first_line_indent")), "left_indent_cm": cm(eff(p, "left_indent")),
                "space_before_pt": pt(eff(p, "space_before")), "space_after_pt": pt(eff(p, "space_after")),
                "line_spacing": eff(p, "line_spacing") if not hasattr(eff(p, "line_spacing"), "pt") else pt(eff(p, "line_spacing")),
                "style": p.style.name if p.style is not None else None,
                "numbered": p._p.pPr is not None and p._p.pPr.numPr is not None, **props}
        if len(text) > 150:
            fallback = "long"
        elif len(text) < 80 and (props["bold"] or info["numbered"]) and not text.endswith((";", ",")):
            fallback = "heading"
        else:
            fallback = "short"
        word, pattern, form, cap_title = match_caption(text) if len(text) < 200 else (None, None, None, "")
        if word:
            prev_img = bool(i) and body[i - 1][0] == "p" and has_image(body[i - 1][1])
            next_img = i + 1 < len(body) and body[i + 1][0] == "p" and has_image(body[i + 1][1])
            prev_tab = bool(i) and body[i - 1][0] == "t"
            next_tab = i + 1 < len(body) and body[i + 1][0] == "t"
            info.update(word=word.casefold(), pattern=pattern, form=form, has_title=bool(cap_title), fallback=fallback,
                        adjacent="figure" if (prev_img or next_img) else ("table" if (prev_tab or next_tab) else None),
                        position="below" if (prev_img or prev_tab) else ("above" if (next_img or next_tab) else "?"))
            candidates.append(info)
        elif fallback == "long":
            long_paras.append(info)
        elif fallback == "heading":
            headings.append(info)
        else:
            short_lines.append(info)
    res.update(body_paragraphs=long_paras, headings=headings, caption_candidates=candidates, images=images, tables=tables)
    return res


def common(values):
    c = Counter(json.dumps(v, ensure_ascii=False, sort_keys=True) for v in values if v is not None)
    if not c:
        return None, {}
    total = sum(c.values())
    return json.loads(c.most_common(1)[0][0]), {k: round(v / total, 2) for k, v in c.most_common(4)}


def learn_captions(results):
    """Caption words are learned from paragraphs that sit right next to an image or a table, in any language.
    Other paragraphs starting with a learned word + number count as captions too; the rest go back to text."""
    votes = defaultdict(Counter)
    forms, titled = {}, defaultdict(list)
    for r in results:
        for c in r["caption_candidates"]:
            if c["adjacent"]:
                votes[c["word"]][c["adjacent"]] += 1
                forms[c["word"]] = c["form"]
                titled[c["word"]].append(c["has_title"])
    kinds = {w: v.most_common(1)[0][0] for w, v in votes.items() if sum(titled[w]) / len(titled[w]) >= 0.5}
    word_first_kinds = {k for w, k in kinds.items() if forms[w] == "word_first"}
    kinds = {w: k for w, k in kinds.items() if forms[w] == "word_first" or k not in word_first_kinds}
    for r in results:
        r["captions"] = []
        for c in r["caption_candidates"]:
            if c["word"] in kinds:
                c["kind"] = kinds[c["word"]]
                r["captions"].append(c)
            else:
                {"long": r["body_paragraphs"], "heading": r["headings"]}.get(c["fallback"], []).append(c)
    return kinds


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="+")
    ap.add_argument("--json")
    args = ap.parse_args()
    results = [analyze(f) for f in args.files]
    learn_captions(results)
    out = []
    say = out.append
    n = len(results)
    say(f"ANALYZED {n} FILE(S)")

    say("\n== PAGE")
    for key in ("margins_cm", "page_cm", "page_numbers", "different_first_page"):
        val, dist = common([r[key] for r in results])
        flag = "SAME IN ALL" if len(dist) == 1 else "DIFFERS"
        say(f"{key}: {json.dumps(val, ensure_ascii=False)}  [{flag}]")
        if len(dist) > 1:
            for r in results:
                say(f"    {r['file']}: {json.dumps(r[key], ensure_ascii=False)}")

    say("\n== TITLE PAGE (text before the first page break)")
    found = [r for r in results if r["title_page_found"]]
    if not found:
        say("no page break found in any file: find the end of the title page by hand (inspect_docx.py)")
    else:
        lines = defaultdict(list)
        for r in found:
            for idx, t in enumerate(r["title_page"]):
                lines[idx].append(t)
        for idx in sorted(lines):
            vals = lines[idx]
            if len(set(vals)) == 1 and len(vals) == len(found):
                say(f"  FIXED    {vals[0]}")
            else:
                uniq = list(dict.fromkeys(vals))
                say(f"  VARIES   " + " | ".join(u[:60] for u in uniq[:4]))

    say("\n== BODY PARAGRAPHS (long text)")
    all_body = [p for r in results for p in r["body_paragraphs"]]
    for key in ("font", "size", "align", "first_indent_cm", "line_spacing", "space_after_pt", "space_before_pt"):
        val, dist = common([p[key] for p in all_body])
        say(f"{key}: {val}   distribution {dist}")

    say("\n== CAPTIONS")
    for kind in ("figure", "table"):
        caps = [c for r in results for c in r["captions"] if c["kind"] == kind]
        if not caps:
            say(f"{kind}: none")
            continue
        for key in ("pattern", "position", "align", "italic", "bold", "size"):
            val, dist = common([c[key] for c in caps])
            say(f"{kind} {key}: {val}   distribution {dist}")
        per_file = defaultdict(Counter)
        for r in results:
            for c in r["captions"]:
                if c["kind"] == kind:
                    per_file[r["file"]][c["pattern"]] += 1
        if len({json.dumps(dict(v), sort_keys=True) for v in per_file.values()}) > 1:
            say(f"  {kind} patterns per file:")
            for f, c in per_file.items():
                say(f"    {f}: {dict(c)}")
        say(f"  examples: " + " | ".join(c["text"][:50] for c in caps[:3]))

    say("\n== IMAGES")
    imgs = [i for r in results for i in r["images"]]
    val, dist = common([i["align"] for i in imgs])
    say(f"count {len(imgs)}, align: {val} {dist}")

    say("\n== TABLES")
    tabs = [t for r in results for t in r["tables"]]
    say(f"count {len(tabs)}")
    for key in ("header_bold", "header_fill", "cell_size"):
        val, dist = common([t[key] for t in tabs])
        say(f"{key}: {val} {dist}")

    say("\n== HEADINGS (short bold or numbered lines) and how many files contain each")
    counts = Counter()
    fmt = {}
    for r in results:
        seen = set()
        for h in r["headings"]:
            key = re.sub(r"\s+", " ", h["text"].lower().strip(" :."))
            if key not in seen:
                counts[key] += 1
                seen.add(key)
                fmt.setdefault(key, h)
    for key, c in counts.most_common(25):
        h = fmt[key]
        say(f"  {c}/{n}  '{h['text'][:60]}'  align={h['align']} bold={h['bold']} numbered={h['numbered']} size={h['size']}")

    say("\n== FONTS USED IN BODY (all paragraphs)")
    fonts = Counter()
    for r in results:
        for group in ("body_paragraphs", "headings", "captions"):
            for p in r[group]:
                fonts[(p["font"], p["size"])] += 1
    for (f, s), c in fonts.most_common(8):
        say(f"  {f} {s}pt: {c} paragraphs")

    print("\n".join(out))
    if args.json:
        with open(args.json, "w", encoding="utf-8") as f:
            json.dump(results, f, ensure_ascii=False, indent=1)
        print(f"\nraw data: {args.json}")


if __name__ == "__main__":
    main()
