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
from tests._docs_scan import REPO_ROOT
from tests.scripts import _claim_schemas as cs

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


def _markers_of_the_code() -> set[str]:
    """Every ``SCHEMA_BASE + "kind/version"`` of the source."""
    found: set[str] = set()
    for path in (REPO_ROOT / "src" / "pitloom").rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_bytes())):
            if (
                isinstance(node, ast.BinOp)
                and isinstance(node.left, ast.Name)
                and node.left.id == "SCHEMA_BASE"
                and isinstance(node.right, ast.Constant)
                and isinstance(node.right.value, str)
                and re.fullmatch(r"[a-z-]+/[0-9]+", node.right.value)
            ):
                found.add(node.right.value)
    return found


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
    """Never into ``working-docs/``, and nowhere that is not there
    (``mkdocs build --strict`` does not check a page outside the nav
    against its anchors)."""
    links = 0
    for name, data in _FILES.items():
        if not name.endswith(".md"):
            continue
        source = _DOCS / "provenance" / name
        for target in re.findall(r"\]\(([^)\s]+)\)", data.decode("ascii")):
            path, _, _anchor = target.partition("#")
            resolved = Path(source.parent / path).resolve()
            assert resolved.is_relative_to(_DOCS), (name, target)
            assert resolved.is_file(), (name, target)
            links += 1
    assert links > 500
