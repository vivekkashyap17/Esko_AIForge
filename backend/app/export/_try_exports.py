"""Build every export from mock / sample data, to look at them by hand (owner: Narayan, P4).

Two sets:
- `mock/`   : `dev_mocks.mock_brief()` + `mock_artwork()` (placeholder coordinates), pins drawn on
              the sample PDF.
- `sample/` : rows made by the real deterministic rules (`rules.apply_ripple_rules`) on the real
              parse `parsing/sample_artwork.json`, with spec-sheet warnings; pins at real places.

Usage (from backend/):
    python -m app.export._try_exports                 # writes to data/try_exports/
    python -m app.export._try_exports --out /tmp/x
"""
from __future__ import annotations

import argparse
import logging
from pathlib import Path

from ..config import SAMPLES_DIR, get_settings
from ..dev_mocks import mock_artwork, mock_brief, mock_changes
from ..schemas import ArtworkModel, Brief
from .agency_email import render_agency_email
from .annotate import annotate_artwork
from .brief_pdf import render_brief_pdf
from .brief_xlsx import render_brief_xlsx

SAMPLE_JSON = Path(__file__).resolve().parents[1] / "parsing" / "sample_artwork.json"
SAMPLE_PDF = SAMPLES_DIR / "artwork_480g.pdf"
SAMPLE_SPEC = SAMPLES_DIR / "spec_sheet.xlsx"


def load_sample_artwork() -> ArtworkModel:
    return ArtworkModel.model_validate_json(SAMPLE_JSON.read_text(encoding="utf-8"))


def sample_brief(artwork: ArtworkModel) -> Brief:
    """A brief on the real artwork: rule rows only (no LLM), spec warnings, a few decisions."""
    from ..rules.ripple import apply_ripple_rules
    from ..spec.reader import read_spec, spec_vs_artwork, spec_vs_changes

    changes = mock_changes()
    spec = read_spec(str(SAMPLE_SPEC)) if SAMPLE_SPEC.exists() else None
    rows = apply_ripple_rules(changes, artwork, spec)
    for i, r in enumerate(rows, start=1):
        r.id = f"R{i}"
        r.status = "accepted" if not r.needs_input else "pending"
    warnings = (spec_vs_changes(spec, changes) + spec_vs_artwork(spec, artwork)) if spec else []
    base = mock_brief(artwork.job_id)
    return Brief(job_id=artwork.job_id, product_name=base.product_name, changes=changes, rows=rows,
                 questions=base.questions[:3], warnings=warnings)


def build_all(brief: Brief, artwork: ArtworkModel, pdf_path: Path, out_dir: Path) -> dict[str, str]:
    """All 4 outputs (+ JSON) into out_dir. Returns {kind: path}."""
    out_dir.mkdir(parents=True, exist_ok=True)
    email = out_dir / "agency_email.txt"
    email.write_text(render_agency_email(brief), encoding="utf-8")
    (out_dir / "brief.json").write_text(brief.model_dump_json(indent=2), encoding="utf-8")
    return {
        "xlsx": render_brief_xlsx(brief, str(out_dir / "brief.xlsx")),
        "pdf": render_brief_pdf(brief, artwork, str(out_dir / "brief.pdf"), pdf_path=str(pdf_path)),
        "annotated": annotate_artwork(str(pdf_path), brief, str(out_dir / "annotated_artwork.pdf")),
        "email": str(email),
    }


def main(out: str | None = None) -> dict[str, dict[str, str]]:
    root = Path(out) if out else get_settings().data_dir / "try_exports"
    results = {"mock": build_all(mock_brief(), mock_artwork(), SAMPLE_PDF, root / "mock")}
    if SAMPLE_JSON.exists():
        art = load_sample_artwork()
        results["sample"] = build_all(sample_brief(art), art, SAMPLE_PDF, root / "sample")
    return results


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    ap = argparse.ArgumentParser(description="Build every export from mock and sample data.")
    ap.add_argument("--out", help="output folder (default: <DATA_DIR>/try_exports)")
    for name, files in main(ap.parse_args().out).items():
        for kind, path in files.items():
            logging.info("%s %-9s %s", name, kind, path)
