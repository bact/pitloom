# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What a merge does with old-form input, the probe corpus of
``tests/fixtures/old-forms/``: it reads no entry of an old form. Each
statement and each comment line of one stays as written, and drives nothing.
The credential check alone reads them (``test_merge_says_the_credential``).

``test_project_build_with_an_old_fragment`` pins what a project build does
with an old-form fragment that names a model Pitloom named from its file, or
has another value for a generated property: the claims of the project drive
it, not the fragment's entries.

See also: tests/scripts/test_old_form_corpus.py.
"""

from __future__ import annotations

import hashlib
import json
import shutil
from collections import Counter
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble import generate_merged_sbom, generate_project_sbom
from pitloom.assemble.spdx3._provenance_comment import CLAIM_COMMENT_PREFIX
from pitloom.core import claim as cm
from pitloom.core.credential_policy import CredentialPolicy
from pitloom.core.invocation import caller_claim
from tests._code_records import coded
from tests.scripts._old_form_corpus import (
    SECRET,
    corpus,
    forms,
    lines,
    load,
    statements,
)

pytestmark = pytest.mark.platform

_MANIFEST = json.loads((corpus.CORPUS / corpus.MANIFEST).read_bytes())
_FILES = sorted(_MANIFEST["files"])
_AIMODELS = corpus.CORPUS.parent / "aimodels"
#: What a merge adds to every document: its own run record.
_ADDED = {"new-host", "run/1"}

#: What a merge of one file says. An old form draws no line. The fake credential
#: is found in a comment line and in a statement (release gate RG-C4).
_CODES: dict[str, set[str]] = {
    f"hand/credential-{name}.spdx3.json": {"credentials-unsafe/written"}
    for name in ("line", "note", "statement")
}


@pytest.fixture(autouse=True)
def _pinned_time(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SOURCE_DATE_EPOCH", corpus.EPOCH)


def _merge(
    tmp_path: Path, paths: list[str], credentials: CredentialPolicy | None = None
) -> dict[str, Any]:
    """The merge of the corpus files *paths*, the first one first."""
    folder = tmp_path / "fragments"
    folder.mkdir()
    for index, path in enumerate(paths):
        shutil.copyfile(corpus.CORPUS / path, folder / f"{index}.spdx3.json")
    doc: dict[str, Any] = json.loads(
        generate_merged_sbom(folder, credentials=credentials)
    )
    return doc


def _said(
    caplog: pytest.LogCaptureFixture, capsys: pytest.CaptureFixture[str]
) -> list[tuple[str | None, str]]:
    """The coded lines said; none, on any stream, shows the secret."""
    out, err = capsys.readouterr()
    found = coded(caplog)
    assert SECRET not in out + err + "".join(text for _, text in found)
    return found


def _codes(said: list[tuple[str | None, str]]) -> set[str | None]:
    return {code for code, _ in said}


@pytest.mark.parametrize("path", _FILES)
def test_merge_of_one_file(
    path: str,
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    capsys: pytest.CaptureFixture[str],
) -> None:
    before = load(path)
    after = _merge(tmp_path, [path])

    assert _codes(_said(caplog, capsys)) == _CODES.get(path, set())
    # Every statement and provenance line stays as it was.
    assert not Counter(statements(before)) - Counter(statements(after))
    assert not Counter(lines(before)) - Counter(lines(after))
    assert forms(after) == forms(before) | _ADDED


def _today(path: str) -> dict[str, Any]:
    """The corpus document *path* with the provenance of each element in
    today's forms, one claim, under the ids it has."""
    doc = load(path)
    claim = caller_claim("name", "my words")
    line = f"{CLAIM_COMMENT_PREFIX}name: {cm.claim_string(claim)}"
    record = {"name": cm.claim_record(claim)}
    new = {"field": record, "kind": cm.FIELDS_KIND, "schema": cm.FIELDS_SCHEMA}
    for element in doc["@graph"]:
        if element.get("comment", "").startswith("Metadata provenance: "):
            element["comment"] = line
        if '"kind":"fields"' in element.get("statement", ""):
            element["statement"] = json.dumps(new, sort_keys=True)
    return doc


@pytest.mark.parametrize("name", ["loom", "model", "project"])
@pytest.mark.parametrize("old_first", [True, False])
def test_merge_beside_todays_form(
    name: str,
    old_first: bool,
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Two statements of one id, one in each form: both stay, and so does each
    comment line."""
    path = f"v0.25.2/{name}.spdx3.json"
    old, new = load(path), _today(path)
    assert statements(old) != statements(new)
    folder = tmp_path / "fragments"
    folder.mkdir()
    for index, doc in enumerate((old, new) if old_first else (new, old)):
        (folder / f"{index}.spdx3.json").write_bytes(json.dumps(doc).encode())
    after = json.loads(generate_merged_sbom(folder))

    assert _codes(_said(caplog, capsys)) == set()
    for read in (statements, lines):
        assert set(read(old)) | set(read(new)) <= set(read(after))


def test_merge_keeps_not_measured(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """A run over the dataset hash limit, then one that measured: the old
    ``not_measured`` entries stay beside the value, and no line says they went."""
    after = _merge(
        tmp_path,
        ["v0.25.2/data-capped.spdx3.json", "v0.25.2/data.spdx3.json"],
    )

    assert not any("not-measured" in text for _, text in _said(caplog, capsys))
    assert any("not_measured" in line for line in lines(after))
    assert any("not_measured" in text for text in statements(after))


#: Each finding's place, by what follows the element's id.
_FOUND: dict[str, list[str]] = {
    "credential-line": ["/comment/download_location/source"],
    "credential-statement": ["/statement/fields/download_location/source"],
    "credential-note": [
        "/statement/fields/declared_constraint/note",
    ],
}


@pytest.mark.parametrize("name", sorted(_FOUND))
def test_merge_says_the_credential(
    name: str,
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Where each is found, and the value found: of a note, the one
    requirement that holds it."""
    _merge(tmp_path, [f"hand/{name}.spdx3.json"])

    said = [text for _, text in _said(caplog, capsys)]
    assert len(said) == len(_FOUND[name])
    for text, place in zip(said, _FOUND[name], strict=True):
        assert place in text


@pytest.mark.parametrize("old_first", [True, False])
@pytest.mark.parametrize(
    "beside",
    [
        "A user note",
        "Metadata provenance: package: Source: train.py",
        CLAIM_COMMENT_PREFIX + "name: Source: a.md | Kind: card",
    ],
    ids=["note", "old-line", "line-of-today"],
)
def test_an_old_line_stays_a_line_beside_another_comment(
    beside: str,
    old_first: bool,
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """The merge of two comments glues nothing to it, so what the credential
    check says of it is what it says of the file alone."""
    old = load("hand/credential-line.spdx3.json")
    other = load("hand/credential-line.spdx3.json")
    (model,) = (e for e in other["@graph"] if e["type"] == "ai_AIPackage")
    model["comment"] = beside
    said, after = [], old
    for number, docs in enumerate(([old], [old, other] if old_first else [other, old])):
        folder = tmp_path / str(number)
        folder.mkdir()
        for index, doc in enumerate(docs):
            (folder / f"{index}.spdx3.json").write_bytes(json.dumps(doc).encode())
        after = json.loads(generate_merged_sbom(folder))
        said.append(_said(caplog, capsys))
        caplog.clear()
    assert said[0] == said[1] != []
    assert len(said[0]) == 1
    (model,) = (e for e in after["@graph"] if e["type"] == "ai_AIPackage")
    assert beside in model["comment"].split("\n")


def test_credential_note_is_read_as_one_requirement(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """The fingerprint is of the one requirement, not of the joined note."""
    one = "idna @ https://user:not-a-secret@example.org/idna.tar.gz"
    accepted = hashlib.sha256(one.encode()).hexdigest()[:16]
    _merge(
        tmp_path,
        ["hand/credential-note.spdx3.json"],
        CredentialPolicy(refuse=True, accepted=frozenset({f"sha256:{accepted}"})),
    )

    assert _codes(_said(caplog, capsys)) == {"credentials-unsafe/accepted"}


@pytest.mark.parametrize("name", sorted(_FOUND))
def test_merge_that_refuses_credentials(
    name: str,
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    capsys: pytest.CaptureFixture[str],
) -> None:
    error = ""
    try:
        _merge(tmp_path, [f"hand/{name}.spdx3.json"], CredentialPolicy(refuse=True))
    except ValueError as exc:
        error = str(exc)

    refused = bool(_FOUND[name])
    assert bool(error) is refused
    assert SECRET not in error
    expected = {"credentials-unsafe/refused"} if refused else set()
    assert _codes(_said(caplog, capsys)) == expected


def _project(root: Path, model: Path, fragment: str) -> dict[str, Any]:
    """The SBOM of a project holding *model*, built with *fragment* merged."""
    package = root / "pk"
    package.mkdir()
    (package / "__init__.py").write_bytes(b"")
    name = "model.safetensors" if model.suffix == ".safetensors" else model.name
    shutil.copyfile(model, package / name)
    shutil.copyfile(corpus.CORPUS / fragment, root / "fragment.spdx3.json")
    (root / "pyproject.toml").write_bytes(
        b'[build-system]\nrequires = ["hatchling"]\n'
        b'build-backend = "hatchling.build"\n'
        b'[project]\nname = "pk"\nversion = "1.0"\n'
        b'[tool.hatch.build.targets.wheel]\npackages = ["pk"]\n'
        b'[tool.pitloom.fragment]\nfiles = ["fragment.spdx3.json"]\n'
    )
    doc: dict[str, Any] = json.loads(generate_project_sbom(root, offline=True))
    return doc


@pytest.mark.parametrize(
    ("model", "fragment", "prop", "value"),
    [
        (
            "safetensors/phi-tiny-random.safetensors",
            "v0.25.2/data.spdx3.json",
            "name",
            "probe-model",
        ),
        (
            "fasttext/sentimentdemo.bin",
            "hand/other-domain.spdx3.json",
            "ai_domain",
            ["sentiment analysis"],
        ),
    ],
    ids=["file-name-stem", "generated-domain"],
)
def test_project_build_with_an_old_fragment(
    model: str,
    fragment: str,
    prop: str,
    value: object,
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    if not (_AIMODELS / model).is_file():
        pytest.skip("the model fixtures are not on disk (source distribution)")
    if model.startswith("fasttext/"):
        pytest.importorskip("fasttext")
    doc = _project(tmp_path, _AIMODELS / model, fragment)

    (package,) = (e for e in doc["@graph"] if e["type"] == "ai_AIPackage")
    assert package[prop] == value
    assert any(
        code == "generated-value-conflict" and prop in text
        for code, text in coded(caplog)
    )
    # The fragment's old-form line stays on the model or the dataset.
    assert any(line.startswith("Metadata provenance: ") for line in lines(doc))
