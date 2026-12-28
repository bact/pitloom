# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The names the ledger lists, read from the code: field names on seeded
modules, each way the code can give one, and the names of the real code
that a registry holds.

See also: ``tests/scripts/test_generate_name_ledger.py`` (the pages).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

from pathlib import Path

import pytest

from pitloom.core import claim as cm
from tests.scripts import _name_ledger as nl

pytestmark = pytest.mark.platform  # paths

names = nl.part("names")
Modules = nl.part("modules").Modules


def _fields(root: Path, **files: str) -> tuple[list[str], list[str]]:
    """The field names and the places not read of the modules *files*."""
    nl.tree(root, {f"p/{name}.py": text for name, text in files.items()})
    nl.tree(root, {"p/__init__.py": files.get("__init__", "")})
    found = nl.part("fields").read_fields(Modules(root))
    return sorted(found.names), sorted(place.text for place in found.unread)


@pytest.mark.parametrize(
    ("text", "wanted"),
    [
        ('Claim(field="a", asserter=X)', ["a"]),
        ('cm.StandIn(field="a")', ["a"]),
        ('replace(claim, field="a")', ["a"]),
        ('EnrichedField.of("a", claim, "v")', ["a"]),
        ('Other.of("a")', []),
        ('statement = {"schema": URL, "field": "a"}', ["a"]),
        ('statement = {"kind": "k", "field": "a"}', []),
        ('Other(field="a")', []),
        ('meta.provenance["a"] = entry', ["a"]),
        ('value = meta.provenance["a"]', []),
        ('provenance.setdefault("a", entry)', ["a"]),
        ('provenance.get("a")', []),
        ('provenance = {"a": x, **more}', ["a"]),
        ('provenance: dict[str, str] = {"a": x}', ["a"]),
        ('Meta(provenance={"a": x})', ["a"]),
        ('properties["a"] = 1', ["property.a"]),
        ('hyperparameters = {"a": 1}', ["hyperparameter.a"]),
        ('extra_data["a"] = extra_lists["b"] = 1', ["extra_data.a", "extra_list.b"]),
        ('other["a"] = 1', []),
        ("properties[key] = 1", ["property.<name>"]),
        ('Claim(field=f"a.{key}.b")', ["a.<name>.b"]),
        ('Claim(field="a" + "b")', ["ab"]),
        ('Claim(field="a" if x else "b")', ["a", "b"]),
        ('Claim(field=x or "b")', ["b"]),
        ("Claim(field=claim.field)", []),
        ("Claim(field=None)", []),
    ],
)
def test_a_field_name_given_as_it_is(
    text: str, wanted: list[str], tmp_path: Path
) -> None:
    found, _ = _fields(tmp_path, m=text)
    assert found == wanted


@pytest.mark.parametrize(
    ("text", "wanted"),
    [
        ('A = "a"\nClaim(field=A)', ["a"]),
        ('A: Final = "a"\nB = A\nClaim(field=B)', ["a"]),
        ('T = ("a", "b")\nfor x in T:\n    Claim(field=x)', ["a", "b"]),
        ('T = [("a", 1), ("b", 2)]\nfor x, _ in T:\n    Claim(field=x)', ["a", "b"]),
        ('T = {"k": "a"}\nfor _, x in T.items():\n    Claim(field=x)', ["a"]),
        ('T = {"k": "a"}\nfor x in T:\n    Claim(field=x)', ["k"]),
        ('T = {"k": "a"}\nfor x in T.values():\n    Claim(field=x)', ["a"]),
        ('T = {"k": "a"}\nU = {**T, "l": "b"}\nClaim(field=U[k])', ["a", "b"]),
        ('T = {"k": "a"}\nClaim(field=T.get(k, "b"))', ["a", "b"]),
        ('T = MappingProxyType({"k": "a"})\nClaim(field=T[k])', ["a"]),
        ('c = [Claim(field=x) for x in ("a", "b")]', ["a", "b"]),
        # Another loop's variable of the same name is another name.
        (
            'def f():\n    for x in ("a",):\n        Claim(field=x)\n'
            '    for x in ("b",):\n        g(x)',
            ["a"],
        ),
        ('for (x, _), y in ((("a", "b"), "c"),):\n    Claim(field=y)', ["c"]),
        ('def f():\n    x = "a"\n    Claim(field=x)', ["a"]),
        (
            'def f():\n    t = ["a"]\n    t.append("b")\n'
            "    for x in t:\n        Claim(field=x)",
            ["a", "b"],
        ),
        ('def key(n):\n    """Doc."""\n    return f"p.{n}"\nClaim(field=key("a"))',
         ["p.a"]),
        ('def key(n):\n    return n\nClaim(field=key(n="a"))', ["a"]),
        # Through a parameter, to each call, more than once.
        (
            'def f(x, y):\n    Claim(field=y)\ndef g(z):\n    f(1, z)\n'
            'g("a")\ng(z="b")\nf(1, y="c")',
            ["a", "b", "c"],
        ),
        ('def f(x):\n    Claim(field=f"p.{x}")\nf("a")', ["p.a"]),
        ('def f(x):\n    Claim(field=x)\n    f(x)\nf("a")', ["a"]),
        (
            "class C:\n    def f(self, x):\n        Claim(field=x)\n"
            '    def g(self):\n        self.f("a")',
            ["a"],
        ),
    ],
)  # fmt: skip
def test_a_field_name_followed_through_the_code(
    text: str, wanted: list[str], tmp_path: Path
) -> None:
    assert _fields(tmp_path, m=text) == (wanted, [])


@pytest.mark.parametrize(
    ("text", "place"),
    [
        ("Claim(field=name)", "name"),
        ("Claim(field=read())", "read()"),
        ("Claim(field=table[key])", "table[key]"),
        ("Claim(field=a.b)", "a.b"),
        ('Claim(field=f"{x}.a")', "<name>.a"),
        ("def f():\n    for x in table:\n        Claim(field=x)", "x"),
        ("for x, _ in (pair,):\n    Claim(field=x)", "x"),
        ("for x in {**table}:\n    Claim(field=x)", "x"),
        ("A = B\nB = A\nClaim(field=A)", "A"),
        ("def f(x):\n    y = 1\n    return x\nClaim(field=f('a'))", "f('a')"),
    ],
)
def test_a_name_known_only_at_run_time_is_a_place_not_read(
    text: str, place: str, tmp_path: Path
) -> None:
    assert _fields(tmp_path, m=text) == ([], [place])


def test_a_name_is_followed_through_an_import(tmp_path: Path) -> None:
    found = _fields(
        tmp_path,
        __init__="from .keys import A as B\n",
        keys='A = "a"\nC = "c"\ndef note(x):\n    Claim(field=x)\n',
        m="from p import B, keys\nfrom elsewhere import D\n"
        "from p.keys import note\nClaim(field=B)\nnote(keys.C)\nClaim(field=D)\n",
        # An inner function of the same name in another module is another.
        n='def f():\n    def note(x):\n        return x\n    note("other")\n',
        # Two modules that import each other's name give none.
        o="from p.q import Z\nClaim(field=Z)\n",
        q="from p.o import Z\n",
    )
    assert found == (["a", "c"], ["D", "Z"])


def test_a_field_is_listed_as_the_writers_name_it() -> None:
    read = {"authors": {"b"}, "author": {"a"}, "urls": {"a"}, "readme": {"a"}}
    found = nl.part("fields").Fields({**read, "license_name": {"c"}, "keywords": {"d"}})
    listed = [(name.name, name.where) for name in names.field_names(found)]
    assert sorted(listed) == [("author", ("a", "b")), ("license", ("c",))]


def test_a_dataset_field_is_listed_under_its_own_provenance_key() -> None:
    found = nl.part("fields").Fields({"creator": {"a"}})
    assert [name.name for name in names.field_names(found)] == ["originated_by"]


def test_the_words_a_function_returns(tmp_path: Path) -> None:
    text = 'def f(x):\n    if x:\n        return 1, "a" if x else ""\n    return None\n'
    nl.tree(tmp_path, {"p/m.py": text})
    modules = Modules(tmp_path)
    assert names.returned_words(modules, "p.m", "f") == {"a"}
    with pytest.raises(ValueError, match=r"p\.m: no function g"):
        names.returned_words(modules, "p.m", "g")


def test_a_statement_that_moved_stops_the_script(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    nl.tree(tmp_path, {"p/m.py": 'A = {"schema": 1}\n'})
    monkeypatch.setattr(names, "_CONFLICT_1", "p.m")
    monkeypatch.setattr(nl.part("exclusions"), "EXCLUDED", ())
    with pytest.raises(ValueError, match="conflict/1 is not found"):
        names.collect(tmp_path)


def test_every_kind_of_name_is_found_in_the_real_code() -> None:
    ledger = names.collect(nl.ROOT / "src")
    held: dict[str, set[str]] = {}
    for name in ledger.names:
        assert name.where, name
        assert name.name not in held.setdefault(name.kind, set()), name
        held[name.kind].add(name.name)
    kinds = nl.part("kinds")
    for vocabulary, words in cm.VOCABULARIES.items():
        kind = kinds.of_vocabulary(vocabulary)
        written = vocabulary not in names.NOT_WRITTEN
        assert held.pop(kind, set()) == (set(words) if written else set()), vocabulary
    assert held.pop("word-technique") | set(cm.STAND_IN_TECHNIQUES) == {
        technique.name for technique in cm.TECHNIQUES
    }
    assert held.pop("word-reason-class") == set(cm.REASON_CLASSES)
    assert set(held) == set(kinds.KINDS)
    # The maps whose prefix the reader spells itself.
    fields = held["field"]
    for prefix in ("extra_data.", "extra_list.", "hyperparameter."):
        assert any(name.startswith(prefix) for name in fields), prefix
    assert {"license", "property.<name>", "dataset.<name>"} <= held["field"]
    assert {"on", "off", "fixed"} <= held["setting-value"]
    assert {"specifier", "integer"} <= held["value-type"]
    assert "Resolution-<n>" in held["claim-key"]
    assert {"schema", "candidates"} <= held["record-key"]
    # A key that is a setting or a slot is listed once, as that.
    assert held["record-key"].isdisjoint(held["setting"] | held["slot"])
