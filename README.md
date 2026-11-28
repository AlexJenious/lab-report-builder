# Lab Report Builder

**Teach an AI agent how *your* lab reports look, once, and let it write every next report in exactly that format.**

Lab Report Builder is a skill for AI coding agents: Claude Code and any other agent that supports `SKILL.md` skills. You give it a few of your finished lab reports. It studies them and creates a **personal skill** just for you, your course or your university. From then on you give that skill a new lab assignment: it does the work, takes the screenshots, and writes the report as a `.docx` that follows your formatting rules. That covers the title page, fonts, margins, structure, figure and table captions, and the writing style.

It works with reports in **any language**.

---

## Contents

- [How it works](#how-it-works)
- [Requirements](#requirements)
- [Installation](#installation)
- [Step 1: create your personal report skill](#step-1-create-your-personal-report-skill)
- [Step 2: write a report for a new lab](#step-2-write-a-report-for-a-new-lab)
- [Changing the rules later](#changing-the-rules-later)
- [Languages](#languages)
- [What a generated skill contains](#what-a-generated-skill-contains)
- [Scripts reference](#scripts-reference)
- [Troubleshooting](#troubleshooting)
- [Updating and uninstalling](#updating-and-uninstalling)
- [Honesty and privacy](#honesty-and-privacy)
- [Repository layout](#repository-layout)

---

## How it works

```
your example reports ──► lab-report-builder ──► your personal skill (lab-report-<name>)
   (.docx / .pdf)          analyzes them           rules.md / rules.json / style.md /
                                                   profile.md / title-page template
                                                              │
new lab assignment ───────────────────────────────────────────┘
                                                              ▼
                                   the agent does the lab, takes screenshots,
                                   builds the .docx by your rules and checks it
```

1. **You provide examples.** 2–5 finished reports from the same course. `.docx` is best; `.pdf` or photos also work, but values are less exact. If you have the official guidelines or the teacher's template, add them too.
2. **The builder studies them.** It measures:
   - page size, margins, fonts, sizes, line spacing, alignment and indents;
   - the title page: which lines are fixed and which change per lab;
   - the report structure (e.g. *Goal → Tasks → Procedure → Conclusions*);
   - the exact caption format of figures and tables, and where captions sit;
   - table styling;
   - the writing style: language, voice, section length, typical phrases.

   Where your examples disagree with each other (e.g. "Fig. 1." in one report, "Figure 1 –" in another), it asks you which one is right.
3. **Your personal skill is created**, e.g. `lab-report-kpi-oop`. It contains the rules in plain words (`rules.md`), the same rules in machine form (`rules.json`), a writing-style guide, your personal data, and your real title page as a template.
4. **For every new lab** you give the assignment to the agent. Your skill asks whether it should take screenshots itself or leave spots for you to paste them. Then it:
   - does the work;
   - captures screenshots;
   - writes the report and builds the `.docx`, where figures and tables are numbered and captioned automatically;
   - runs an automatic check against your rules.

   You get the finished file plus a list of any screenshots you still need to add.

---

## Requirements

- **An AI agent that supports skills**: Claude Code (terminal, desktop app or IDE extension), or another agent that loads `SKILL.md` skills.
- **Python 3.9+** available as `python` in the terminal.
- **Two Python libraries:**

  ```bash
  pip install python-docx pillow
  ```

- **Optional, for page previews:** [LibreOffice](https://www.libreoffice.org/) and `pip install pymupdf`. Without them everything still works; only the visual page preview is skipped.

---

## Installation

Install with **one** of the options below, not both, or the skill will show up twice.

### Option A: Claude plugin marketplace (recommended for Claude Code)

This repository is a plugin marketplace. You add it once, and updates arrive automatically whenever the repository changes.

**In the Claude desktop app** (labels can differ slightly between versions):

1. Click your **avatar** (bottom left) → **Settings**.
2. Open **Plugins**.
3. Click **Add marketplace** → **Add from repository**.
4. Paste:

   ```
   https://github.com/AlexJenious/lab-report-builder
   ```

5. In the list of plugins from this marketplace, install/enable **lab-report-builder**.

**In a Claude Code terminal session:**

```
/plugin marketplace add AlexJenious/lab-report-builder
/plugin install lab-report-builder@lab-report-builder
```

or from your shell:

```bash
claude plugin marketplace add AlexJenious/lab-report-builder
claude plugin install lab-report-builder@lab-report-builder
```

After installing, start a new session (or restart the app) so the skill is loaded. In Claude Code the skill is named `lab-report-builder:lab-report-builder`. You don't need to type that name: just describe what you want (see Step 1).

> **While the repository is private:** only GitHub accounts the owner added as *collaborators* can install it. Your computer must also be signed in to GitHub for `git`, because Claude Code uses your existing git credentials. The easiest way:
>
> ```bash
> gh auth login
> gh auth setup-git
> ```

### Option B: plain skill folder (any agent)

The repository root is also a ready-to-use skill folder (`SKILL.md` is at the root). Clone it into your agent's skills directory:

```bash
# Claude Code, available in all projects:
git clone https://github.com/AlexJenious/lab-report-builder.git ~/.claude/skills/lab-report-builder

# Claude Code, one project only:
git clone https://github.com/AlexJenious/lab-report-builder.git <your-project>/.claude/skills/lab-report-builder
```

For other agents, clone it into whatever folder that agent loads skills from (see its documentation). To update later: `git pull` inside that folder.

---

## Step 1: create your personal report skill

You do this once per course (or once per university, if all your courses use the same format).

### 1. Collect your examples

- 2–5 **finished, ideally graded** reports from the same course. More examples mean fewer guesses.
- **`.docx` files work best.** Exact values (margins, font sizes, spacing) can only be measured from Word files. With `.pdf` or photos, the builder estimates and asks you to confirm.
- Optional: the official guidelines, the teacher's template, a grading rubric.

### 2. Ask the agent

Open your agent (any project or folder is fine), attach the files or give their paths, and write something like:

> Here are my lab reports for the Databases course: `C:\Uni\DB\lab1.docx`, `lab2.docx`, `lab3.docx`. Create a skill that writes my reports in exactly this format.

You can write in your own language, for example:

> Ось мої звіти до лаб 1–4. Зроби скіл для оформлення моїх звітів з веб-програмування.

### 3. Answer a few questions

The agent may ask:
- **What to call the skill.** For example `lab-report-<university>-<course>`.
- **Where to install it.** Default for Claude Code: `~/.claude/skills/`, which makes it available in all your projects.
- **Conflicts it found.** For example: "Lab 1 has 2.5 cm left margins, labs 2–4 have 3 cm. Which is correct?" or "Your figure captions are written 3 different ways. Use the newest one?"
- **Anything it couldn't measure**, if you gave PDFs or photos.

### 4. Review the result

The agent shows you the rules in plain words (`rules.md`). For example:

```
- Font Times New Roman, 14 pt, line spacing 1.5.
- Body text is justified, first-line indent 1.25 cm.
- Figures are centered, at most 16 cm wide.
- Figure caption goes below the figure, centered: "Figure {n} – {title}".
- Table title goes above the table, right-aligned, italic: "Table {n}. {title}".
```

It also **tests the new skill** by rebuilding one of your existing reports and comparing it with the original. Read the rules. If something is wrong, just say so ("the caption should be in italics") and it fixes the rules.

That's it. Your skill is ready to use.

---

## Step 2: write a report for a new lab

### 1. Give the assignment

Open your agent **in the project folder where the lab should be done** (for programming labs) or anywhere (for written labs), and give it the assignment:

> Here is lab 5 for Databases (attached `lab5_assignment.pdf`). Do it and write the report.

or

> Зроби звіт до лабораторної №5. Завдання: …

### 2. Answer the start questions

Your skill asks, in one message, only what it doesn't know yet:
1. **The assignment**, if you didn't give it: lab number, topic, goal, task list.
2. **Do the lab, or only write the report?** If you already did the work, it reads what you did (your code changes, files, outputs) instead of redoing it.
3. **Screenshots: automatic or manual?**
   - **Automatic:** the agent captures screenshots itself:
     - terminal output: it runs the real command and renders the real output as a terminal-style image;
     - web pages: with its browser tool, if it has one.

     Anything it can't capture (a phone screen, a desktop app it can't see) becomes a highlighted placeholder.
   - **Manual:** every screenshot becomes a highlighted placeholder like `[Insert screenshot: the /login page after starting the app]` with its correct caption underneath. You paste the images yourself.

### 3. Let it work

The agent:
1. **Does every task** of the assignment in your project. It follows the project's conventions and doesn't commit or push unless your profile says so or you ask.
2. **Collects evidence:** screenshots, command outputs, test results.
3. **Writes the content** in your report's language and style:
   - tasks copied verbatim from the assignment;
   - one section per task;
   - real numbers only.
4. **Builds the `.docx`** from your title-page template and rules. Figures and tables are numbered automatically, and captions follow your exact format.
5. **Checks it automatically** against your rules (margins, fonts, alignment, caption format, numbering, leftover placeholders) and fixes any errors.

### 4. Finish it

You get:
- the path to the finished report (by default named and saved the way your profile says, e.g. `reports/lab5_Surname.docx`);
- the page count;
- a list of **screenshot placeholders still to fill**, with figure numbers and what exactly to capture;
- anything from the assignment it couldn't do.

To finish a report with placeholders:
1. Open the `.docx` in Word or LibreOffice.
2. Replace each yellow `[Insert screenshot: …]` line with the image. Keep the caption below it.
3. Optionally ask the agent to check it again: "check my lab 5 report". It runs the checker on your edited file.

---

## Changing the rules later

Just tell the agent in plain words:

> Captions in my reports must be italic.

> The conclusion should be longer, at least 5 points.

> Use 2 cm margins from now on.

> Add a "Control questions" section before the conclusions.

Formatting changes go into your skill's `rules.json`, and `rules.md` is regenerated. Writing-style changes go into `style.md`. Your word always beats the examples.

To teach it from **new examples** (e.g. a new semester with a different teacher):

> Here are two reports in the new format. Update my lab report skill.

Or create a second skill for the other course.

---

## Languages

- Reports can be in **any language**: Ukrainian, English, Polish, German, Spanish, Chinese, Turkish, Hungarian and so on.
- The builder takes headings, labels and caption words **directly from your examples**, without translating them: «Рисунок 1 –», "Figure 1.", "Abbildung 1:", "Rys. 1.", "图1", "1. ábra –" (number-first captions work too).
- Captions are recognized by **where they sit**, right above or below an image or a table, not by a fixed list of words. That's why unknown languages work.
- The readable rules list (`rules.md`) has built-in wording for Ukrainian, Russian and English. For any other language, the agent translates the wording once into `rules_phrases.json` in your skill.
- The agent talks to you in the language you write in.

---

## What a generated skill contains

```
~/.claude/skills/lab-report-<name>/
  SKILL.md             instructions for the agent: ask → do the lab → screenshots → build → check → hand over
  rules.md             your formatting rules in plain words
  rules.json           the same rules, applied by the scripts (format: references/rules-schema.md)
  rules_phrases.json   only for languages other than uk/ru/en: wording for rules.md
  style.md             how your reports are written (voice, section contents, length, phrases)
  profile.md           your data: name, group, university, file naming, where to save, default screenshot mode
  spec.example.json    example of the report content format the agent fills in
  assets/template.docx your real title page with {{LAB_NUMBER}}, {{TOPIC}}, {{YEAR}}, … placeholders
  scripts/             builder, checker, screenshot renderer, rules list generator, preview
```

You can open and edit `rules.md`, `style.md` and `profile.md` yourself. After editing `rules.json` by hand, ask the agent to regenerate `rules.md`, or run `python <skill>/scripts/rules_to_md.py`.

Generated skills live **outside** this plugin, so updating or removing the plugin never touches them.

---

## Scripts reference

You normally don't run these yourself: the agent does. They are plain Python, so you can.

**In this repository** (used to create skills):

| Script | What it does | Example |
|---|---|---|
| `scripts/analyze_examples.py` | Compares example reports: what is the same in all (a rule) and what differs (a question) | `python scripts/analyze_examples.py lab1.docx lab2.docx lab3.docx` |
| `scripts/inspect_docx.py` | Detailed dump of one `.docx`: page setup, every paragraph's format, tables, images | `python scripts/inspect_docx.py lab1.docx 200` |
| `scripts/make_template.py` | Turns an example's title page into a template with `{{PLACEHOLDERS}}` | `python scripts/make_template.py lab1.docx --list 40` |
| `scripts/scaffold_skill.py` | Creates a new skill folder from `kit/` (or refreshes its scripts with `--force`) | `python scripts/scaffold_skill.py --name lab-report-x --dir ~/.claude/skills --title "Uni, course"` |

**In every generated skill:**

| Script | What it does | Example |
|---|---|---|
| `build_report.py` | Builds the `.docx` from content (`spec.json`) + rules + template | `python <skill>/scripts/build_report.py spec.json` |
| `check_report.py` | Checks any report (generated or hand-edited) against the rules | `python <skill>/scripts/check_report.py lab5.docx` |
| `terminal_screenshot.py` | Runs a real command and renders its output as a terminal image | `python <skill>/scripts/terminal_screenshot.py --cmd "npm test" --cwd . --out shots/01.png` |
| `rules_to_md.py` | Regenerates `rules.md` from `rules.json` | `python <skill>/scripts/rules_to_md.py` |
| `preview.py` | Renders pages to images via LibreOffice for a visual check | `python <skill>/scripts/preview.py lab5.docx` |
| `inspect_docx.py` | Same as above, for debugging | |

---

## Troubleshooting

**The agent doesn't use the skill.**
Start a new session after installing. Mention it explicitly: "use the lab-report-builder skill" (or your `lab-report-<name>` skill). In Claude Code, check that the plugin is enabled under `/plugin`.

**"Add from repository" fails or asks for access.**
While the repository is private, your GitHub account must be added as a collaborator, and git on your computer must be signed in: run `gh auth login` and then `gh auth setup-git`. Then try again.

**`ModuleNotFoundError: No module named 'docx'`.**
Run `pip install python-docx pillow`. Note that the package is `python-docx`, not `docx`. If you have several Pythons, use the same one the agent calls (`python -m pip install python-docx pillow`).

**The skill appears twice.**
You installed it both as a plugin and as a folder. Remove one: delete `~/.claude/skills/lab-report-builder`, or uninstall the plugin.

**`preview unavailable: LibreOffice not found`.**
That's fine. The visual preview is optional, and the rules are still checked by `check_report.py`. Install LibreOffice if you want page previews.

**Non-Latin characters in terminal screenshots show as boxes.**
The default monospace font lacks those characters. The agent can pass a font that has them: `--font <path to a .ttf/.ttc>`, e.g. a Noto Sans Mono CJK font.

**The report's title page has the wrong name/group/year.**
Ask the agent to update your skill's `profile.md` and template ("my group changed to IP-32"). Per-lab values like number, topic and year are filled automatically.

**A rule is wrong in every report.**
Tell the agent what the correct rule is. It edits `rules.json`, and the fix applies to all future reports.

---

## Updating and uninstalling

- **Plugin (Option A):** since `plugin.json` has no fixed version, every new commit counts as a new version and is picked up when the marketplace refreshes. To update right away:

  ```bash
  claude plugin marketplace update lab-report-builder
  claude plugin update lab-report-builder@lab-report-builder
  ```

  Uninstall: `claude plugin uninstall lab-report-builder@lab-report-builder` (and `claude plugin marketplace remove lab-report-builder` to drop the marketplace), or use the app's Plugins settings.
- **Folder (Option B):** `git pull` inside `~/.claude/skills/lab-report-builder` to update; delete the folder to uninstall.
- **Your generated skills** are separate folders in `~/.claude/skills/`. They stay when you update or remove the builder. To give an existing generated skill the newest scripts after an update, ask the agent: "refresh the scripts of my lab report skill". It runs `scaffold_skill.py --force`, which keeps your rules, style, profile and template.

---

## Honesty and privacy

- **No invented results.** Reports contain only work that was really done:
  - real command output (screenshots are rendered from actual runs, never typed);
  - real screenshots;
  - real numbers.

  Whatever the agent can't capture stays a visible placeholder for you to fill.
- **Your data stays yours.** Example reports and generated skills contain personal data (name, group, university). Generated skills are created on your computer and are not uploaded anywhere. Don't publish your generated skill unless you mean to. This repository contains only the builder, with no one's reports.

---

## Repository layout

```
lab-report-builder/              repository root = marketplace + plugin + skill
  .claude-plugin/
    marketplace.json             makes the repo installable via "Add marketplace"
    plugin.json                  plugin manifest
  SKILL.md                       agent instructions: how to build a skill from examples
  references/rules-schema.md     full format of rules.json
  scripts/                       analyze_examples, inspect_docx, make_template, scaffold_skill
  kit/                           copied into every generated skill
    SKILL.md.tmpl                agent instructions of a generated skill
    scripts/                     build_report, check_report, terminal_screenshot, rules_to_md, preview, inspect_docx
    stubs/                       starting rules.json, style.md, profile.md, spec.example.json
```
