"""Help for checking eval/answer_key.json by hand against the real artwork PDF.

Prints every text line of the PDF (page, bbox, font size) and flags lines that hit
answer-key keywords (480, honey, oil, tagline, serving, barcode ...). Copy the exact
text into `current_text`, then set `verified_on_pdf: true` in answer_key.json.

Usage:  python eval/dump_artwork_text.py [samples/artwork_480g.pdf] [--hits-only]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from run_eval import REPO_ROOT, has_any, load_key  # noqa: E402


def key_keywords(key: dict) -> dict[str, list[str]]:
    out = {k["id"]: k["current_any"] for k in key["rows"]}
    out.update({d["id"]: d["keywords_any"] for d in key.get("do_not_change", [])})
    return out


def dump(pdf_path: Path, hits_only: bool = False) -> int:
    import pymupdf as fitz
    kw = key_keywords(load_key())
    n = 0
    with fitz.open(pdf_path) as doc:
        for page in doc:
            print(f"=== page {page.number}  {page.rect.width:.0f} x {page.rect.height:.0f} pt "
                  f"| images: {len(page.get_images())}")
            for block in page.get_text("dict")["blocks"]:
                for line in block.get("lines", []):
                    text = "".join(s["text"] for s in line["spans"]).strip()
                    if not text:
                        continue
                    hits = [kid for kid, words in kw.items() if has_any(text, words)]
                    if hits_only and not hits:
                        continue
                    x0, y0, x1, y1 = line["bbox"]
                    size = max(s["size"] for s in line["spans"])
                    tag = f"  <-- {', '.join(hits)}" if hits else ""
                    print(f"[{x0:6.1f},{y0:6.1f},{x1:6.1f},{y1:6.1f}] {size:4.1f}pt  {text}{tag}")
                    n += 1
    return n


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("pdf", nargs="?", default=str(REPO_ROOT / "samples" / "artwork_480g.pdf"))
    ap.add_argument("--hits-only", action="store_true")
    a = ap.parse_args()
    if not Path(a.pdf).exists():
        sys.exit(f"PDF not found: {a.pdf}")
    print(f"{dump(Path(a.pdf), a.hits_only)} lines")
