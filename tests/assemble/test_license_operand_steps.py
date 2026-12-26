# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What a licence claim says of each operand of the value as written: its
``Resolution-<n>`` and ``Expansion-<n>``, and an SBOM that says it of the
whole expression.

See also: test_license_claims_made.py (what changed a value as a whole) and
tests/core/claim/test_string_parse.py (the numbers as text and JSON).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble import generate_project_sbom
from pitloom.core import claim as cm
from pitloom.core.provenance import ProvenanceConfig
from tests._root_licence import APACHE_TEXT, Sources, graph_of_sbom, write_project

from ._licence_claims_shared import claim_of, entry_of, licence
from .embed_surfaces_shared import run_cli

# SBOMs in files.
pytestmark = [pytest.mark.platform, pytest.mark.usefixtures("licenseid_db_path")]

_APACHE = "Apache2 -> Apache-2.0 (separator, version_spelling)"
_BSD = "BSD-3 -> BSD-3-Clause (alias_name)"
_SMLNJ = "StandardML-NJ -> SMLNJ (deprecated_equal_successor)"
_TROVE = "GNU General Public License v3 or later (GPLv3+)"
_TWICE = "MIT License (MIT)"
_OSI = "License :: OSI Approved :: MIT License"
_QUOTED = "unquote, separator, version_spelling)"
_WITH = " WITH Classpath-exception-2.0"
_PLUS = "plus_to_or_later"


@pytest.mark.parametrize(
    ("written", "resolution", "expansion"),
    [
        ("Apache2 OR MIT", {1: _APACHE}, {}),
        ("MIT OR Apache2", {2: _APACHE}, {}),
        # The worked cases of the design.
        ("MIT", {}, {}),
        ("GPL-2.0+", {}, {1: f"GPL-2.0+ -> GPL-2.0-or-later ({_PLUS})"}),
        (
            "Apache2 OR gpl-2.0+",
            {1: _APACHE},
            {2: f"gpl-2.0+ -> GPL-2.0-or-later ({_PLUS})"},
        ),
        ("MIT OR Apache-2.0", {}, {}),
        ("StandardML-NJ", {1: _SMLNJ}, {}),
        (_TROVE, {1: f"{_TROVE} -> GPL-3.0-or-later (trove_name)"}, {}),
        ("BSD-3", {1: _BSD}, {}),
        ("Apache2 OR Foo", {}, {}),
        ("MIT OR", {}, {}),
        # Decided and expanded: one number, in both keys.
        (
            "MIT OR GPLv2+",
            {2: "GPLv2+ -> GPL-2.0-or-later (separator, version_spelling)"},
            {2: f"GPLv2+ -> GPL-2.0-or-later ({_PLUS})"},
        ),
        ("Apache2 AND Apache2", {1: _APACHE, 2: _APACHE}, {}),
        ("(Apache2 OR MIT) AND BSD-3", {1: _APACHE, 3: _BSD}, {}),
        ("(Apache2)", {1: _APACHE}, {}),
        (
            f"GPLv2+{_WITH}",
            {
                1: f"GPLv2+{_WITH} -> GPL-2.0-or-later{_WITH}"
                " (separator, version_spelling)"
            },
            {1: f"GPLv2+{_WITH} -> GPL-2.0-or-later{_WITH} ({_PLUS})"},
        ),
        ("LicenseRef-own OR Apache2", {2: _APACHE}, {}),
        # Words left out are a step beside the one that decided; case is none.
        (_TWICE, {1: f"{_TWICE} -> MIT (trailing_name, listed_name)"}, {}),
        (_OSI, {1: f"{_OSI} -> MIT (trove_path, listed_name)"}, {}),
        ("mit OR 'Apache2'", {2: "'Apache2' -> Apache-2.0 (" + _QUOTED}, {}),
        # Left-out words alone are a step; case, order and brackets are not.
        ("mit (MIT)", {1: "mit (MIT) -> MIT (trailing_name)"}, {}),
        ("mit OR (ISC)", {}, {}),
        # What was decided is the sign between the operands, not an operand.
        ("MIT/MIT", {}, {}),
        (
            "GPL-2.0 OR GPLv3",
            {2: "GPLv3 -> GPL-3.0 (separator, version_spelling)"},
            {},
        ),
        # Past nine, where the order of the JSON keys is not that of the text.
        (" OR ".join(["MIT"] * 8 + ["Apache2", "BSD-3"]), {9: _APACHE, 10: _BSD}, {}),
    ],
    ids=[
        "first",
        "second",
        "listed",
        "plus",
        "form-and-plus",
        "reordered",
        "renamed",
        "classifier",
        "alias",
        "unread",
        "malformed",
        "decided-and-expanded",
        "twice",
        "brackets",
        "one-in-brackets",
        "with",
        "custom",
        "name-twice",
        "trove-path",
        "quoted",
        "words-alone",
        "form-alone",
        "slash",
        "deprecated",
        "tenth",
    ],
)
def test_each_operand_has_the_steps_of_its_place(
    written: str, resolution: dict[int, str], expansion: dict[int, str]
) -> None:
    (claim,) = entry_of(licence(written, claim_of("p")))
    assert (dict(claim.resolutions), dict(claim.expansions)) == (resolution, expansion)
    assert not cm.claim_problems(claim)
    # Each entry stands under its own number in the text.
    segments = cm.claim_string(claim).split(" | ")
    for stem, entries in (("Resolution", resolution), ("Expansion", expansion)):
        assert [one for one in segments if one.startswith(f"{stem}-")] == [
            f"{stem}-{n}: {entry}" for n, entry in entries.items()
        ]
        # And in the JSON, which has the key only when it has a step.
        assert cm.claim_record(claim).get(stem.lower(), {}) == {
            str(n): entry for n, entry in entries.items()
        }


@pytest.mark.parametrize(
    ("written", "change"),
    [
        ("GPL-2.0/MIT", ("respelled",)),
        ("MIT/GPL-2.0", ("respelled",)),
        ("GPL-2.0/LGPL-2.1", ("respelled",)),
        ("MIT/GPL-2.0-only", ("respelled",)),
        ("GPL-2.0+/MIT", ("respelled", "expanded")),
        ("MIT OR GPL-2.0", ("form",)),
        ("gpl-2.0", ("form",)),
    ],
)
def test_a_sign_read_as_or_is_a_respelling(
    written: str, change: tuple[str, ...]
) -> None:
    """Also beside a deprecated id, whose category is that of the whole; a
    change of form has no ``written``."""
    (claim,) = entry_of(licence(written, claim_of("p")))
    assert claim.change is not None
    assert claim.change.kinds == change
    assert claim.change.written == (None if change == ("form",) else written)
    assert claim.resolutions == ()


@pytest.mark.parametrize(
    ("written", "change"),
    [
        ("MIT (MIT License)", (("respelled",), "MIT (MIT License)")),
        ("ISC OR MIT (MIT License)", None),
        ("GPL-2.0+ (GPLv2+)", (("respelled", "expanded"), "GPL-2.0+ (GPLv2+)")),
        # Nothing is lost of these: the value is as it was written.
        ("mit", (("form",), None)),
        ("(MIT)", (("form",), None)),
        ("MIT OR ISC", (("form",), None)),
        ("MIT OR MIT", (("form",), None)),
    ],
    ids=["name", "no-operand", "expanded", "case", "brackets", "order", "repeated"],
)
def test_a_value_that_lost_words_is_kept_as_written(
    written: str, change: tuple[tuple[str, ...], str | None] | None
) -> None:
    (claim,) = entry_of(licence(written, claim_of("p")))
    assert not cm.claim_problems(claim)
    found = claim.change and (claim.change.kinds, claim.change.written)
    assert found == change


def test_a_candidate_of_a_conflict_has_the_steps_of_the_claim(tmp_path: Path) -> None:
    table = (
        'license = {text = "MIT OR GPLv2+"}\n'
        'classifiers = ["License :: OSI Approved :: BSD License"]\n'
    )
    root = write_project(tmp_path / "p", Sources(table, files={"LICENSE": APACHE_TEXT}))
    config = ProvenanceConfig(format="annotation", detail="full")
    graph = graph_of_sbom(generate_project_sbom(root, offline=True, provenance=config))
    (record,) = [
        json.loads(one["statement"])
        for one in graph
        if one["type"] == "Annotation" and '"candidate"' in one["statement"]
    ]
    (stated,) = [one for one in record["candidate"] if "resolution" in one]
    (claim,) = [one for element in graph for one in _claims(element)][:1]
    keys = ("written", "change", "resolution", "expansion", "tool")
    assert {key: stated[key] for key in keys} == {key: claim[key] for key in keys}
    spelt = "GPLv2+ -> GPL-2.0-or-later"
    assert stated["resolution"] == {"2": f"{spelt} (separator, version_spelling)"}
    assert stated["expansion"] == {"2": f"{spelt} ({_PLUS})"}


def _claims(element: dict[str, Any]) -> list[dict[str, Any]]:
    """The licence claims of *element*, an Annotation of a package."""
    if element["type"] != "Annotation" or "resolution" not in element["statement"]:
        return []
    statement = json.loads(element["statement"])
    if statement["kind"] != "fields":
        return []
    held = statement["field"]["license"]
    return held if isinstance(held, list) else [held]


def test_an_sbom_that_says_the_steps_of_the_whole_value_still_merges(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capfd: pytest.CaptureFixture[str],
) -> None:
    """The form before the steps of each operand: kept as it is, beside the
    other, with no message."""
    whole = "MIT OR Apache2 -> Apache-2.0 OR MIT (separator, version_spelling, reorder)"
    folder = tmp_path / "in"
    folder.mkdir()
    for name in ("new", "old"):
        root = write_project(
            tmp_path / name, Sources('license = {text = "MIT OR Apache2"}\n')
        )
        config = ProvenanceConfig(format="both", detail="full")
        text = generate_project_sbom(root, offline=True, provenance=config)
        assert f"Resolution-2: {_APACHE}" in text and "Resolution-1" not in text
        if name == "old":
            text = text.replace(f"Resolution-2: {_APACHE}", f"Resolution-1: {whole}")
            text = text.replace(
                json.dumps(json.dumps({"2": _APACHE}, separators=(",", ":")))[1:-1],
                json.dumps(json.dumps({"1": whole}))[1:-1],
            )
            assert _APACHE not in text and text.count(whole) == 2
        (folder / f"{name}.json").write_text(text, encoding="utf-8")
    capfd.readouterr()
    out = tmp_path / "merged.json"
    run_cli(["merge", str(folder), "-o", str(out)], monkeypatch)
    assert "claim" not in capfd.readouterr().err
    held = [
        claim["resolution"]
        for element in graph_of_sbom(out.read_text(encoding="utf-8"))
        for claim in _claims(element)
        if "resolution" in claim
    ]
    assert sorted(held, key=min) == [{"1": whole}, {"2": _APACHE}]
