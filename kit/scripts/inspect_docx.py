import sys
import json
from collections import Counter

from docx import Document
from docx.shared import Length

ALIGN = {0: "left", 1: "center", 2: "right", 3: "justify", None: None}


def pt(value):
    if value is None:
        return None
    if isinstance(value, Length):
        return round(value.pt, 1)
    return value


def cm(value):
    return None if value is None else round(Length(value).cm, 2)


def run_font(run, para_style):
    font = run.font
    style_font = para_style.font if para_style is not None else None
    return {
        "name": font.name or (style_font.name if style_font else None),
        "size": pt(font.size) or (pt(style_font.size) if style_font else None),
        "bold": font.bold if font.bold is not None else (style_font.bold if style_font else None),
        "italic": font.italic if font.italic is not None else (style_font.italic if style_font else None),
    }


def para_info(p):
    fmt = p.paragraph_format
    style_fmt = p.style.paragraph_format if p.style is not None else None
    runs = [r for r in p.runs if r.text.strip()]
    fonts = Counter(json.dumps(run_font(r, p.style), ensure_ascii=False) for r in runs)
    has_image = bool(p._p.xpath(".//*[local-name()='drawing' or local-name()='pict']"))
    return {
        "style": p.style.name if p.style is not None else None,
        "align": ALIGN.get(fmt.alignment if fmt.alignment is not None else (style_fmt.alignment if style_fmt else None)),
        "first_line_indent_cm": cm(fmt.first_line_indent) if fmt.first_line_indent is not None else (cm(style_fmt.first_line_indent) if style_fmt and style_fmt.first_line_indent is not None else None),
        "left_indent_cm": cm(fmt.left_indent),
        "line_spacing": pt(fmt.line_spacing) if fmt.line_spacing is not None else (pt(style_fmt.line_spacing) if style_fmt else None),
        "space_before_pt": pt(fmt.space_before),
        "space_after_pt": pt(fmt.space_after),
        "page_break_before": fmt.page_break_before,
        "fonts": [json.loads(k) for k, _ in fonts.most_common(2)],
        "image": has_image,
        "text": p.text.strip(),
    }


def main(path, max_text=160):
    doc = Document(path)
    out = []
    for i, s in enumerate(doc.sections):
        out.append(
            f"SECTION {i}: page {cm(s.page_width)}x{cm(s.page_height)} cm, margins "
            f"top {cm(s.top_margin)} bottom {cm(s.bottom_margin)} left {cm(s.left_margin)} right {cm(s.right_margin)}, "
            f"orientation {s.orientation}"
        )
        header = " | ".join(p.text.strip() for p in s.header.paragraphs if p.text.strip())
        footer = " | ".join(p.text.strip() for p in s.footer.paragraphs if p.text.strip())
        has_page_field = bool(s.footer._element.xpath(".//*[local-name()='instrText' or local-name()='fldSimple']")) or bool(
            s.header._element.xpath(".//*[local-name()='instrText' or local-name()='fldSimple']")
        )
        out.append(f"  header: {header or '-'} | footer: {footer or '-'} | page-number field: {has_page_field}")

    normal = doc.styles["Normal"]
    out.append(f"NORMAL STYLE: font {normal.font.name} {pt(normal.font.size)}pt, line spacing {pt(normal.paragraph_format.line_spacing)}")

    out.append("PARAGRAPHS:")
    for idx, p in enumerate(doc.paragraphs):
        info = para_info(p)
        if not info["text"] and not info["image"]:
            continue
        text = info["text"]
        if len(text) > max_text:
            text = text[:max_text] + "..."
        font = info["fonts"][0] if info["fonts"] else {}
        flags = []
        if info["image"]:
            flags.append("IMAGE")
        if info["page_break_before"] or p._p.xpath(".//*[local-name()='br'][@*[local-name()='type']='page']"):
            flags.append("PAGE-BREAK")
        out.append(
            f"[{idx}] style={info['style']} align={info['align']} indent1={info['first_line_indent_cm']} "
            f"left={info['left_indent_cm']} ls={info['line_spacing']} before={info['space_before_pt']} after={info['space_after_pt']} "
            f"font={font.get('name')} {font.get('size')} b={font.get('bold')} i={font.get('italic')} {' '.join(flags)}\n      {text}"
        )

    out.append(f"TABLES: {len(doc.tables)}")
    for t_idx, t in enumerate(doc.tables):
        rows = len(t.rows)
        cols = len(t.columns)
        first = " | ".join(c.text.strip()[:30] for c in t.rows[0].cells) if rows else ""
        out.append(f"  table {t_idx}: {rows}x{cols}, style={t.style.name if t.style else None}, first row: {first}")

    images = len(doc.inline_shapes)
    out.append(f"INLINE IMAGES: {images}")
    print("\n".join(out))


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) < 2:
        print("usage: python inspect_docx.py <file.docx> [max_text_chars]")
        sys.exit(1)
    main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 160)
