# rules.json reference

All lengths in cm, spacing in pt. Unknown keys are ignored. `kit/stubs/rules.json` is a complete working example.

| key | meaning |
|---|---|
| `language` | ISO code of the report language, any language (`uk`, `pl`, `de`, `tr`, `zh`, …). `rules.md` phrases are built in for `uk`/`ru`/`en`; for others, put translated phrases in `rules_phrases.json` (`rules_to_md.py --dump-phrases en` gives the keys) |
| `page.size` | label only (`A4`); the real size comes from the template |
| `page.margins_cm` | `{top, bottom, left, right}`; applied to every section and checked |
| `page.page_numbers` | `{enabled, position, skip_title_page}`: documented in rules.md; the numbers themselves come from the template's footer |
| `font` | `{name, size}` for all text unless an element overrides it |
| `line_spacing` | multiple: 1.0, 1.15, 1.5 |
| `file_name` | default output name, `{lab_number}` and other spec fields allowed |
| `placeholder_text` | text for a missing screenshot, must contain `{what}` |
| `numbering.figure` / `numbering.table` | `continuous` (1, 2, 3) or `per_section` (1.1, 1.2, 2.1) |
| `extra_rules` | list of plain-language rules that scripts can't apply (e.g. "no more than 2 screenshots per page"); shown in rules.md |

## elements

Each element: `align` (`left|center|right|justify`), `first_line_indent_cm`, `left_indent_cm`, `hanging_indent_cm`, `space_before_pt`, `space_after_pt`, `line_spacing`, `bold`, `italic`, `font`, `size`, `keep_with_next`. Every element takes font, size and line spacing from `body`/`font` when not set; layout (align, indents, spacing) is NOT inherited, so set it per element.

| element | used for | extra keys |
|---|---|---|
| `body` | normal paragraphs | |
| `label` | bold label before text (e.g. "Мета:", "Goal:", "Cel:") | |
| `heading` | fixed headings from `structure` (e.g. "Хід роботи", "Procedure", "Przebieg ćwiczenia") | |
| `label_heading` | heading styled like a label ("Завдання:") | |
| `task_item` | tasks list | |
| `section_heading` | one heading per work section | `number_format`: `"{n}. "`, `""` for none |
| `subsection_heading` | `subheading` blocks | `number_format`: `"{s}.{n}. "` |
| `list_item` | `bullets` / `numbered` blocks, conclusion items | `marker`: `–`, `•`, `-` |
| `code` | `code` blocks (one paragraph per line) | |
| `figure` | the image paragraph | `max_width_cm` |
| `figure_caption` | | `pattern` with `{n}` and `{title}` (and `{s}` section no.), `position`: `below`/`above` |
| `table_caption` | | same as figure_caption |
| `table` | | `font_size`, `header_bold`, `header_fill` (hex, no #), `header_align`, `cell_align`, `border_color`, `border_size` (eighths of a pt), `repeat_header` |
| `link` | `link` blocks | `url_on_new_line`, `link_color` |
| `conclusion_text` | conclusion intro and paragraphs | |

Caption patterns are matched exactly by `check_report.py`; any language and word order works, e.g. `Рисунок {n} – {title}`, `Figure {n}. {title}`, `Abbildung {n}: {title}`, `图{n} {title}`, `{n}. ábra – {title}`.

## structure

Ordered list; each item is one of:

| type | effect |
|---|---|
| `page_break` | next paragraph starts a new page (use first: ends the title page) |
| `heading` | `text` (may use `{lab_number}` etc.), `element` (default `heading`) |
| `text` | spec field `key`: a string becomes one paragraph (with optional bold `label`), a list becomes blocks. `required: true` fails the build if missing |
| `tasks` | spec `tasks` as numbered paragraphs, `number_format` |
| `sections` | spec `sections`: numbered section headings + their blocks |
| `conclusion` | spec `conclusion` (`intro`, `paragraphs`, `items`); `intro` here is a default intro text, `numbered_items` |

Add any custom part the examples have (theory, variant data, control questions, references) as `heading` + `text` with a new key, then put that key in the spec.

## template.docx

Made by `scripts/make_template.py` from the best example: the title page with `{{PLACEHOLDERS}}` + a `{{BODY}}` paragraph. Placeholders are filled from the spec: `{{LAB_NUMBER}}` ← `lab_number`, `{{TOPIC}}` ← `topic`, `{{YEAR}}` ← `year`, and anything else from `spec.fields` (`{"GROUP": "ІП-21"}` → `{{GROUP}}`). Styles, page size, margins, headers, footers and page-number fields stay as in the example.
