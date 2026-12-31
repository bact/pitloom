# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for the ``--require-magika`` check of
``scripts/extract_wheel_sbom.py``: every content type told by magika.

See also: tests/scripts/test_extract_wheel_sbom.py (the script's other tests).
"""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from pitloom.assemble.spdx3._file_content_type import file_content_type
from pitloom.assemble.spdx3._provenance_encoders import fields_statement
from pitloom.core.claim import SourceRef
from pitloom.core.project import ProjectFile
from tests.scripts._wheel_sbom import (
    MAGIKA,
    SBOM_NAME,
    annotation_element,
    file_element,
    magika_sbom,
    sbom_bytes,
    write_wheel,
)


@pytest.fixture(name="module")
def module_fixture(load_script: Callable[[str], ModuleType]) -> ModuleType:
    return load_script("extract_wheel_sbom")


def _told(method: str) -> tuple[dict[str, str], str]:
    """The content type entry Pitloom writes for ``a.py`` whose type was told
    by *method* (an override: read from ``pyproject.toml``), as an
    Annotation's record and as a comment."""
    source = SourceRef(label="pyproject.toml", kind="config", location="t")
    file = ProjectFile(
        "a.py",
        "a.py",
        content_type="text/x-python",
        content_type_method=method,
        content_type_source=source,
    )
    found = file_content_type(file, "a.py", None)
    assert found is not None
    record = fields_statement("s", {"content_type": found[1]})["field"]
    comment = f"Metadata provenance/1: content_type: {found[1]}"
    return record["content_type"], comment


def test_magika_sbom_passes(module: ModuleType, tmp_path: Path) -> None:
    write_wheel(tmp_path / "dist", {SBOM_NAME: magika_sbom()})
    module.extract(tmp_path / "dist", tmp_path / "out", require_magika=True)


def test_magika_recorded_in_comment_passes(module: ModuleType, tmp_path: Path) -> None:
    element = file_element("a.py")
    element["comment"] = (
        "Metadata provenance/1: content_type: Source: a.py | "
        "Asserter: sbom-tool | Technique: content-type | Tool: magika 1.0.3"
    )
    write_wheel(tmp_path / "dist", {SBOM_NAME: sbom_bytes(element)})
    module.extract(tmp_path / "dist", tmp_path / "out", require_magika=True)


@pytest.mark.parametrize("form", ["annotation", "comment", "both"])
@pytest.mark.parametrize(
    ("method", "empty", "error"),
    [
        ("magika", False, None),
        ("extension_guess", True, None),
        ("extension_guess", False, "came from file-extension, not magika"),
        ("config_override", False, "came from asserter sbom-author, not magika"),
        ("config_override", True, "came from asserter sbom-author, not magika"),
    ],
)
def test_the_claims_pitloom_writes_are_read(  # pylint: disable=too-many-arguments
    module: ModuleType,
    tmp_path: Path,
    *,
    method: str,
    empty: bool,
    error: str | None,
    form: str,
) -> None:
    """The release gate and the writer agree: a change of the claim's words
    alone would fail every wheel build."""
    record, comment = _told(method)
    element = file_element("a.py", empty=empty)
    parts = [element]
    if form != "annotation":
        element["comment"] = f"Made here.\n{comment}; file_type: Source: a.py"
    if form != "comment":
        parts.append(annotation_element("a.py", record))
    write_wheel(tmp_path / "dist", {SBOM_NAME: sbom_bytes(*parts)})
    if error is None:
        module.extract(tmp_path / "dist", tmp_path / "out", require_magika=True)
        return
    with pytest.raises(module.ExtractError, match=error):
        module.extract(tmp_path / "dist", tmp_path / "out", require_magika=True)


@pytest.mark.parametrize(
    "statement",
    [None, "not json", "[]", '{"field": []}'],
    ids=["none", "text", "list", "no-map"],
)
def test_a_statement_with_no_content_type_entry_is_no_record(
    module: ModuleType, tmp_path: Path, statement: str | None
) -> None:
    annotation = {"type": "Annotation", "subject": "urn:x#a.py", "statement": statement}
    write_wheel(
        tmp_path / "dist", {SBOM_NAME: sbom_bytes(file_element("a.py"), annotation)}
    )
    with pytest.raises(module.ExtractError, match="came from no record, not magika"):
        module.extract(tmp_path / "dist", tmp_path / "out", require_magika=True)


_CLAIM = {"asserter": "sbom-tool", "technique": "content-type"}


@pytest.mark.parametrize(
    ("maps", "how"),
    [
        ({"field": "x"}, "unknown"),
        ({"field": {"source": "a.py"}}, "unknown"),
        ({"field": {"technique": "content-type"}}, "unknown"),
        ({"field": {**_CLAIM, "asserter": "ai-agent"}}, "asserter ai-agent"),
        ({"field": {"asserter": "sbom-tool"}}, "asserter sbom-tool"),
        (
            {"field": [_CLAIM, {**_CLAIM, "technique": "file-extension"}]},
            "file-extension",
        ),
        ({"field": [_CLAIM, "x"]}, "unknown"),
        ({"field": []}, "unknown"),
    ],
    ids=[
        "text",
        "no-how",
        "no-asserter",
        "agent",
        "no-technique",
        "list",
        "mixed",
        "empty",
    ],
)
def test_an_entry_that_is_not_magikas_fails_beside_one_that_is(
    module: ModuleType, tmp_path: Path, maps: dict[str, Any], how: str
) -> None:
    """Whatever the check cannot read is refused, never skipped."""
    statement = json.dumps({k: {"content_type": v} for k, v in maps.items()})
    annotation = {"type": "Annotation", "subject": "urn:x#a.py", "statement": statement}
    graph = sbom_bytes(
        file_element("a.py"), annotation_element("a.py", _CLAIM), annotation
    )
    write_wheel(tmp_path / "dist", {SBOM_NAME: graph})
    with pytest.raises(module.ExtractError, match=f"{how}.*, not magika"):
        module.extract(tmp_path / "dist", tmp_path / "out", require_magika=True)


def test_a_file_name_that_reads_like_an_entry_is_not_one(
    module: ModuleType, tmp_path: Path
) -> None:
    element = file_element("content_type: x.py")
    source = "Source: content_type: x.py | Asserter:"
    element["comment"] = (
        f"Metadata provenance/1: file_type: {source} originator; "
        f"content_type: {source} sbom-tool | Technique: content-type"
    )
    write_wheel(tmp_path / "dist", {SBOM_NAME: sbom_bytes(element)})
    module.extract(tmp_path / "dist", tmp_path / "out", require_magika=True)


def test_empty_file_may_use_extension(module: ModuleType, tmp_path: Path) -> None:
    """Magika cannot classify empty content, so the extension is used there."""
    sbom = sbom_bytes(
        file_element("a.py"),
        annotation_element("a.py", MAGIKA),
        file_element("__init__.py", empty=True),
        annotation_element(
            "__init__.py", {"asserter": "sbom-tool", "technique": "file-extension"}
        ),
    )
    write_wheel(tmp_path / "dist", {SBOM_NAME: sbom})
    module.extract(tmp_path / "dist", tmp_path / "out", require_magika=True)


@pytest.mark.parametrize(
    "bad",
    [
        {"asserter": "sbom-tool", "technique": "file-extension"},
        {"asserter": "sbom-author"},
        None,
    ],
    ids=["extension", "override", "no-record"],
)
def test_non_magika_file_fails(
    module: ModuleType, tmp_path: Path, bad: dict[str, str] | None
) -> None:
    sbom = sbom_bytes(
        file_element("a.py"),
        annotation_element("a.py", MAGIKA),
        file_element("b.py"),
        annotation_element("b.py", bad),
    )
    write_wheel(tmp_path / "dist", {SBOM_NAME: sbom})
    with pytest.raises(module.ExtractError, match=r"content type of b\.py"):
        module.extract(tmp_path / "dist", tmp_path / "out", require_magika=True)
    # Without the flag the same SBOM is extracted.
    module.extract(tmp_path / "dist", tmp_path / "out", require_magika=False)


@pytest.mark.parametrize(
    ("recorded", "pattern"),
    [
        (None, "no record"),
        ({"asserter": "sbom-author"}, "asserter sbom-author"),
    ],
    ids=["no-record", "override"],
)
def test_empty_file_exemption_is_only_for_extension(
    module: ModuleType,
    tmp_path: Path,
    recorded: dict[str, str] | None,
    pattern: str,
) -> None:
    sbom = sbom_bytes(
        file_element("a.py"),
        annotation_element("a.py", MAGIKA),
        file_element("__init__.py", empty=True),
        annotation_element("__init__.py", recorded),
    )
    write_wheel(tmp_path / "dist", {SBOM_NAME: sbom})
    with pytest.raises(module.ExtractError, match=pattern):
        module.extract(tmp_path / "dist", tmp_path / "out", require_magika=True)


@pytest.mark.parametrize("empty", [False, True], ids=["file", "empty-file"])
@pytest.mark.parametrize("comment_first", [True, False])
def test_every_recorded_method_must_be_magika(
    module: ModuleType, tmp_path: Path, comment_first: bool, empty: bool
) -> None:
    """A comment and an Annotation that disagree fail in either graph order,
    an empty file included (its exemption needs file-extension alone)."""
    element = file_element("a.py", empty=empty)
    element["comment"] = (
        "Metadata provenance/1: content_type: Source: a.py | "
        "Asserter: sbom-tool | Technique: file-extension"
    )
    parts = [element, annotation_element("a.py", MAGIKA)]
    if not comment_first:
        parts = [annotation_element("a.py", MAGIKA), element]
    write_wheel(tmp_path / "dist", {SBOM_NAME: sbom_bytes(*parts)})
    with pytest.raises(module.ExtractError, match="content-type, file-extension"):
        module.extract(tmp_path / "dist", tmp_path / "out", require_magika=True)


def test_no_content_types_fails(module: ModuleType, tmp_path: Path) -> None:
    sbom = sbom_bytes(file_element("dir", content_type=False))
    write_wheel(tmp_path / "dist", {SBOM_NAME: sbom})
    with pytest.raises(module.ExtractError, match="no file content types"):
        module.extract(tmp_path / "dist", tmp_path / "out", require_magika=True)


@pytest.mark.parametrize(
    ("kind", "empty", "passes"),
    [
        ("directory", False, True),
        ("file", True, True),
        ("file", False, False),
        (None, False, False),
    ],
    ids=["directory", "empty-file", "file", "no-kind"],
)
def test_only_a_directory_or_an_empty_file_may_have_no_content_type(
    module: ModuleType, tmp_path: Path, kind: str | None, empty: bool, passes: bool
) -> None:
    """Detection that failed on a file of an unknown extension records none."""
    untyped = file_element("b.qqq", content_type=False, empty=empty, kind=kind)
    sbom = sbom_bytes(file_element("a.py"), annotation_element("a.py", MAGIKA), untyped)
    write_wheel(tmp_path / "dist", {SBOM_NAME: sbom})
    if passes:
        module.extract(tmp_path / "dist", tmp_path / "out", require_magika=True)
        return
    with pytest.raises(module.ExtractError, match=r"no content type for b\.qqq"):
        module.extract(tmp_path / "dist", tmp_path / "out", require_magika=True)
