"""Build a lab report .docx from a content spec (spec.json) and formatting rules (rules.json).

usage: python build_report.py <spec.json> [--rules ../rules.json] [--template ../assets/template.docx]
"""
import argparse
import copy
import json
import os
import re
import sys

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL_DIR = os.path.dirname(HERE)

ALIGN = {
    "left": WD_ALIGN_PARAGRAPH.LEFT,
    "center": WD_ALIGN_PARAGRAPH.CENTER,
    "right": WD_ALIGN_PARAGRAPH.RIGHT,
    "justify": WD_ALIGN_PARAGRAPH.JUSTIFY,
}
PLACEHOLDER_RE = re.compile(r"\{\{([A-Z0-9_]+)\}\}")


def load_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def deep_merge(base, extra):
    out = copy.deepcopy(base)
    for k, v in (extra or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = deep_merge(out[k], v)
        else:
            out[k] = v
    return out


def replace_in_paragraph(p, values):
    runs = list(p.runs)
    if not runs:
        return
    text = "".join(r.text for r in runs)
    if "{{" not in text:
        return
    search_from = 0
    while True:
        text = "".join(r.text for r in runs)
        m = PLACEHOLDER_RE.search(text, search_from)
        if not m:
            break
        key = m.group(1)
        if key == "BODY":
            search_from = m.end()
            continue
        value = str(values.get(key, f"<<{key}?>>"))
        start, end = m.start(), m.end()
        pos = 0
        first = None
        for r in runs:
            r_start, r_end = pos, pos + len(r.text)
            pos = r_end
            if r_end <= start or r_start >= end:
                continue
            local_from = max(start, r_start) - r_start
            local_to = min(end, r_end) - r_start
            if first is None:
                first = r
                r.text = r.text[:local_from] + value + r.text[local_to:]
            else:
                r.text = r.text[local_to:]


def fill_placeholders(doc, values):
    def walk_paragraphs(container):
        for p in container.paragraphs:
            yield p
        for t in getattr(container, "tables", []):
            for row in t.rows:
                for cell in row.cells:
                    yield from walk_paragraphs(cell)

    for p in walk_paragraphs(doc):
        replace_in_paragraph(p, values)
    for section in doc.sections:
        for part in (section.header, section.footer, section.first_page_header, section.first_page_footer):
            for p in walk_paragraphs(part):
                replace_in_paragraph(p, values)


class Builder:
    def __init__(self, spec, rules, template):
        self.spec = spec
        self.rules = rules
        self.doc = Document(template)
        self.el = rules.get("elements", {})
        self.font = rules.get("font", {"name": "Times New Roman", "size": 14})
        self.counters = {"figure": 0, "table": 0, "section": 0, "subsection": 0}
        self.pending_page_break = False
        self.placeholders = []
        self.marker = None

    def style(self, kind):
        base = {"font": self.font.get("name"), "size": self.font.get("size"), "line_spacing": self.rules.get("line_spacing", 1.0)}
        body = self.el.get("body", {})
        for key in ("font", "size", "line_spacing"):
            if key in body:
                base[key] = body[key]
        return deep_merge(base, self.el.get(kind, {}))

    def apply_format(self, p, st):
        fmt = p.paragraph_format
        if st.get("align") in ALIGN:
            p.alignment = ALIGN[st["align"]]
        fmt.first_line_indent = Cm(st.get("first_line_indent_cm", 0) or 0)
        if st.get("hanging_indent_cm"):
            fmt.first_line_indent = Cm(-st["hanging_indent_cm"])
        fmt.left_indent = Cm(st.get("left_indent_cm", 0) or 0)
        fmt.right_indent = Cm(st.get("right_indent_cm", 0) or 0)
        fmt.space_before = Pt(st.get("space_before_pt", 0) or 0)
        fmt.space_after = Pt(st.get("space_after_pt", 0) or 0)
        if st.get("line_spacing"):
            fmt.line_spacing = st["line_spacing"]
        if st.get("keep_with_next"):
            fmt.keep_with_next = True
        if self.pending_page_break:
            fmt.page_break_before = True
            self.pending_page_break = False

    def add_run(self, p, text, st, bold=None, italic=None, underline=None, color=None, highlight=False):
        parts = str(text).split("\n")
        run = None
        for i, part in enumerate(parts):
            run = p.add_run(part)
            if i < len(parts) - 1:
                run.add_break(WD_BREAK.LINE)
            f = run.font
            name = st.get("font")
            if name:
                f.name = name
                rpr = run._r.get_or_add_rPr()
                fonts = rpr.find(qn("w:rFonts"))
                if fonts is None:
                    fonts = OxmlElement("w:rFonts")
                    rpr.insert(0, fonts)
                for attr in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
                    fonts.set(qn(attr), name)
            if st.get("size"):
                f.size = Pt(st["size"])
            f.bold = st.get("bold", False) if bold is None else bold
            f.italic = st.get("italic", False) if italic is None else italic
            if underline is not None:
                f.underline = underline
            c = color or st.get("color")
            if c:
                f.color.rgb = RGBColor.from_string(c.lstrip("#"))
            if highlight:
                hl = OxmlElement("w:highlight")
                hl.set(qn("w:val"), "yellow")
                run._r.get_or_add_rPr().append(hl)
        return run

    def new_paragraph(self):
        p = self.doc.add_paragraph()
        self.marker.addprevious(p._p)
        return p

    def paragraph(self, kind, text, label=None, prefix=""):
        st = self.style(kind)
        p = self.new_paragraph()
        self.apply_format(p, st)
        if label:
            lab = self.style("label")
            self.add_run(p, label + " ", st, bold=lab.get("bold", True), italic=lab.get("italic", False))
        self.add_run(p, prefix + str(text), st)
        return p

    def caption(self, kind, title):
        self.counters[kind] += 1
        st = self.style(f"{kind}_caption")
        pattern = st.get("pattern", "{n} {title}")
        n = self.counters[kind]
        if self.rules.get("numbering", {}).get(kind) == "per_section":
            n = f"{self.counters['section']}.{self.counters[kind]}"
        text = pattern.format(n=n, title=title, s=self.counters["section"])
        return self.paragraph(f"{kind}_caption", text)

    def figure(self, fig):
        st = self.style("figure")
        cap_pos = self.style("figure_caption").get("position", "below")
        if cap_pos == "above":
            self.caption("figure", fig["caption"])
        image = fig.get("image")
        if image and os.path.exists(image):
            p = self.new_paragraph()
            self.apply_format(p, deep_merge(st, {"first_line_indent_cm": 0}))
            width_cm = fig.get("width_cm") or st.get("max_width_cm", 16)
            try:
                from PIL import Image

                with Image.open(image) as im:
                    natural_cm = im.width / (im.info.get("dpi", (96, 96))[0] or 96) * 2.54
                width_cm = min(width_cm, max(natural_cm, 4))
            except Exception:
                pass
            p.add_run().add_picture(image, width=Cm(width_cm))
        else:
            what = fig.get("placeholder") or fig["caption"]
            ph = self.rules.get("placeholder_text", "[Screenshot: {what}]").format(what=what)
            p = self.new_paragraph()
            self.apply_format(p, deep_merge(self.style("figure"), {"first_line_indent_cm": 0}))
            self.add_run(p, ph, self.style("body"), highlight=True)
            self.placeholders.append(what)
        if cap_pos != "above":
            self.caption("figure", fig["caption"])

    def set_cell_border(self, cell, color, size):
        tc_pr = cell._tc.get_or_add_tcPr()
        borders = OxmlElement("w:tcBorders")
        for edge in ("top", "left", "bottom", "right"):
            b = OxmlElement(f"w:{edge}")
            b.set(qn("w:val"), "single")
            b.set(qn("w:sz"), str(size))
            b.set(qn("w:space"), "0")
            b.set(qn("w:color"), color)
            borders.append(b)
        tc_pr.append(borders)

    def table(self, t):
        st = self.style("table")
        cap_pos = self.style("table_caption").get("position", "above")
        if t.get("caption") and cap_pos == "above":
            self.caption("table", t["caption"])
        cols = len(t["columns"])
        rows = t.get("rows", [])
        table = self.doc.add_table(rows=1 + len(rows), cols=cols)
        self.marker.addprevious(table._tbl)
        table.alignment = 1
        text_width_cm = self.text_width_cm()
        weights = t.get("widths") or [1] * cols
        widths = [text_width_cm * w / sum(weights) for w in weights]
        tbl_pr = table._tbl.tblPr
        layout = OxmlElement("w:tblLayout")
        layout.set(qn("w:type"), "fixed")
        tbl_pr.append(layout)
        cell_st = {"font": st.get("font", self.font.get("name")), "size": st.get("font_size", self.font.get("size"))}
        for r_idx, values in enumerate([t["columns"]] + rows):
            row = table.rows[r_idx]
            if r_idx == 0 and st.get("repeat_header", True):
                tr_pr = row._tr.get_or_add_trPr()
                tr_pr.append(OxmlElement("w:tblHeader"))
            for c_idx in range(cols):
                cell = row.cells[c_idx]
                cell.width = Cm(widths[c_idx])
                self.set_cell_border(cell, st.get("border_color", "000000"), st.get("border_size", 4))
                if r_idx == 0 and st.get("header_fill"):
                    shd = OxmlElement("w:shd")
                    shd.set(qn("w:val"), "clear")
                    shd.set(qn("w:color"), "auto")
                    shd.set(qn("w:fill"), st["header_fill"])
                    cell._tc.get_or_add_tcPr().append(shd)
                p = cell.paragraphs[0]
                header = r_idx == 0
                p.alignment = ALIGN.get(st.get("header_align" if header else "cell_align", "center" if header else "left"))
                p.paragraph_format.first_line_indent = Cm(0)
                p.paragraph_format.space_after = Pt(0)
                p.paragraph_format.line_spacing = st.get("line_spacing", 1.0)
                value = values[c_idx] if c_idx < len(values) else ""
                self.add_run(p, value, cell_st, bold=st.get("header_bold", True) if header else False, italic=False)
        if t.get("caption") and cap_pos == "below":
            self.caption("table", t["caption"])
        spacer = self.style("after_table")
        if spacer.get("spacer", True):
            p = self.new_paragraph()
            self.apply_format(p, {"space_after_pt": 0, "line_spacing": 1.0})

    def text_width_cm(self):
        s = self.doc.sections[-1]
        return round((s.page_width - s.left_margin - s.right_margin) / 360000, 2)

    def code(self, text):
        st = self.style("code")
        for line in str(text).split("\n"):
            p = self.new_paragraph()
            self.apply_format(p, deep_merge(st, {"space_after_pt": st.get("space_after_pt", 0)}))
            self.add_run(p, line if line else " ", st)

    def link(self, label, url):
        st = self.style("link")
        p = self.new_paragraph()
        self.apply_format(p, st)
        if st.get("marker"):
            self.add_run(p, st["marker"] + " ", st)
        if label:
            self.add_run(p, label + ("\n" if st.get("url_on_new_line", True) else " "), st)
        r_id = self.doc.part.relate_to(url, RT.HYPERLINK, is_external=True)
        h = OxmlElement("w:hyperlink")
        h.set(qn("r:id"), r_id)
        tmp = self.add_run(p, url, st, underline=True, color=st.get("link_color", "0563C1"))
        h.append(tmp._r)
        p._p.append(h)

    def list_items(self, items, numbered=False):
        st = self.style("list_item")
        marker = st.get("marker", "–")
        for i, item in enumerate(items, 1):
            prefix = f"{i}. " if numbered else f"{marker} "
            self.paragraph("list_item", item, prefix=prefix)

    def blocks(self, blocks):
        if isinstance(blocks, str):
            blocks = [{"p": blocks}]
        for b in blocks:
            if "p" in b:
                self.paragraph("body", b["p"], label=b.get("label"))
            elif "subheading" in b:
                self.counters["subsection"] += 1
                fmt = self.style("subsection_heading").get("number_format", "{s}.{n}. ")
                prefix = fmt.format(s=self.counters["section"], n=self.counters["subsection"]) if fmt else ""
                self.paragraph("subsection_heading", b["subheading"], prefix=prefix)
            elif "bullets" in b:
                self.list_items(b["bullets"])
            elif "numbered" in b:
                self.list_items(b["numbered"], numbered=True)
            elif "code" in b:
                self.code(b["code"])
            elif "figure" in b:
                self.figure(b["figure"])
            elif "table" in b:
                self.table(b["table"])
            elif "link" in b:
                self.link(b["link"].get("label"), b["link"]["url"])
            elif "page_break" in b:
                self.pending_page_break = True
            else:
                raise ValueError(f"unknown block: {json.dumps(b, ensure_ascii=False)[:120]}")

    def sections(self, sections):
        fmt = self.style("section_heading").get("number_format", "{n}. ")
        for section in sections:
            self.counters["section"] += 1
            self.counters["subsection"] = 0
            if self.rules.get("numbering", {}).get("figure") == "per_section":
                self.counters["figure"] = 0
            if self.rules.get("numbering", {}).get("table") == "per_section":
                self.counters["table"] = 0
            prefix = fmt.format(n=self.counters["section"]) if fmt else ""
            self.paragraph("section_heading", section["title"], prefix=prefix)
            self.blocks(section.get("blocks", []))

    def fmt_text(self, text):
        return str(text).format(**{k: v for k, v in self.spec.items() if isinstance(v, (str, int, float))})

    def structure(self):
        for item in self.rules.get("structure", []):
            kind = item["type"]
            if kind == "page_break":
                self.pending_page_break = True
            elif kind == "heading":
                self.paragraph(item.get("element", "heading"), self.fmt_text(item["text"]))
            elif kind == "text":
                value = self.spec.get(item["key"])
                if value is None:
                    if item.get("required"):
                        raise ValueError(f"spec is missing '{item['key']}'")
                    continue
                if isinstance(value, list):
                    self.blocks(value)
                else:
                    self.paragraph(item.get("element", "body"), value, label=item.get("label"))
            elif kind == "tasks":
                fmt = item.get("number_format", "{n}. ")
                for i, task in enumerate(self.spec.get(item.get("key", "tasks"), []), 1):
                    self.paragraph(item.get("element", "task_item"), task, prefix=fmt.format(n=i))
            elif kind == "sections":
                self.sections(self.spec.get(item.get("key", "sections"), []))
            elif kind == "conclusion":
                concl = self.spec.get(item.get("key", "conclusion"), {})
                if isinstance(concl, str):
                    concl = {"paragraphs": [concl]}
                intro = concl.get("intro") or (self.fmt_text(item["intro"]) if item.get("intro") else None)
                if intro:
                    self.paragraph("conclusion_text", intro)
                for text in concl.get("paragraphs", []):
                    self.paragraph("conclusion_text", text)
                if concl.get("items"):
                    self.list_items(concl["items"], numbered=item.get("numbered_items", False))
            else:
                raise ValueError(f"unknown structure type: {kind}")

    def build(self, out):
        values = {k.upper(): v for k, v in self.spec.items() if isinstance(v, (str, int, float))}
        values.update({k.upper(): v for k, v in self.spec.get("fields", {}).items()})
        fill_placeholders(self.doc, values)
        page = self.rules.get("page", {})
        margins = page.get("margins_cm")
        if margins:
            for s in self.doc.sections:
                s.top_margin, s.bottom_margin = Cm(margins["top"]), Cm(margins["bottom"])
                s.left_margin, s.right_margin = Cm(margins["left"]), Cm(margins["right"])
        marker = None
        for p in self.doc.paragraphs:
            if p.text.strip() == "{{BODY}}":
                marker = p._p
                break
        if marker is None:
            marker = self.doc.add_paragraph()._p
        self.marker = marker
        self.structure()
        parent = marker.getparent()
        if marker.find(qn("w:pPr")) is not None and marker.find(qn("w:pPr")).find(qn("w:sectPr")) is not None:
            for child in list(marker):
                if child.tag != qn("w:pPr"):
                    marker.remove(child)
        else:
            parent.remove(marker)
        os.makedirs(os.path.dirname(os.path.abspath(out)) or ".", exist_ok=True)
        self.doc.save(out)


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("spec")
    ap.add_argument("--rules", default=os.path.join(SKILL_DIR, "rules.json"))
    ap.add_argument("--template", default=os.path.join(SKILL_DIR, "assets", "template.docx"))
    ap.add_argument("--out")
    args = ap.parse_args()
    spec = load_json(args.spec)
    rules = load_json(args.rules)
    out = args.out or spec.get("output")
    if not out:
        pattern = rules.get("file_name", "lab{lab_number}_report.docx")
        out = pattern.format(**{k: v for k, v in spec.items() if isinstance(v, (str, int, float))})
    b = Builder(spec, rules, args.template)
    b.build(out)
    print(f"saved: {out}")
    print(f"figures: {b.counters['figure']}, tables: {b.counters['table']}, sections: {b.counters['section']}")
    if b.placeholders:
        print("screenshot placeholders to fill:")
        for i, what in enumerate(b.placeholders, 1):
            print(f"  - {what}")


if __name__ == "__main__":
    main()
