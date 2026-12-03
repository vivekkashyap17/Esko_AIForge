"""P4 (Narayan): spec sheet reader + spec cross-checks."""
from __future__ import annotations

import pytest
from openpyxl import Workbook, load_workbook

from app.dev_mocks import mock_changes
from app.schemas import ArtworkModel, ChangeRequest, SpecSheet
from app.spec.checks import split_items
from app.spec.reader import canonical_key, read_spec, spec_vs_artwork, spec_vs_changes


@pytest.fixture(scope="module")
def spec(sample_spec) -> SpecSheet:
    return read_spec(str(sample_spec))


def _xlsx(tmp_path, sheets: dict[str, list[list]], name="spec.xlsx") -> str:
    wb = Workbook()
    wb.remove(wb.active)
    for title, rows in sheets.items():
        ws = wb.create_sheet(title)
        for r in rows:
            ws.append(r)
    path = tmp_path / name
    wb.save(path)
    return str(path)


# ---------- read_spec on the real sample ----------
def test_sample_core_fields(spec):
    f = spec.fields
    assert f["net_weight"] == "480g"
    assert f["product_name"] == "Granola Berry Crunch"
    assert f["brand"] == "Dancing Fish"
    assert f["servings_per_container"] == "8"
    assert f["upc"] == "1 20000 00003 6"
    assert f["tagline"] == "Start tapping, swishing & shaking your tail fins!"
    assert f["ingredients"].startswith("INGREDIENTS: Organic Wholegrain Oat Flakes (79%)")
    assert "Honey (9%)" in f["ingredients"]
    assert f["allergens"].startswith("ALLERGEN INFORMATION: May Contain Almonds")
    assert "\n" not in f["allergens"]                      # whitespace collapsed
    assert f["storage_instructions"].startswith("Store in a cool, dry place")
    assert "USDA Organic" in f["claims"]
    assert spec.source_file == "spec_sheet.xlsx"


def test_sample_matches_xlsx_cells_by_hand(spec, sample_spec):
    """Cross-check against the raw cells (the 'check by hand' of the TEST.md gate)."""
    ws = load_workbook(sample_spec, data_only=True).worksheets[0]
    cells = {str(r[0].value).strip(): r[1].value for r in ws.iter_rows() if r[0].value and len(r) > 1}
    assert spec.fields["net_weight"] == cells["Package Size / Net Weight"]
    assert spec.fields["ingredients"] == " ".join(cells["Ingredient List"].split())
    assert spec.fields["servings_per_container"] == str(cells["Number of Servings per Package"])


def test_sample_nutrition_table(spec):
    f = spec.fields
    assert f["nutrition_calories"] == "166"                 # int cell → str
    assert f["nutrition_total_fat"] == "15g" and f["nutrition_total_fat_dv"] == "2.2%*"
    assert f["nutrition_sodium"] == "25mg"
    assert f["nutrition_calories_480g"] == "319"
    assert f["nutrition_columns"] == "250g, 480g, 1000g"


def test_sample_drops_na_and_notes(spec):
    assert "last_edited_date" not in spec.fields             # value "N/A"
    assert "registration_info_number" not in spec.fields
    assert not any(k.startswith("not_printed") or k.startswith("constructed") for k in spec.fields)
    assert spec.raw_rows and all(isinstance(c, str) for row in spec.raw_rows for c in row)
    assert any("Honey (9%)" in c for row in spec.raw_rows for c in row)


# ---------- generic layouts ----------
def test_two_column_layout_with_header_and_aliases(tmp_path):
    path = _xlsx(tmp_path, {"Spec": [["Field", "Value", "Notes"],
                                     ["Net Wt", "500 g", "check with QA"],
                                     ["Ingredients", "Oats, Honey"],
                                     ["Barcode", 12345678],
                                     ["Allergens", "N/A"],
                                     ["Serving Size", 40.0]]})
    f = read_spec(path).fields
    assert f == {"net_weight": "500 g", "ingredients": "Oats, Honey", "upc": "12345678", "serving_size": "40"}


def test_wide_layout_and_multiple_sheets(tmp_path):
    path = _xlsx(tmp_path, {"Main": [["Product Name", "Net Weight", "Ingredients", "Tagline"],
                                     ["Crunchy Oats", "1 kg", "Oats", "So good"]],
                            "Extra": [["Storage", "Keep dry"]]})
    f = read_spec(path).fields
    assert f["product_name"] == "Crunchy Oats" and f["net_weight"] == "1 kg"
    assert f["tagline"] == "So good" and f["storage_instructions"] == "Keep dry"


def test_first_value_wins_and_snake_case(tmp_path):
    path = _xlsx(tmp_path, {"A": [["Net Weight", "480g"], ["Package size", "999 g"], ["Odd Key (US) / x", "v"]]})
    f = read_spec(path).fields
    assert f["net_weight"] == "480g"
    assert f["odd_key_us_x"] == "v"
    assert canonical_key("UPC / Barcode") == "upc"


def test_bad_files(tmp_path):
    with pytest.raises(ValueError, match="not found"):
        read_spec(str(tmp_path / "missing.xlsx"))
    bad = tmp_path / "bad.xlsx"
    bad.write_bytes(b"this is not a zip")
    with pytest.raises(ValueError, match="not a valid"):
        read_spec(str(bad))


def test_empty_workbook(tmp_path):
    s = read_spec(_xlsx(tmp_path, {"Empty": []}))
    assert s.fields == {} and s.raw_rows == []


# ---------- spec_vs_artwork ----------
MATCHING = {"net_weight": "480 g", "servings_per_container": "8",
            "tagline": "Start tapping, swishing & shaking your tail fins!",
            "ingredients": "Organic Wholegrain Oat Flakes (79%), Almonds, Pecans, Honey (1%)",
            "nutrition_calories": "166", "nutrition_total_fat": "15g", "nutrition_sodium": "23mg",
            "product_name": "Berry Crunch Granola", "brand": "Dancing Fish"}


def test_spec_vs_artwork_no_warnings_on_matching_data(sample_artwork):
    assert spec_vs_artwork(SpecSheet(fields=dict(MATCHING)), sample_artwork) == []


@pytest.mark.parametrize("key,value,expect", [
    ("net_weight", "500 g", "net weight"),
    ("servings_per_container", "9", "servings"),
    ("tagline", "Totally different slogan here", "tagline"),
    ("ingredients", "Organic Wholegrain Oat Flakes (79%), Honey (9%)", "Honey (9%)"),
    ("nutrition_sodium", "99mg", "Sodium 99mg"),
    ("product_name", "Choco Crunch", "choco"),
])
def test_spec_vs_artwork_warns_when_a_field_changes(sample_artwork, key, value, expect):
    fields = dict(MATCHING, **{key: value})
    warnings = spec_vs_artwork(SpecSheet(fields=fields), sample_artwork)
    assert len(warnings) == 1 and expect.lower() in warnings[0].lower()


def test_spec_vs_artwork_real_sample(spec, sample_artwork):
    w = " | ".join(spec_vs_artwork(spec, sample_artwork))
    assert "Honey (9%)" in w and "Sodium 25mg" in w
    assert "net weight" not in w.lower()                    # both say 480g


def test_spec_vs_artwork_empty_artwork(spec):
    empty = ArtworkModel(job_id="x", source_file="x.pdf", pages=[], blocks=[])
    assert spec_vs_artwork(spec, empty) == []


# ---------- spec_vs_changes (W7) ----------
def test_spec_vs_changes_sample(spec):
    w = spec_vs_changes(spec, mock_changes())
    text = " | ".join(w)
    assert "net weight '480g'" in text and "'600 g'" in text
    assert "Honey (9%)" in text and "date syrup" in text
    assert "tagline" in text and "upc" in text
    assert all("Update the spec sheet too" in x for x in w)


def test_spec_vs_changes_already_updated():
    spec = SpecSheet(fields={"net_weight": "600 g", "ingredients": "Oats, Date Syrup"})
    changes = [ChangeRequest(id="C1", element_type="net_weight", action="replace", target_hint="480 g",
                             old_value="480 g", new_value="600 g", email_quote="x"),
               ChangeRequest(id="C2", element_type="ingredients", action="replace", target_hint="honey",
                             old_value="honey", new_value="date syrup", email_quote="y")]
    assert spec_vs_changes(spec, changes) == []


def test_split_items():
    assert split_items("INGREDIENTS: Oats (79%), Oil (Rapeseed, Sunflower), Honey (1%). Salt.") == \
        ["Oats (79%)", "Oil (Rapeseed, Sunflower)", "Honey (1%)", "Salt"]
