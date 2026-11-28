"""Turn rules.json into a human-readable rules list (rules.md).

usage: python rules_to_md.py [--rules ../rules.json] [--lang uk|ru|en] [--out ../rules.md]
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL_DIR = os.path.dirname(HERE)

T = {
    "uk": {
        "title": "Правила оформлення звіту",
        "page": "Сторінка", "text": "Основний текст", "structure": "Структура звіту", "elements": "Елементи",
        "paper": "Формат {size}, поля: верхнє {top} см, нижнє {bottom} см, ліве {left} см, праве {right} см.",
        "pagenum_on": "Нумерація сторінок: {pos}{skip}.", "pagenum_off": "Нумерація сторінок відсутня.", "skip_first": ", на титульній сторінці номер не ставиться",
        "font": "Шрифт {name}, розмір {size} пт, міжрядковий інтервал {ls}.",
        "align": {"left": "по лівому краю", "center": "по центру", "right": "по правому краю", "justify": "по ширині"},
        "body": "Звичайний текст вирівнюється {align}, абзацний відступ {indent} см, інтервал після абзацу {after} пт.",
        "page_break": "Новий аркуш", "heading": "Заголовок «{text}»", "text_field": "{label}текст ({key})", "tasks": "Перелік завдань, нумерація «{fmt}»",
        "sections": "Розділи ходу роботи (по одному на завдання), нумерація «{fmt}»", "conclusion": "Висновки",
        "fig": "Рисунки розташовуються {align}, ширина не більше {w} см.",
        "fig_cap": "Підпис рисунка розміщується {pos}, {align}: «{pattern}».",
        "tab_cap": "Назва таблиці розміщується {pos}, {align}{style}: «{pattern}».",
        "table": "Таблиці: шрифт {size} пт, шапка {bold}{fill}.",
        "code": "Код і команди: шрифт {font} {size} пт, {align}.",
        "list": "Маркер списку: «{marker}».",
        "fig_below": "під рисунком", "fig_above": "над рисунком", "tab_below": "під таблицею", "tab_above": "над таблицею", "bold": "жирна", "normal": "звичайна", "italic": ", курсивом", "fill": ", заливка #{fill}",
        "numbering_continuous": "Нумерація рисунків і таблиць наскрізна.", "numbering_section": "Нумерація рисунків і таблиць у межах розділу.",
        "where": "де {n} — номер, {title} — назва",
        "file": "Ім'я файлу: {name}.", "extra": "Додаткові правила",
    },
    "ru": {
        "title": "Правила оформления отчёта",
        "page": "Страница", "text": "Основной текст", "structure": "Структура отчёта", "elements": "Элементы",
        "paper": "Формат {size}, поля: верхнее {top} см, нижнее {bottom} см, левое {left} см, правое {right} см.",
        "pagenum_on": "Нумерация страниц: {pos}{skip}.", "pagenum_off": "Нумерации страниц нет.", "skip_first": ", на титульном листе номер не ставится",
        "font": "Шрифт {name}, размер {size} пт, межстрочный интервал {ls}.",
        "align": {"left": "по левому краю", "center": "по центру", "right": "по правому краю", "justify": "по ширине"},
        "body": "Обычный текст выравнивается {align}, абзацный отступ {indent} см, интервал после абзаца {after} пт.",
        "page_break": "Новый лист", "heading": "Заголовок «{text}»", "text_field": "{label}текст ({key})", "tasks": "Список заданий, нумерация «{fmt}»",
        "sections": "Разделы хода работы (по одному на задание), нумерация «{fmt}»", "conclusion": "Выводы",
        "fig": "Рисунки располагаются {align}, ширина не более {w} см.",
        "fig_cap": "Подпись рисунка располагается {pos}, {align}: «{pattern}».",
        "tab_cap": "Название таблицы располагается {pos}, {align}{style}: «{pattern}».",
        "table": "Таблицы: шрифт {size} пт, шапка {bold}{fill}.",
        "code": "Код и команды: шрифт {font} {size} пт, {align}.",
        "list": "Маркер списка: «{marker}».",
        "fig_below": "под рисунком", "fig_above": "над рисунком", "tab_below": "под таблицей", "tab_above": "над таблицей", "bold": "жирная", "normal": "обычная", "italic": ", курсивом", "fill": ", заливка #{fill}",
        "numbering_continuous": "Нумерация рисунков и таблиц сквозная.", "numbering_section": "Нумерация рисунков и таблиц в пределах раздела.",
        "where": "где {n} — номер, {title} — название",
        "file": "Имя файла: {name}.", "extra": "Дополнительные правила",
    },
    "en": {
        "title": "Report formatting rules",
        "page": "Page", "text": "Body text", "structure": "Report structure", "elements": "Elements",
        "paper": "{size} paper, margins: top {top} cm, bottom {bottom} cm, left {left} cm, right {right} cm.",
        "pagenum_on": "Page numbers: {pos}{skip}.", "pagenum_off": "No page numbers.", "skip_first": ", none on the title page",
        "font": "Font {name}, {size} pt, line spacing {ls}.",
        "align": {"left": "left-aligned", "center": "centered", "right": "right-aligned", "justify": "justified"},
        "body": "Body text is {align}, first-line indent {indent} cm, {after} pt after each paragraph.",
        "page_break": "New page", "heading": "Heading \"{text}\"", "text_field": "{label}text ({key})", "tasks": "Task list, numbered \"{fmt}\"",
        "sections": "Work sections (one per task), numbered \"{fmt}\"", "conclusion": "Conclusions",
        "fig": "Figures are {align}, at most {w} cm wide.",
        "fig_cap": "Figure caption goes {pos}, {align}: \"{pattern}\".",
        "tab_cap": "Table title goes {pos}, {align}{style}: \"{pattern}\".",
        "table": "Tables: {size} pt text, header row {bold}{fill}.",
        "code": "Code and commands: {font} {size} pt, {align}.",
        "list": "List marker: \"{marker}\".",
        "fig_below": "below the figure", "fig_above": "above the figure", "tab_below": "below the table", "tab_above": "above the table", "bold": "bold", "normal": "regular", "italic": ", italic", "fill": ", fill #{fill}",
        "numbering_continuous": "Figures and tables are numbered through the whole report.", "numbering_section": "Figures and tables are numbered within each section.",
        "where": "where {n} is the number and {title} the title",
        "file": "File name: {name}.", "extra": "Extra rules",
    },
}


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--rules", default=os.path.join(SKILL_DIR, "rules.json"))
    ap.add_argument("--lang", default=None, help="language code; default: rules.json 'language'")
    ap.add_argument("--phrases", default=os.path.join(SKILL_DIR, "rules_phrases.json"),
                    help="phrase file for languages without built-in phrases (any language)")
    ap.add_argument("--dump-phrases", metavar="LANG", help="print the built-in phrases of LANG as JSON (a starting point to translate) and exit")
    ap.add_argument("--out", default=os.path.join(SKILL_DIR, "rules.md"))
    args = ap.parse_args()
    if args.dump_phrases:
        print(json.dumps(T.get(args.dump_phrases, T["en"]), ensure_ascii=False, indent=1))
        return
    with open(args.rules, encoding="utf-8") as f:
        r = json.load(f)
    lang = args.lang or r.get("language", "en")
    if os.path.exists(args.phrases):
        with open(args.phrases, encoding="utf-8") as f:
            custom = json.load(f)
        t = {**T["en"], **custom, "align": {**T["en"]["align"], **custom.get("align", {})}}
    elif lang in T:
        t = T[lang]
    else:
        print(f"no phrases for language '{lang}': writing English. To get rules.md in '{lang}', translate "
              f"`rules_to_md.py --dump-phrases en` into {os.path.basename(args.phrases)} (keep the keys and {{placeholders}}) and run again.")
        t = T["en"]
    al = t["align"]
    el = r.get("elements", {})
    font = r.get("font", {})
    out = [f"# {t['title']}", ""]

    page = r.get("page", {})
    m = page.get("margins_cm", {})
    out += [f"## {t['page']}", ""]
    if m:
        out.append("- " + t["paper"].format(size=page.get("size", "A4"), **m))
    pn = page.get("page_numbers", {})
    if pn.get("enabled"):
        out.append("- " + t["pagenum_on"].format(pos=pn.get("position", ""), skip=t["skip_first"] if pn.get("skip_title_page") else ""))
    else:
        out.append("- " + t["pagenum_off"])
    out.append("")

    body = el.get("body", {})
    out += [f"## {t['text']}", ""]
    out.append("- " + t["font"].format(name=font.get("name"), size=font.get("size"), ls=r.get("line_spacing", 1.0)))
    out.append("- " + t["body"].format(align=al.get(body.get("align", "justify")), indent=body.get("first_line_indent_cm", 0), after=body.get("space_after_pt", 0)))
    if el.get("list_item", {}).get("marker"):
        out.append("- " + t["list"].format(marker=el["list_item"]["marker"]))
    out.append("")

    out += [f"## {t['structure']}", ""]
    n = 0
    for item in r.get("structure", []):
        kind = item["type"]
        if kind == "page_break":
            line = t["page_break"]
        elif kind == "heading":
            line = t["heading"].format(text=item["text"])
        elif kind == "text":
            line = t["text_field"].format(label=(item.get("label") + " ") if item.get("label") else "", key=item["key"])
        elif kind == "tasks":
            line = t["tasks"].format(fmt=item.get("number_format", "{n}. ").strip())
        elif kind == "sections":
            line = t["sections"].format(fmt=el.get("section_heading", {}).get("number_format", "{n}. ").strip())
        elif kind == "conclusion":
            line = t["conclusion"] + (f": «{item['intro']}»" if item.get("intro") else "")
        else:
            line = kind
        n += 1
        out.append(f"{n}. {line}")
    out.append("")

    out += [f"## {t['elements']}", ""]
    fig = el.get("figure", {})
    out.append("- " + t["fig"].format(align=al.get(fig.get("align", "center")), w=fig.get("max_width_cm", 16)))
    fc = el.get("figure_caption", {})
    if fc.get("pattern"):
        out.append("- " + t["fig_cap"].format(pos=t["fig_" + fc.get("position", "below")], align=al.get(fc.get("align", "center")), pattern=fc["pattern"]))
    tc = el.get("table_caption", {})
    if tc.get("pattern"):
        style = (", " + t["bold"] if tc.get("bold") else "") + (t["italic"] if tc.get("italic") else "")
        out.append("- " + t["tab_cap"].format(pos=t["tab_" + tc.get("position", "above")], align=al.get(tc.get("align", "left")), style=style, pattern=tc["pattern"]))
    tb = el.get("table", {})
    if tb:
        out.append("- " + t["table"].format(size=tb.get("font_size", font.get("size")), bold=t["bold"] if tb.get("header_bold", True) else t["normal"], fill=t["fill"].format(fill=tb["header_fill"]) if tb.get("header_fill") else ""))
    code = el.get("code", {})
    if code:
        out.append("- " + t["code"].format(font=code.get("font", font.get("name")), size=code.get("size", font.get("size")), align=al.get(code.get("align", "left"))))
    numbering = r.get("numbering", {})
    out.append("- " + (t["numbering_section"] if "per_section" in numbering.values() else t["numbering_continuous"]))
    out.append("  (" + t["where"] + ")")
    if r.get("file_name"):
        out.append("- " + t["file"].format(name=r["file_name"]))
    if r.get("extra_rules"):
        out += ["", f"## {t['extra']}", ""]
        out += [f"- {x}" for x in r["extra_rules"]]
    out.append("")
    with open(args.out, "w", encoding="utf-8") as f:
        f.write("\n".join(out))
    print(f"saved: {args.out}")


if __name__ == "__main__":
    main()
