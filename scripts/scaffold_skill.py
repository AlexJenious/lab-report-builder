"""Create a new report skill folder from the kit.

usage: python scaffold_skill.py --name lab-report-kpi-oop --dir <skills dir> --title "KPI, OOP course" [--force]

Creates <dir>/<name>/ with SKILL.md (from kit/SKILL.md.tmpl), scripts/, assets/, and stubs for
rules.json, style.md, profile.md that you then fill from the analysis.
"""
import argparse
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.join(os.path.dirname(HERE), "kit")


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", required=True, help="skill name, lowercase-with-dashes, e.g. lab-report-kpi-oop")
    ap.add_argument("--dir", required=True, help="skills directory to create the skill in")
    ap.add_argument("--title", required=True, help="who/what the format is for, e.g. 'KPI, OOP course, group IP-21'")
    ap.add_argument("--triggers", default="", help="extra trigger phrases for the description")
    ap.add_argument("--force", action="store_true", help="overwrite scripts and SKILL.md in an existing skill (keeps rules/style/profile/assets)")
    args = ap.parse_args()

    dest = os.path.join(os.path.abspath(args.dir), args.name)
    exists = os.path.exists(dest)
    if exists and not args.force:
        sys.exit(f"{dest} exists; use --force to refresh its scripts and SKILL.md")
    os.makedirs(os.path.join(dest, "assets"), exist_ok=True)
    shutil.copytree(os.path.join(KIT, "scripts"), os.path.join(dest, "scripts"), dirs_exist_ok=True)
    for cache in ("__pycache__",):
        shutil.rmtree(os.path.join(dest, "scripts", cache), ignore_errors=True)

    with open(os.path.join(KIT, "SKILL.md.tmpl"), encoding="utf-8") as f:
        skill = f.read()
    skill = skill.replace("{{SKILL_DIR}}", dest.replace("\\", "/")).replace("{{SKILL_NAME}}", args.name).replace("{{TITLE}}", args.title).replace("{{TRIGGERS}}", args.triggers)
    with open(os.path.join(dest, "SKILL.md"), "w", encoding="utf-8") as f:
        f.write(skill)

    for stub in ("rules.json", "style.md", "profile.md", "spec.example.json"):
        target = os.path.join(dest, stub)
        if not os.path.exists(target):
            shutil.copy(os.path.join(KIT, "stubs", stub), target)
    print(f"{'refreshed' if exists else 'created'} {dest}")
    print("next: fill rules.json, style.md, profile.md, put assets/template.docx, run scripts/rules_to_md.py")


if __name__ == "__main__":
    main()
