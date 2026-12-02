"""extract_artwork(): PDF → ArtworkModel (line-level text blocks, panels, page images).

Example:
    >>> art = extract_artwork("samples/artwork_480g.pdf", "job1", "backend/data/jobs/job1")
    >>> [b.text for b in art.blocks if "480" in b.text]
    ['480g']

CLI (regenerates parsing/sample_artwork.json from the sample):
    cd backend && python -m app.parsing.pdf_extract ../samples/artwork_480g.pdf
"""
from __future__ import annotations

import logging
from pathlib import Path

from ..config import get_settings
from ..schemas import ArtworkElement, ArtworkModel, BBox, TextBlock
from .dieline import read_dieline
from .panels import detect_panels, panel_of
from .render import open_pdf, render_pages
from .textlines import build_lines

log = logging.getLogger(__name__)
SAMPLE_JSON = Path(__file__).with_name("sample_artwork.json")


def extract_artwork(pdf_path: str, job_id: str, job_dir: str) -> ArtworkModel:
    """Text blocks (one per visual line, with bbox, font, size, colour, panel), rendered
    pages, panels. `elements` holds only graphic-only items found from layer names
    (e.g. a vector barcode, ids "G1"…); the AI labeller adds the text elements."""
    doc = open_pdf(pdf_path)
    try:
        pages = render_pages(pdf_path, str(Path(job_dir) / "pages"),
                             dpi=get_settings().render_dpi, job_id=job_id)
        blocks: list[TextBlock] = []
        dielines, graphics = {}, []
        for page in doc:
            _, tech = build_lines(page)
            dl = read_dieline(page, tech)
            dielines[page.number] = dl
            lines, _ = build_lines(page, dl.v_folds)
            lines.sort(key=lambda r: (round(r.bbox[1]), r.bbox[0]))
            for n, ln in enumerate(lines, 1):
                x0, y0, x1, y1 = ln.bbox
                blocks.append(TextBlock(id=f"B{page.number}_{n}", text=ln.text,
                                        bbox=BBox(page=page.number, x0=x0, y0=y0, x1=x1, y1=y1),
                                        font=ln.font, size=round(ln.size, 2), color=ln.color))
            graphics += [(page.number, g) for g in dl.graphics]
        panels = detect_panels(blocks, pages, dielines)
        for b in blocks:
            b.panel = panel_of(b.bbox, panels)
        elements = []
        for i, (pno, (kind, box, layer)) in enumerate(graphics, 1):
            bb = BBox(page=pno, x0=box[0], y0=box[1], x1=box[2], y1=box[3])
            elements.append(ArtworkElement(id=f"G{i}", element_type=kind, text="",
                                           label=f"{kind.capitalize()} (graphic, layer '{layer}')",
                                           bbox=bb, panel=panel_of(bb, panels)))
        if not blocks:
            log.warning("No text found in %s (scanned PDF? OCR is not enabled)", pdf_path)
        return ArtworkModel(job_id=job_id, source_file=Path(pdf_path).name, pages=pages,
                            blocks=blocks, elements=elements, panels=panels)
    finally:
        doc.close()


def write_sample_json(pdf_path: str, out_path: Path = SAMPLE_JSON) -> ArtworkModel:
    """Parse the sample and save it (job_id 'sample'; page PNGs go to DATA_DIR/jobs/sample)."""
    job_dir = get_settings().jobs_dir / "sample"
    art = extract_artwork(pdf_path, "sample", str(job_dir))
    out_path.write_text(art.model_dump_json(indent=1), encoding="utf-8")
    return art


if __name__ == "__main__":
    import sys

    src = sys.argv[1] if len(sys.argv) > 1 else str(Path(__file__).resolve().parents[3] / "samples" / "artwork_480g.pdf")
    a = write_sample_json(src)
    print(f"{len(a.blocks)} blocks, {len(a.panels)} panels, {len(a.elements)} graphics → {SAMPLE_JSON}")
