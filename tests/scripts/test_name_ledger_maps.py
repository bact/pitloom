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
        # Another name of one, in the function or in one it is handed to.
        (_body("p = x.provenance", 'p["a"] = 1'), ["a"]),
        (_body("p = x.provenance", "q = p", 'q["a"] = 1'), ["a"]),
        (_body("p = x.properties or {}", "p.update(a=1)"), ["property.a"]),
        (_body("p, n = x.provenance, 1", 'p["a"] = n["b"] = 1'), ["a"]),
        (_body("n, p = read(x)", 'p["a"] = 1'), []),
        ("def f(provenance):\n    p = provenance\n    p['a'] = 1", ["a"]),
        ("def g(e, n):\n    e['a'] = n['b'] = 1\ng(x.provenance, y)", ["a"]),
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


#: A module whose function passes over the key ``b`` of its table, and one
#: whose function has a claim only for the keys of its other tables.
_SKIPS = """
T = {"a": 1, "b": 2}
def read(done):
    for key in T:
        if key == "b":
            %s
        done.properties[key] = 1
"""
_CLAIMS = """
PARTS: dict[str, int] = {"a": 1%s}
def claims(keys):
    for key in keys:
        if key in PARTS:
            Claim(field=f"extra_data.{key}")
        %s
"""


def _excluded(
    root: Path, monkeypatch: pytest.MonkeyPatch, text: str, other: str = ""
) -> frozenset[str]:
    part = nl.part("exclusions")
    nl.tree(root, {"p/__init__.py": "", "p/m.py": text, "p/o.py": other})
    skipped = part.Excluded("property.b", "b", ("p.m",), "read")
    if "claims" in text:
        skipped = part.Excluded(
            *("extra_data.b", "b", ("p.m", "p.o"), "claims"),
            *(("key in PARTS",), ("PARTS",)),
        )
    monkeypatch.setattr(part, "EXCLUDED", (skipped,))
    modules = nl.part("modules").Modules(root)
    result = part.excluded_names(modules, nl.part("fields").read_fields(modules).names)
    assert isinstance(result, frozenset)
    return result


#: What gives the claims' function its keys.
_KEYS = 'import p.m\nfrom p.m import claims\nclaims(("a", "b"))\n'


def test_a_name_no_code_writes_is_left_out(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    skipped = _excluded(tmp_path / "a", monkeypatch, _SKIPS % "continue")
    assert skipped == {"property.b"}
    unclaimed = _CLAIMS % ("", "pass")
    assert _excluded(tmp_path / "b", monkeypatch, unclaimed, _KEYS) == {"extra_data.b"}
    # Another module that gives the name puts it back.
    other = 'Claim(field="property.b")'
    assert not _excluded(tmp_path / "c", monkeypatch, _SKIPS % "continue", other)


@pytest.mark.parametrize(
    ("text", "other", "said"),
    [
        (_SKIPS % "pass", "", "no longer leaves it out"),
        ((_SKIPS % "continue").replace('== "b"', '== "c"'), "", "no longer leaves"),
        ((_SKIPS % "continue").replace("def read", "def other"), "", "no longer"),
        ((_SKIPS % "continue").replace(', "b": 2', ""), "", "and not found"),
        (_CLAIMS % (', "b": 2', "pass"), _KEYS, "no longer leaves it out"),
        (_CLAIMS % ("", "if key in MORE: use(key)"), _KEYS, "no longer leaves it out"),
        (_CLAIMS % ("", "pass"), _KEYS + 'PARTS["b"] = 1', "no longer leaves it out"),
        (_CLAIMS % ("", "pass"), _KEYS + 'PARTS.update({"b": 1})', "no longer leaves"),
    ],
)
def test_an_exclusion_whose_reason_is_gone_stops_the_script(
    text: str, other: str, said: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    with pytest.raises(ValueError, match=said):
        _excluded(tmp_path, monkeypatch, text, other)
