"""Which names in the WikiArt mirror are pieces of titles. No data needed.

    python -I -X utf8 scripts/atlas/test_works.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_works import MIN_WORKS, key, title_pieces  # noqa: E402


def pieces(*names):
    """names: (as spelt, number of works, source)"""
    spelt = [a for a, n, _ in names for _ in range(n)]
    src = [s for _, n, s in names for _ in range(n)]
    first = {}
    for a in spelt:
        first.setdefault(key(a), a)
    return title_pieces(spelt, [first[key(a)] if key(a) else a for a in spelt], src)


def test_few_works():
    assert pieces(("The Dream", 1, "wikiart"), ("St. Barbara", MIN_WORKS - 1, "wikiart"),
                  ("Nicholas Hilliard", MIN_WORKS, "wikiart")) == {"The Dream", "St. Barbara"}


def test_an_open_work_vouches_for_the_name():
    assert pieces(("Judith Leyster", 1, "open"), ("Judith Leyster", 1, "wikiart")) == set()


def test_numbers_do_not_add_up_to_an_artist():
    assert pieces(*((f"no. {n}", 1, "wikiart") for n in (209, 301, 396, 507))) == {"no. 209"}  # the four under one name


def test_a_second_spelling_does_not_lose_an_artist():
    assert pieces(("- Franz Kline", 1, "wikiart"), ("Franz Kline", 36, "wikiart")) == set()


def test_read_by_eye():
    assert pieces(("Hana Kurabe", 9, "wikiart"), ("1", 5, "wikiart"), ("Arman", 9, "wikiart")) == {"Hana Kurabe", "1"}


if __name__ == "__main__":
    for name, f in list(globals().items()):
        if name.startswith("test_"):
            f()
            print("ok", name)
