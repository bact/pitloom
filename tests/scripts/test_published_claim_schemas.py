# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What the user site publishes under ``docs/provenance/``: each schema
marker Pitloom writes, and each term, resolves at its address (release gate
RG-S1).

See also: ``scripts/claim_schemas/publish.py`` and
``tests/scripts/test_generate_claim_schemas.py``.
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import ast
import json
import re
from pathlib import Path

import pytest
import yaml

from pitloom.core import claim as cm
from scripts.claim_schemas.publish import UNWRITTEN_MARK
from scripts.claim_schemas.terms import UNWRITTEN, vocabularies
from tests._docs_scan import REPO_ROOT
from tests.scripts import _claim_schemas as cs
from tests.test_docs_links import _anchors

pytestmark = pytest.mark.platform  # paths and line ends

gen = cs.gen
_DOCS = REPO_ROOT / "docs"
_FILES: dict[str, bytes] = gen.published_files()

#: Markers the code holds and the site does not publish, each with why.
#: Both go with the old forms (step 9, slice 14); a name gone from the code
#: fails here until it is taken off.
_NOT_PUBLISHED = {
    "fields/1": "read only, never written",
    "conflict/1": "written for the few conflicts no typed record holds",
}


def _is_base(node: ast.AST) -> bool:
    """Whether *node* is ``SCHEMA_BASE`` or ``<module>.SCHEMA_BASE``."""
    match node:
        case ast.Name(id="SCHEMA_BASE") | ast.Attribute(attr="SCHEMA_BASE"):
            return True
    return False


def _marker_of(node: ast.AST) -> str | None:
    """The ``kind/version`` of ``SCHEMA_BASE + "..."`` or
    ``f"{SCHEMA_BASE}..."``."""
    match node:
        case ast.BinOp(
            left=base, op=ast.Add(), right=ast.Constant(value=str() as tail)
        ):
            pass
        case ast.JoinedStr(
            values=[
                ast.FormattedValue(value=base),
                ast.Constant(value=str() as tail),
            ]
        ):
            pass
        case _:
            return None
    if _is_base(base) and re.fullmatch(r"[a-z-]+/[0-9]+", tail):
        return tail
    return None


def _markers_of_the_code() -> set[str]:
    """Every ``SCHEMA_BASE + "kind/version"`` of the source."""
    return {
        marker
        for path in (REPO_ROOT / "src" / "pitloom").rglob("*.py")
        for node in ast.walk(ast.parse(path.read_bytes()))
        if (marker := _marker_of(node)) is not None
    }


def _published_markers() -> set[str]:
    return {
        name.removesuffix("/schema.json")
        for name in _FILES
        if name.endswith("/schema.json")
    }


def _site_url() -> str:
    # The nav and the plugins hold only plain YAML.
    config = yaml.safe_load((REPO_ROOT / "mkdocs.yml").read_text(encoding="utf-8"))
    url: str = config["site_url"]
    return url


def test_the_published_files_are_the_generated_ones() -> None:
    assert gen.run(gen.PUBLISHED, check=True, files=_FILES) == 0


@pytest.mark.parametrize(
    "written",
    [
        'SCHEMA_BASE + "x/1"',
        'cm.SCHEMA_BASE + "x/1"',
        'f"{SCHEMA_BASE}x/1"',
        'f"{cm.SCHEMA_BASE}x/1"',
    ],
    ids=["name", "attribute", "f-string", "f-string-attribute"],
)
def test_a_marker_is_found_however_it_is_written(written: str) -> None:
    found = [_marker_of(node) for node in ast.walk(ast.parse(written))]
    assert [marker for marker in found if marker] == ["x/1"]


def test_every_marker_of_the_code_is_published_or_excepted() -> None:
    published = _published_markers()
    assert published.isdisjoint(_NOT_PUBLISHED)
    assert published | set(_NOT_PUBLISHED) == _markers_of_the_code()


def test_a_marker_has_a_page_and_its_schema_at_its_address() -> None:
    """``<site>/provenance/fields/2`` is the page of
    ``docs/provenance/fields/2/index.md``, and the schema's ``$id`` is the
    ``schema.json`` beside it."""
    base = _site_url() + "provenance/"
    assert cm.SCHEMA_BASE == base
    markers = _published_markers()
    assert len(markers) >= 6
    for short in markers:
        folder = _DOCS / "provenance" / short
        schema = json.loads((folder / "schema.json").read_bytes())
        assert schema["$id"] == f"{base}{short}/schema.json"
        assert schema["properties"]["schema"]["const"] == base + short
        assert base + short in (folder / "index.md").read_text(encoding="utf-8")


def test_every_term_has_a_page_at_its_address() -> None:
    words = {word for words in cm.VOCABULARIES.values() for word in words}
    words |= {technique.name for technique in cm.TECHNIQUES}
    words |= set(cm.REASON_CLASSES)
    pages = {path.stem for path in (_DOCS / "provenance" / "terms").glob("*.md")}
    assert pages == words | {"index"}


def test_a_page_links_only_to_pages_of_the_site() -> None:
    """Never into ``working-docs/``, and nowhere that is not there, nor to
    an anchor no heading has (``mkdocs build --strict`` does not check the
    anchors of a page outside the nav)."""
    links = 0
    for name, data in _FILES.items():
        if not name.endswith(".md"):
            continue
        source = _DOCS / "provenance" / name
        for target in re.findall(r"\]\(([^)\s]+)\)", data.decode("ascii")):
            path, _, anchor = target.partition("#")
            resolved = Path(source.parent / path).resolve()
            assert resolved.is_relative_to(_DOCS), (name, target)
            assert resolved.is_file(), (name, target)
            assert not anchor or anchor in _anchors(resolved), (name, target)
            links += 1
    assert links > 500


@pytest.mark.parametrize(
    ("module", "name", "said"),
    [
        ("publish", "_EXPLAINED", "no user page is named"),
        ("publish", "_ABOUT", "no definition or no subject"),
        ("terms", "DEFINITIONS", "no definition or no subject"),
    ],
    ids=["explained", "about", "definitions"],
)
def test_the_site_is_not_written_with_a_text_missing(
    module: str, name: str, said: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(cs.part(module), name, {})
    with pytest.raises(ValueError, match=said):
        gen.published_files()


def test_a_term_pitloom_does_not_write_says_so_on_its_page() -> None:
    """The mark is that of the page of all terms, which holds the same words
    for the vocabularies it lists, and on no other term."""
    pages = (_DOCS / "provenance" / "terms").glob("*.md")
    marked = {p.stem for p in pages if UNWRITTEN_MARK in p.read_text(encoding="utf-8")}
    assert marked == set().union(*UNWRITTEN.values())
    for vocabulary, words in UNWRITTEN.items():
        known = {
            t.name for v in vocabularies() if v.name == vocabulary for t in v.terms
        }
        assert words <= known, vocabulary
    text = (_DOCS / "metadata-provenance-terms.md").read_text(encoding="utf-8")
    said = re.compile(r"\b(Not written by Pitloom|Never written|Not recorded)\b")
    rows = {row.split("`")[1] for row in text.splitlines() if said.search(row)}
    listed = set(re.findall(r"^\| `([a-z-]+)`", text, re.M))
    assert rows - set(cm.KEY_ORDER) == marked & listed


def test_no_code_uses_the_constant_of_an_unwritten_word() -> None:
    """Whoever adds a writer takes the word off the list. The words
    of the other vocabularies have readers or an uncalled helper."""
    looked_at = ("change-kind", "selection-rule", "stand-in-technique", "technique")
    words = set().union(*(UNWRITTEN[vocabulary] for vocabulary in looked_at))
    claim = _DOCS.parent / "src/pitloom/core/claim"
    names = {
        name
        for path in claim.glob("*.py")
        for name, word in re.findall(
            r'^([A-Z_]+): Final = "([a-z-]+)"$', path.read_text(encoding="utf-8"), re.M
        )
        if word in words
    }
    assert len(names) == len(words)
    used = re.compile(rf"\b({'|'.join(sorted(names))})\b")
    for path in (claim.parents[1]).rglob("*.py"):
        if path.parent != claim:
            assert not used.search(path.read_text(encoding="utf-8")), path
