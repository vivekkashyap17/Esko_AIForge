"""P2: serving size parsing and FDA servings rounding."""
from __future__ import annotations

import pytest

from app.rules.servings import (parse_serving_size_g, parse_servings_count, replace_servings_count,
                                servings_per_container, unitless_serving_size)


def test_servings_gate():
    assert servings_per_container(600, 55) == "About 11"
    assert servings_per_container(600, None) is None
    with pytest.raises(ValueError):
        servings_per_container(600, 0)


@pytest.mark.parametrize("net,serving,expected", [
    (600, 60, "10"),            # exact → no "About"
    (480, 85, "About 6"),       # 5.6 → whole number (≥ 5)
    (600, 200, "3"),
    (340, 100, "About 3.5"),    # 3.4 → nearest 0.5 (2–5 servings)
    (350, 100, "3.5"),          # exact half → no "About"
    (100, 60, "About 1.5"),
])
def test_fda_rounding(net, serving, expected):
    assert servings_per_container(net, serving) == expected


def test_parse_serving_size():
    assert parse_serving_size_g("2/3 cup (55g)") == 55
    assert parse_serving_size_g("Serving size 40 g") == 40
    assert parse_serving_size_g("Serving size 85") is None              # no unit → don't guess
    assert parse_serving_size_g("Serving size 85", assume_grams=True) == 85
    assert unitless_serving_size("Serving size 85") == 85 and unitless_serving_size("Serving size 85g") is None
    assert parse_serving_size_g("") is None and parse_serving_size_g(None) is None
    with pytest.raises(TypeError):
        parse_serving_size_g(55)


def test_servings_count_and_replace():
    assert parse_servings_count("8 servings per container") == 8
    assert parse_servings_count("Servings Per Container: About 9") == 9
    assert parse_servings_count("Amount per serving") is None
    assert replace_servings_count("8 servings per container", "About 10") == "About 10 servings per container"
    assert replace_servings_count("Servings per container: About 9", "About 11") == "Servings per container: About 11"
    assert replace_servings_count("8 SERVINGS PER CONTAINER", "About 10") == "ABOUT 10 SERVINGS PER CONTAINER"


def test_bad_inputs():
    with pytest.raises(ValueError):
        servings_per_container(-1, 55)
    with pytest.raises(TypeError):
        servings_per_container("600", 55)
