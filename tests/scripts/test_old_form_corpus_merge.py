# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What today's merge does with old-form input, the probe corpus of
``tests/fixtures/old-forms/``.

Each probe below reaches a reader of an old form, so turning that reader off
fails it:

- the old comment prefix (inventory C2): ``test_merge_drops_not_measured``;
- the ``fields/1`` reader (V2) and the ``not_measured`` drop (C4):
  ``test_merge_drops_not_measured``, ``step-2a``;
- the flip of a ``fields/1`` statement to ``fields/2`` (V3):
  ``test_merge_of_two_forms``, ``flip``;
- the credential scan of a ``fields/1`` statement and its note map (V5):
  ``test_merge_says_the_credential``.

``test_project_build_with_an_old_fragment`` reaches none: it pins what a
project build does with an old-form fragment that names a model Pitloom named
from its file (C3, ``file_name_stem``), or has another value for a generated
property.

Not reached, for the removal of the old readers:

- **No release wrote what the ``fields/1`` readers read.** V1 to V5 read
  ``fields/1`` under the present schema host only; v0.25.2 wrote the old
  host. Only ``main`` between two releases wrote that form (``step-2a`` is
  one such commit). So a v0.25.2
  statement is read by none of them: it is kept as text (the credential
  check, which is no such reader, reads it).
- **C3's reading of an old entry is gone already.** An entry of today's form
  says no value was generated. The replacement of a generated value is driven
  by the base's claims, which a project build writes anew.
- **V4** (a ``fields/1`` statement moved to ``legacy`` when a merge writes
  out a hash): no merge of these files mixes the hashes it needs.
- **V3's comment half** (an old entry dropped because a claim of the ``/2``
  line states the same fact): no two of these files state one fact in both
  forms (``parameter_count`` differs), so turning it off fails nothing here.
- **``unification/1``** (M4): a merge reads no unification record.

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
from pitloom.core.credential_policy import CredentialPolicy
from tests._code_records import coded
from tests.scripts._old_form_corpus import (
    SECRET,
    corpus,
    forms,
    kinds,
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

#: What a merge of one file says. An old form draws no line today. The fake
#: credential is found in a comment line and in a statement under the present
#: schema host or the old one (release gate RG-C4).
_CODES: dict[str, set[str]] = {
    f"hand/credential-{name}.spdx3.json": {"credentials-unsafe/written"}
    for name in ("line", "note", "statement", "statement-step-2a")
}
# A merge of loom fragments writes a run record scoped to nothing, which a
# further merge says reaches none of its elements (today's merge output too).
_CODES["step-2/merged.spdx3.json"] = {"fragment-invalid/provenance"}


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


#: Two files with shared ids, the first in the first name: what is said, and
#: how many statements of each kind are left.
_TWO_FORMS: dict[str, tuple[list[str], set[str], dict[str, int]]] = {
    # Read as ``fields/1``: the ``fields/2`` statement takes its place.
    "flip": (
        ["step-2a/project", "step-2/project"],
        set(),
        {"conflict/1": 2, "fields/2": 6, "run/1": 2},
    ),
    # Read, and not replaced: ``parameter_count`` states another fact in the
    # two forms, so both statements stay.
    "flip-refused-model": (
        ["step-2/model", "step-2a/model"],
        set(),
        {
            "artifact-metadata/2": 1,
            "enrichment/1": 1,
            "fields/1": 1,
            "fields/2": 3,
            "run/1": 2,
        },
    ),
    # The old host is not read: two statements of one id, and both stay.
    "old-host-project": (
        ["step-2/project", "v0.25.2/project"],
        set(),
        {"conflict/1": 4, "fields/1": 6, "fields/2": 6, "run/1": 2},
    ),
    "old-host-model": (
        ["step-2/model", "v0.25.2/model"],
        set(),
        {
            "artifact-metadata/2": 2,
            "enrichment/1": 2,
            "fields/1": 3,
            "fields/2": 3,
            "run/1": 2,
        },
    ),
    # A ``loom.run()`` of another release has its own ids: both forms stay.
    "loom": (
        ["step-2/loom", "v0.25.2/loom"],
        set(),
        {"fields/1": 4, "fields/2": 4, "run/1": 1, "unification/2": 5},
    ),
}


@pytest.mark.parametrize("case", sorted(_TWO_FORMS))
def test_merge_of_two_forms(
    case: str,
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    capsys: pytest.CaptureFixture[str],
) -> None:
    names, codes, left = _TWO_FORMS[case]
    after = _merge(tmp_path, [f"{name}.spdx3.json" for name in names])

    assert _codes(_said(caplog, capsys)) == codes
    assert dict(kinds(after)) == left


def test_merge_keeps_a_comment_entry_once(tmp_path: Path) -> None:
    """The v0.25.2 model line loses the entries ``step-2`` writes alike;
    ``parameter_count``, which the two forms state differently, stays."""
    names = ["step-2/model.spdx3.json", "v0.25.2/model.spdx3.json"]
    after = _merge(tmp_path, names)

    gone = [set(lines(load(name))) - set(lines(after)) for name in names]
    assert [len(one) for one in gone] == [0, 1]
    said = [line for line in lines(after) if "parameter_count: " in line]
    assert [line.partition(": ")[0] for line in said] == [
        "Metadata provenance/2",
        "Metadata provenance",
    ]


@pytest.mark.parametrize(
    ("label", "annotation_read"), [("v0.25.2", False), ("step-2a", True)]
)
def test_merge_drops_not_measured(
    label: str,
    annotation_read: bool,
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """A run over the dataset hash limit, then one that measured: the
    ``not_measured`` entries go from the comment, and from the statement
    where it is read."""
    after = _merge(
        tmp_path,
        [f"{label}/data-capped.spdx3.json", f"{label}/data.spdx3.json"],
    )

    dropped = [
        text for code, text in _said(caplog, capsys) if "not-measured" in text and code
    ]
    assert len(dropped) == 2
    assert not any("not_measured" in line for line in lines(after))
    held = any("not_measured" in text for text in statements(after))
    assert held is not annotation_read


#: Each finding's place, by what follows the element's id.
_FOUND: dict[str, list[str]] = {
    "credential-line": ["/comment/download_location/source"],
    "credential-statement": ["/statement/fields/download_location/source"],
    "credential-statement-step-2a": ["/statement/fields/download_location/source"],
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
