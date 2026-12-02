"""Mock data for P0 routes, Narayan's exports (P4) and Vivek's UI (P6a).

⚠ The artwork texts below are PLACEHOLDERS shaped like the sample carton. They are
not the real artwork. P2 replaces them with `parsing/sample_artwork.json`.
All weight/servings numbers come from the deterministic maths in FEATURES.md §3
(480 g → 16.9 OZ / 1 LB 0.9 OZ; 600 g → 21.2 OZ / 1 LB 5.2 OZ; 600/55 g → About 11).

Example:
    >>> from app.dev_mocks import mock_brief
    >>> len(mock_brief().rows)
    12

Dump JSON for the frontend mocks:  python -m app.dev_mocks --dump ../frontend/src/mocks
"""
from __future__ import annotations

from .schemas import (ArtworkElement, ArtworkModel, BBox, Brief, BriefRow, ChangeRequest,
                      DoNotChange, Evidence, PageInfo, Question, TextBlock, VerifyReport,
                      VerifyResult)

MOCK_EMAIL = (
    "Hi team, we are moving Berry Crunch from 480 g to 600 g from the next production run. "
    "We are also simplifying the recipe: the oil is now sunflower oil only, and we are replacing "
    "the honey with date syrup. Please remove the line \"Start tapping, swishing & shaking your "
    "tail fins!\" as marketing is replacing it with new copy \"Berry good mornings start with a "
    "splash of crunch\". The new barcode is coming from the GS1 team next week, so leave that "
    "empty for now.")

PAGE_W, PAGE_H, DPI = 1224.0, 792.0, 150          # one landscape dieline page (17 x 11 in)
PANELS = {"side_left": (0, 204), "front": (204, 612), "side_right": (612, 816), "back": (816, 1224)}
OLD_TAGLINE = "Start tapping, swishing & shaking your tail fins!"
NEW_TAGLINE = "Berry good mornings start with a splash of crunch"

# id, text, x0, y0, x1, y1, font size, panel
_BLOCKS = [
    ("B0_1", "DANCING FISH", 260, 60, 556, 110, 40, "front"),
    ("B0_2", "Berry Crunch", 250, 130, 566, 180, 36, "front"),
    ("B0_3", "GRANOLA", 330, 185, 486, 215, 22, "front"),
    ("B0_4", OLD_TAGLINE, 230, 240, 586, 262, 13, "front"),
    ("B0_5", "Sweetened with real honey", 260, 600, 456, 620, 12, "front"),
    ("B0_6", "Whole grain oats", 260, 630, 456, 650, 12, "front"),
    ("B0_7", "NET WT 16.9 OZ (1 LB 0.9 OZ) 480g", 220, 740, 440, 756, 10, "front"),
    ("B0_8", "Nutrition Facts", 20, 60, 184, 84, 18, "side_left"),
    ("B0_9", "About 9 servings per container", 20, 90, 184, 102, 8, "side_left"),
    ("B0_10", "Serving size 2/3 cup (55g)", 20, 104, 184, 116, 8, "side_left"),
    ("B0_11", "Calories 230", 20, 130, 184, 148, 14, "side_left"),
    ("B0_12", "Total Sugars 9g  Incl. 7g Added Sugars", 20, 160, 184, 172, 7.5, "side_left"),
    ("B0_13", "NET WT 16.9 OZ (1 LB 0.9 OZ) 480g", 630, 60, 798, 72, 8, "side_right"),
    ("B0_14", "Store in a cool, dry place. Reseal after opening.", 630, 90, 798, 112, 7, "side_right"),
    ("B0_15", "0 12345 67890 5", 650, 640, 780, 656, 9, "side_right"),
    ("B0_16", "INGREDIENTS: WHOLE GRAIN OATS, CANE SUGAR, CANOLA AND/OR SUNFLOWER OIL, HONEY, "
              "DRIED STRAWBERRIES, ALMONDS, RICE FLOUR, NATURAL FLAVOR, SALT.",
     840, 80, 1200, 124, 8, "back"),
    ("B0_17", "CONTAINS: ALMONDS.", 840, 130, 1000, 142, 8, "back"),
    ("B0_18", "Crunchy clusters baked with golden honey and a splash of berries.",
     840, 200, 1200, 230, 11, "back"),
    ("B0_19", "Distributed by Dancing Fish Foods, Portland, OR 97201", 840, 700, 1100, 712, 7, "back"),
    ("B0_20", "www.dancingfish.example  @dancingfish", 840, 720, 1100, 732, 7, "back"),
]
# id, type, label, block ids (or a bbox tuple for images)
_ELEMENTS = [
    ("E1", "brand_logo", "Brand logo – front panel", ["B0_1"]),
    ("E2", "product_name", "Product name – front panel", ["B0_2", "B0_3"]),
    ("E3", "tagline", "Tagline – front panel", ["B0_4"]),
    ("E4", "claim", "Honey claim – front panel", ["B0_5"]),
    ("E5", "claim", "Whole grain claim – front panel", ["B0_6"]),
    ("E6", "net_weight", "Net weight – front panel", ["B0_7"]),
    ("E7", "nutrition_facts", "Nutrition Facts – left side panel", ["B0_8", "B0_11", "B0_12"]),
    ("E8", "servings", "Servings – left side panel", ["B0_9", "B0_10"]),
    ("E9", "net_weight", "Net weight – right side panel", ["B0_13"]),
    ("E10", "storage_instructions", "Storage – right side panel", ["B0_14"]),
    ("E11", "barcode", "Barcode – right side panel", ["B0_15"]),
    ("E12", "ingredients", "Ingredients – back panel", ["B0_16"]),
    ("E13", "allergen_statement", "Allergen statement – back panel", ["B0_17"]),
    ("E14", "marketing_copy", "Marketing copy – back panel", ["B0_18"]),
    ("E15", "manufacturer_address", "Manufacturer address – back panel", ["B0_19"]),
    ("E16", "website_social", "Website / social – back panel", ["B0_20"]),
    ("E17", "image", "Honey dipper illustration – front panel", (470, 560, 590, 640)),
]
_BLOCK = {b[0]: b for b in _BLOCKS}


def _bb(block_id: str) -> BBox:
    _, _, x0, y0, x1, y1, _, _ = _BLOCK[block_id]
    return BBox(page=0, x0=x0, y0=y0, x1=x1, y1=y1)


def _union(boxes: list[BBox]) -> BBox:
    return BBox(page=boxes[0].page, x0=min(b.x0 for b in boxes), y0=min(b.y0 for b in boxes),
                x1=max(b.x1 for b in boxes), y1=max(b.y1 for b in boxes))


def mock_artwork(job_id: str = "mock") -> ArtworkModel:
    """One page, 20 text blocks, 17 labelled elements, 4 panels."""
    px = int(PAGE_W / 72 * DPI), int(PAGE_H / 72 * DPI)
    pages = [PageInfo(page=0, width=PAGE_W, height=PAGE_H, image_url=f"/api/jobs/{job_id}/pages/0.png",
                      image_width=px[0], image_height=px[1])]
    blocks = [TextBlock(id=i, text=t, bbox=_bb(i), font="Helvetica", size=s, panel=p)
              for i, t, _, _, _, _, s, p in _BLOCKS]
    elements = []
    for eid, etype, label, ref in _ELEMENTS:
        if isinstance(ref, tuple):
            box, text, ids, panel = BBox(page=0, x0=ref[0], y0=ref[1], x1=ref[2], y1=ref[3]), "", [], "front"
        else:
            box, ids = _union([_bb(b) for b in ref]), list(ref)
            text, panel = " ".join(_BLOCK[b][1] for b in ref), _BLOCK[ref[0]][7]
        elements.append(ArtworkElement(id=eid, element_type=etype, label=label, text=text,
                                       block_ids=ids, bbox=box, panel=panel))
    panels = {n: BBox(page=0, x0=a, y0=0, x1=b, y1=PAGE_H) for n, (a, b) in PANELS.items()}
    return ArtworkModel(job_id=job_id, source_file="artwork_480g.pdf", pages=pages,
                        blocks=blocks, elements=elements, panels=panels)


def mock_changes() -> list[ChangeRequest]:
    c = ChangeRequest
    return [
        c(id="C1", element_type="net_weight", action="replace", target_hint="480 g", old_value="480 g",
          new_value="600 g", email_line=1,
          email_quote="we are moving Berry Crunch from 480 g to 600 g from the next production run"),
        c(id="C2", element_type="ingredients", action="replace", target_hint="oil",
          new_value="sunflower oil", email_line=2, email_quote="the oil is now sunflower oil only"),
        c(id="C3", element_type="ingredients", action="replace", target_hint="honey", old_value="honey",
          new_value="date syrup", email_line=2, email_quote="we are replacing the honey with date syrup"),
        c(id="C4", element_type="tagline", action="replace", target_hint=OLD_TAGLINE,
          old_value=OLD_TAGLINE, new_value=NEW_TAGLINE, email_line=3,
          email_quote=f"Please remove the line \"{OLD_TAGLINE}\" as marketing is replacing it with "
                      f"new copy \"{NEW_TAGLINE}\""),
        c(id="C5", element_type="barcode", action="leave_empty", target_hint="barcode", email_line=4,
          email_quote="The new barcode is coming from the GS1 team next week, so leave that empty for now"),
    ]


def _row(rid, element, etype, cur, new, loc, blocks, reason, src, ref, ev, **kw) -> BriefRow:
    return BriefRow(id=rid, element=element, element_type=etype, current_value=cur, new_value=new,
                    location_text=loc, bboxes=[_bb(b) for b in blocks], reason=reason,
                    source_type=src, source_ref=ref, evidence=ev, **kw)


def _email(line: int, quote: str) -> Evidence:
    return Evidence(kind="email", text=quote, ref=f"email line {line}")


def _art(block_id: str) -> Evidence:
    return Evidence(kind="artwork", text=_BLOCK[block_id][1], ref=block_id, bbox=_bb(block_id))


def mock_rows() -> list[BriefRow]:
    ch = {c.id: c for c in mock_changes()}
    wt_old, wt_new = "NET WT 16.9 OZ (1 LB 0.9 OZ) 480g", "NET WT 21.2 OZ (1 LB 5.2 OZ) 600g"
    wt_rule = Evidence(kind="rule", text="600 g = 21.16 oz = 1 lb 5.2 oz; format mirrored from artwork",
                       ref="rule:net_weight_us_dual")
    fit = f"New line is {len(NEW_TAGLINE)} chars vs {len(OLD_TAGLINE)} chars " \
          f"({len(NEW_TAGLINE) / len(OLD_TAGLINE):.0%} of old) at 13 pt"
    return [
        _row("R1", "Net weight statement (front panel)", "net_weight", wt_old, wt_new,
             "Front panel, bottom-left", ["B0_7"], "Pack size changes from 480 g to 600 g",
             "email", "Email line 1", [_email(1, ch["C1"].email_quote), _art("B0_7"), wt_rule],
             confidence=0.97, question_ids=["Q3"], status="accepted", related_change_id="C1"),
        _row("R2", "Net weight statement (right side panel)", "net_weight", wt_old, wt_new,
             "Right side panel, top", ["B0_13"], "Same weight statement repeated on side panel",
             "inferred", "Inferred from C1 (480 g → 600 g)", [_art("B0_13"), wt_rule],
             confidence=0.93, question_ids=["Q3"], related_change_id="C1"),
        _row("R3", "Servings per container (Nutrition Facts)", "servings",
             "About 9 servings per container", "About 11 servings per container",
             "Left side panel, Nutrition Facts", ["B0_9"],
             "600 g ÷ 55 g serving = 10.9 → FDA rounding 'About 11'", "inferred",
             "Inferred from C1 (480 g → 600 g)",
             [_art("B0_9"), _art("B0_10"), Evidence(kind="rule", text="600 / 55 = 10.9 → About 11",
                                                    ref="rule:servings_fda_rounding")],
             confidence=0.9, related_change_id="C1"),
        _row("R4", "Nutrition Facts values (calories, sugars)", "nutrition_facts",
             "Calories 230 · Total Sugars 9g · Incl. 7g Added Sugars", None,
             "Left side panel, Nutrition Facts", ["B0_11", "B0_12"],
             "Recipe change (honey → date syrup, oil) changes nutrient values; new values must come from R&D",
             "inferred", "Inferred from C2, C3", [_art("B0_11"), _art("B0_12")],
             confidence=0.85, needs_input=True, question_ids=["Q1"], related_change_id="C3"),
        _row("R5", "Ingredients – oil wording", "ingredients", "CANOLA AND/OR SUNFLOWER OIL",
             "SUNFLOWER OIL", "Back panel, ingredients list", ["B0_16"],
             "Oil is now sunflower oil only", "email", "Email line 2",
             [_email(2, ch["C2"].email_quote), _art("B0_16")], confidence=0.95, related_change_id="C2"),
        _row("R6", "Ingredients – honey", "ingredients", "HONEY", "DATE SYRUP",
             "Back panel, ingredients list", ["B0_16"], "Honey replaced with date syrup", "email",
             "Email line 2", [_email(2, ch["C3"].email_quote), _art("B0_16")],
             confidence=0.95, question_ids=["Q2"], related_change_id="C3"),
        _row("R7", "Honey claim (front panel)", "claim", "Sweetened with real honey", None,
             "Front panel, lower middle", ["B0_5"],
             "Claim is no longer true because C3 replaces honey with date syrup; new wording needed",
             "inferred", "Inferred from C3 (honey → date syrup)", [_art("B0_5")],
             confidence=0.88, needs_input=True, related_change_id="C3"),
        _row("R8", "Marketing copy mentioning honey (back panel)", "marketing_copy",
             "Crunchy clusters baked with golden honey and a splash of berries.", None,
             "Back panel, upper middle", ["B0_18"],
             "Copy mentions honey, which C3 removes from the recipe", "inferred",
             "Inferred from C3 (honey → date syrup)", [_art("B0_18")],
             confidence=0.82, needs_input=True, related_change_id="C3"),
        BriefRow(id="R9", element="Honey dipper illustration (front panel)", element_type="image",
                 current_value="[image] honey dipper illustration",
                 new_value="[image] remove or replace with a date / date-syrup visual (designer to propose)",
                 location_text="Front panel, lower right",
                 bboxes=[BBox(page=0, x0=470, y0=560, x1=590, y1=640)],
                 reason="Honey imagery would mislead after C3 removes honey", source_type="inferred",
                 source_ref="Inferred from C3 (vision check)",
                 evidence=[Evidence(kind="vision", text="Honey dipper with drip detected",
                                    ref="E17", bbox=BBox(page=0, x0=470, y0=560, x1=590, y1=640))],
                 confidence=0.7, related_change_id="C3"),
        _row("R10", "Tagline (front panel)", "tagline", OLD_TAGLINE, NEW_TAGLINE,
             "Front panel, below product name", ["B0_4"], "Marketing replaces the tagline", "email",
             "Email line 3", [_email(3, ch["C4"].email_quote), _art("B0_4"),
                              Evidence(kind="rule", text=fit, ref="rule:text_fit")],
             confidence=0.96, question_ids=["Q4"], related_change_id="C4"),
        _row("R11", "Barcode / UPC (right side panel)", "barcode", "0 12345 67890 5",
             "[EMPTY PLACEHOLDER] UPC pending from GS1 – keep size and quiet zone",
             "Right side panel, bottom", ["B0_15"],
             "New pack size needs a new GTIN; email says leave empty for now", "email", "Email line 4",
             [_email(4, ch["C5"].email_quote), _art("B0_15")], confidence=0.95,
             status="accepted", related_change_id="C5"),
        _row("R12", "'Honey-kissed clusters' callout (top panel)", "marketing_copy",
             "Honey-kissed clusters", None, "Not found on artwork", [],
             "AI suggested this honey mention, but the text could not be found on the artwork",
             "inferred", "Inferred from C3 (honey → date syrup)",
             [Evidence(kind="rule", text="Best artwork match score 41 < 88", ref="guard:not_found")],
             confidence=0.35, verified_on_artwork=False, needs_input=True, related_change_id="C3"),
    ]


def mock_questions() -> list[Question]:
    q = Question
    return [
        q(id="Q1", kind="missing_info", related_row_ids=["R4"],
          text="Please provide the updated Nutrition Facts values for the new recipe "
               "(honey → date syrup, sunflower oil).",
          why="Recipe changes change calories and sugars. We never guess nutrition numbers.",
          options=["Upload/enter values", "Keep current values — R&D confirmed no change",
                   "Leave as TBD placeholder"]),
        q(id="Q2", kind="missing_info", related_row_ids=["R6"],
          text="Does the ingredient order change after replacing honey with date syrup?",
          why="Ingredients must be listed by weight; the new amount of date syrup may move it.",
          options=["Same position", "Enter new order"]),
        q(id="Q3", kind="missing_info", related_row_ids=["R1", "R2"],
          text="Will the carton size/dieline change for 600 g?",
          why="25% more product usually needs a bigger carton, which moves every element.",
          options=["Same carton", "New carton (dieline to follow)", "Not sure yet"]),
        q(id="Q4", kind="missing_info", related_row_ids=["R10"], text="Exact text for the new line?",
          why="The email gives the new copy without punctuation; the old line ends with '!'.",
          options=[NEW_TAGLINE, NEW_TAGLINE + "!", NEW_TAGLINE + "."]),
        q(id="Q5", kind="confirm_inference", blocking=False, related_row_ids=[],
          text="Product may now qualify as vegan. Add a vegan claim?",
          why="Honey was the only animal-derived ingredient we found. Regulatory should confirm.",
          options=["No", "Yes – add claim", "Ask regulatory"]),
    ]


def mock_do_not_change() -> list[DoNotChange]:
    items = [("D1", "Brand logo", "B0_1", "Front panel, top", "Not affected by any requested change"),
             ("D2", "Product name", "B0_2", "Front panel, top", "Not affected by any requested change"),
             ("D3", "Allergen statement", "B0_17", "Back panel, below ingredients",
              "Verified: date syrup and sunflower oil add no new allergens"),
             ("D4", "Manufacturer address", "B0_19", "Back panel, bottom", "Not affected by any requested change"),
             ("D5", "Website / social", "B0_20", "Back panel, bottom", "Not affected by any requested change"),
             ("D6", "Whole grain claim", "B0_6", "Front panel, lower middle", "Oats unchanged by the recipe change")]
    return [DoNotChange(id=i, element=e, current_value=_BLOCK[b][1], location_text=loc, bbox=_bb(b),
                        reason=r) for i, e, b, loc, r in items]


def mock_brief(job_id: str = "mock") -> Brief:
    """~12 rows, 5 questions, 6 do-not-change items, 2 warnings."""
    return Brief(job_id=job_id, product_name="Dancing Fish Berry Crunch Granola",
                 changes=mock_changes(), rows=mock_rows(), questions=mock_questions(),
                 do_not_change=mock_do_not_change(),
                 warnings=["Do not send to print: barcode pending from GS1.",
                           "Do not send to print: Nutrition Facts values pending from R&D."])


def mock_verify_report(brief: Brief) -> VerifyReport:
    results = []
    for i, row in enumerate(r for r in brief.rows if r.status != "rejected"):
        if row.new_value is None or row.needs_input:
            results.append(VerifyResult(row_id=row.id, status="cannot_verify", note="No final value to check"))
        else:
            ok = i % 3 != 2
            results.append(VerifyResult(row_id=row.id, status="applied" if ok else "not_applied",
                                        found_text=row.new_value if ok else row.current_value,
                                        bbox=row.bboxes[0] if row.bboxes else None, note="mock result"))
    return VerifyReport(job_id=brief.job_id, results=results)


if __name__ == "__main__":
    import argparse
    from pathlib import Path

    ap = argparse.ArgumentParser(description="Dump mock JSON for the frontend.")
    ap.add_argument("--dump", required=True, help="output folder, e.g. ../frontend/src/mocks")
    out = Path(ap.parse_args().dump)
    out.mkdir(parents=True, exist_ok=True)
    (out / "brief.json").write_text(mock_brief().model_dump_json(indent=2), encoding="utf-8")
    (out / "artwork.json").write_text(mock_artwork().model_dump_json(indent=2), encoding="utf-8")
    print(f"wrote {out / 'brief.json'} and {out / 'artwork.json'}")
