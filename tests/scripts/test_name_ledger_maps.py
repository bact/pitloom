# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""``scripts/name_ledger/maps.py`` and ``tables.py``: a field name reaches
the ledger through any map that ends as provenance, and through any table
of names, or its place is said."""

from __future__ import annotations

from pathlib import Path

import pytest

from tests.scripts import _name_ledger as nl


def _read(root: Path, text: str, other: str = "") -> tuple[list[str], list[str]]:
    nl.tree(root, {"p/__init__.py": "", "p/m.py": text, "p/o.py": other})
    found = nl.part("fields").read_fields(nl.part("modules").Modules(root))
    return sorted(found.names), sorted(place.text for place in found.unread)


def _body(*lines: str) -> str:
    return "def f(x, y=None):\n" + "".join(f"    {line}\n" for line in lines)


@pytest.mark.parametrize(
    ("text", "wanted"),
    [
        (_body("p = {}", 'p["a"] = 1', "return Meta(provenance=p)"), ["a"]),
        (_body("p = dict(a=1)", "x.provenance = p"), ["a"]),
        (_body("p = {}", 'p.update({"a": 1}, b=2)', "M(provenance=p)"), ["a", "b"]),
        (_body("p = {}", 'p |= {"a": 1}', "M(provenance=p)"), ["a"]),
        (_body("x.provenance = {} if y else p", 'p = {"a": 1}'), ["a"]),
        (_body('p = {"a": 1}', "M(provenance={**p, **(y or {})})"), ["a"]),
        (_body('p = {"a": 1}', "M(provenance={k: v for k, v in p.items()})"), ["a"]),
        (_body('x.provenance = {k: 1 for k in ("a", "b")}'), ["a", "b"]),
        (_body("p = x.provenance", "q = p", 'q["a"] = 1'), []),
        # One that is no map of entries, and a text of that name.
        (_body("p = {}", 'p["a"] = 1', "return Meta(other=p)"), []),
        ("def f(provenance: str):\n    pass\nf(name)", []),
        (_body("provenance = read(x)"), []),
        ("class M:\n    provenance: dict = field(default_factory=dict)", []),
    ],
)
def test_a_map_is_known_by_where_it_ends(
    text: str, wanted: list[str], tmp_path: Path
) -> None:
    assert _read(tmp_path, text) == (wanted, [])


@pytest.mark.parametrize(
    "text",
    [
        # Returned, alone and as one of a tuple; by a method; made elsewhere.
        'def g():\n    e = {}\n    e["a"] = 1\n    return e\nM(provenance=g())',
        'def g():\n    e = {"a": 1}\n    return 1, e\n'
        "def f():\n    n, p = g()\n    M(provenance=p)",
        'def g():\n    e = {"a": 1}\n    return 1, e\n'
        "def f():\n    r = g()\n    n, p = r\n    M(provenance=p)",
        'def g():\n    return 1, {"a": 1}\nM(provenance=g()[1])',
        'class C:\n    def g(self):\n        return {"a": 1}\nM(provenance=c.g())',
        "from p.o import made\nM(provenance=made())",
        "from p.o import MADE\nM(provenance=MADE)",
        # Handed to a function that writes to it, and to one that ends it.
        'def g(e):\n    e["a"] = 1\ndef f():\n    p = {}\n    g(p)\n'
        "    M(provenance=p)",
        'def g(e):\n    M(provenance=e)\ndef f():\n    p = {"a": 1}\n    g(p)',
        # Given by place to a class, and written by an inner function.
        "class M:\n    name: str\n    provenance: dict[str, str]\n"
        'def f():\n    p = {"a": 1}\n    return M("n", p)',
        'def f():\n    p = {}\n    def g():\n        p["a"] = 1\n    M(provenance=p)',
    ],
)
def test_a_map_is_followed_between_functions(text: str, tmp_path: Path) -> None:
    other = 'def made():\n    e = {"a": 1}\n    return e\nMADE = {"a": 1}\n'
    assert _read(tmp_path, text, other) == (["a"], [])


@pytest.mark.parametrize(
    ("text", "place"),
    [
        (_body("p = {}", "p[x.name] = 1", "M(provenance=p)"), "x.name"),
        (_body("p = {}", "p.update(load(x))", "M(provenance=p)"), "load(x)"),
        (_body("M(provenance=x.entries)"), "x.entries"),
        (_body("M(provenance=x[y])"), "x[y]"),
        (_body("M(provenance=x['k'])"), "x['k']"),
        ("from elsewhere import P\nM(provenance=P)", "P"),
    ],
)
def test_a_write_that_cannot_be_followed_is_a_place_not_read(
    text: str, place: str, tmp_path: Path
) -> None:
    assert _read(tmp_path, text) == ([], [place])


#: A model reader that takes its names from pairs of a name and a value.
_PAIRS = """
def values(model):
    properties: dict[str, str] = {}
    lists = [("listed", model.a), ("more", model.b)]
    %s
    for key, value in lists:
        properties[key] = value
    return properties
"""


@pytest.mark.parametrize(
    "seed",
    [
        'lists.insert(0, ("seed", model.c))',
        'lists.append(("seed", model.c))',
        'lists.extend([("seed", model.c)])',
        'lists += [("seed", model.c)]',
    ],
)
def test_a_name_added_to_a_table_of_pairs_is_read(seed: str, tmp_path: Path) -> None:
    wanted = ["property.listed", "property.more", "property.seed"]
    assert _read(tmp_path, _PAIRS % seed) == (wanted, [])


def test_what_is_added_to_a_table_and_cannot_be_told_is_said(tmp_path: Path) -> None:
    names, unread = _read(tmp_path, _PAIRS % "lists.extend(model.others)")
    assert names == ["property.<name>", "property.listed", "property.more"]
    assert unread == ["property.key"]


@pytest.mark.parametrize(
    "text",
    [
        # A map a function builds, by a literal and by later keys.
        'def f(m):\n    t = {"a": m.a}\n    t["b"] = m.b\n'
        "    for k, v in t.items():\n        properties[k] = v",
        'def f(m):\n    t = {"a": 1}\n    t.setdefault("b", 2)\n'
        '    t.update({"a": 3})\n    for k in t:\n        properties[k] = 1',
        # A helper given the name; a table, with and without the default.
        "def put(properties, key):\n    properties[key] = 1\n"
        'p = {}\nput(p, "a")\nput(p, key="b")',
        "def put(keys):\n    for k in keys:\n        properties[k] = 1\n"
        'T = ("a",)\nput(T)\nput(("b",))',
        'def put(key, end=""):\n    properties[f"{key}{end}"] = 1\n'
        'put("a")\nput("", end="b")',
        'def put(key, *, end=""):\n    properties[f"{key}{end}"] = 1\n'
        'put("a")\nput("", end="b")',
    ],
)
def test_a_name_reaches_a_map_through_a_table_or_an_argument(
    text: str, tmp_path: Path
) -> None:
    names, _ = _read(tmp_path, text)
    assert names == ["property.a", "property.b"]
