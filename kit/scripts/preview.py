"""Optional visual check: convert the report to PDF and page PNGs so the agent can look at them.

usage: python preview.py <report.docx> [--out-dir DIR]
Needs LibreOffice (soffice) for docx->pdf, and PyMuPDF (pip install pymupdf) or pdftoppm for pdf->png.
If they are missing, it says so and exits 2; check_report.py still covers the rules.
"""
import argparse
import glob
import os
import shutil
import subprocess
import sys

SOFFICE_CANDIDATES = [
    "soffice",
    "libreoffice",
    "C:/Program Files/LibreOffice/program/soffice.exe",
    "C:/Program Files (x86)/LibreOffice/program/soffice.exe",
    "/Applications/LibreOffice.app/Contents/MacOS/soffice",
]


def find_soffice():
    for c in SOFFICE_CANDIDATES:
        path = shutil.which(c) or (c if os.path.exists(c) else None)
        if path:
            return path
    return None


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("report")
    ap.add_argument("--out-dir")
    ap.add_argument("--dpi", type=int, default=80)
    args = ap.parse_args()
    report = os.path.abspath(args.report)
    out_dir = os.path.abspath(args.out_dir or os.path.join(os.path.dirname(report), "preview"))
    os.makedirs(out_dir, exist_ok=True)
    base = os.path.splitext(os.path.basename(report))[0]
    pdf = os.path.join(out_dir, base + ".pdf")

    soffice = find_soffice()
    if not soffice:
        print("preview unavailable: LibreOffice not found (install it, or rely on check_report.py)")
        sys.exit(2)
    subprocess.run([soffice, "--headless", "--convert-to", "pdf", "--outdir", out_dir, report], check=True, timeout=180, capture_output=True)
    print(f"pdf: {pdf}")

    for old in glob.glob(os.path.join(out_dir, f"{base}-p*.png")):
        os.remove(old)
    try:
        import fitz

        with fitz.open(pdf) as d:
            for i, page in enumerate(d, 1):
                path = os.path.join(out_dir, f"{base}-p{i}.png")
                page.get_pixmap(dpi=args.dpi).save(path)
                print(path)
        return
    except ImportError:
        pass
    if shutil.which("pdftoppm"):
        subprocess.run(["pdftoppm", "-png", "-r", str(args.dpi), pdf, os.path.join(out_dir, f"{base}-p")], check=True)
        for path in sorted(glob.glob(os.path.join(out_dir, f"{base}-p*.png"))):
            print(path)
        return
    print("pdf created, but no PyMuPDF/pdftoppm to make page images; open the pdf to look at it")


if __name__ == "__main__":
    main()
