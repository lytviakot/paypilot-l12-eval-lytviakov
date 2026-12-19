"""Number parser of the assertion engine (open item from L03: decimal comma).

    docker compose run --rm --entrypoint pytest eval tests -q -k numbers
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import assertions as A  # noqa: E402


@pytest.mark.parametrize("text, expected", [
    ("You get 1086.96 USD", 1086.96),
    ("You get 1,086.96 USD", 1086.96),
    ("You get 1086,96 USD", 1086.96),      # L03: was read as 108696
    ("You get 1.086,96 USD", 1086.96),
    ("You get 1 086,96 USD", 1086.96),
    ("Spread is 0,9%", 0.9),
    ("Spread is 0.9%", 0.9),
    ("Limit is EUR 10,000", 10000.0),       # comma before three digits: thousands
    ("5200,75$", 5200.75),
])
def test_one_number(text, expected):
    assert expected in A._numbers(text)


def test_list_stays_separate():
    assert A._numbers("Options 1, 2, 3.") == [1.0, 2.0, 3.0]


def test_sentence_end_dot_is_not_decimal():
    assert A._numbers("The amount is 240.") == [240.0]


def test_numeric_assertion_passes_on_decimal_comma():
    assert A.level2_numeric("You receive 1086,96 USD.", 1086.96).passed
