"""P2: grams → US net weight (deterministic maths)."""
from __future__ import annotations

import pytest

from app.rules.units import format_like, format_us_net_weight, grams_to_oz, lb_oz, parse_net_weight_g

US_480 = "NET WT 16.9 OZ (1 LB 0.9 OZ) 480g"


def test_grams_to_oz():
    assert grams_to_oz(600) == pytest.approx(21.16, abs=0.01)
    assert grams_to_oz(480) == pytest.approx(16.93, abs=0.01)
    assert lb_oz(600) == (1, 5.2) and lb_oz(480) == (1, 0.9)


def test_format_mirrors_us_pattern():                       # P2 gate
    assert format_us_net_weight(600, pattern_example=US_480) == "NET WT 21.2 OZ (1 LB 5.2 OZ) 600g"
    assert format_us_net_weight(600, "Net Wt. 16.9 oz (1 lb 0.9 oz) 480 g") == "Net Wt. 21.2 oz (1 lb 5.2 oz) 600 g"
    assert format_us_net_weight(600, "480 g (16.9 oz)") == "600 g (21.2 oz)"


def test_format_metric_only_pattern_adds_us_units():
    out = format_us_net_weight(600, "480g")
    assert out == "NET WT 21.2 OZ (1 LB 5.2 OZ) 600g"
    assert "21.2 OZ" in out and "1 LB 5.2 OZ" in out and "600g" in out


def test_format_defaults_and_edges():
    assert format_us_net_weight(600) == "NET WT 21.2 OZ (1 LB 5.2 OZ) 600 g"
    assert format_us_net_weight(300) == "NET WT 10.6 OZ (300 g)"                       # under 1 lb
    assert format_us_net_weight(300, US_480) == "NET WT 10.6 OZ (300g)"                # no "0 LB"
    assert format_us_net_weight(453.59237) == "NET WT 16.0 OZ (1 LB) 454 g"


def test_format_like_only_touches_old_weight():
    assert format_like(600, "480g") == "600g"
    assert format_like(600, "0,48 kg") == "0,60 kg"
    assert format_like(600, "Fat 15g · Net 480g", old_g=480) == "Fat 15g · Net 600g"
    assert format_like(600, US_480, old_g=parse_net_weight_g("16.9 oz")) == "NET WT 21.2 OZ (1 LB 5.2 OZ) 600g"


def test_parse_net_weight():
    assert parse_net_weight_g("600 g") == 600
    assert parse_net_weight_g("1.2kg") == 1200
    assert parse_net_weight_g("1 LB 5.2 OZ") == pytest.approx(601.0, abs=0.1)
    assert parse_net_weight_g("no weight here") is None and parse_net_weight_g(None) is None


@pytest.mark.parametrize("bad", [0, -5])
def test_bad_weights_raise(bad):
    with pytest.raises(ValueError):
        format_us_net_weight(bad)
    with pytest.raises(ValueError):
        grams_to_oz(bad)


def test_bad_types_raise():
    with pytest.raises(TypeError):
        grams_to_oz("600")
    with pytest.raises(TypeError):
        format_like(600, None)
