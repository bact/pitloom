# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The probe corpus of old-form input: the files are as their manifest says,
and what today's ``loom merge`` says of each and keeps of it.

A change to a reader of the old forms shows here as a difference. No old
release is needed; ``python -m scripts.old_form_corpus --check`` (which needs
both refs) says whether the files are as generated.

See also: ``scripts/old_form_corpus.py``,
``tests/fixtures/old-forms/README.md``.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import re
import shutil
from collections import Counter
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble import generate_merged_sbom
from pitloom.core.credential_policy import CredentialPolicy
from tests._code_records import coded

pytestmark = pytest.mark.platform

# ``scripts/`` is no package: loaded by path, here, as the test ids need it.
_SPEC = importlib.util.spec_from_file_location(
    "old_form_corpus",
    Path(__file__).resolve().parents[2] / "scripts" / "old_form_corpus.py",
)
assert _SPEC is not None and _SPEC.loader is not None
corpus = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(corpus)

_MANIFEST = json.loads((corpus.CORPUS / corpus.MANIFEST).read_bytes())
_FILES: dict[str, dict[str, Any]] = _MANIFEST["files"]
_OLD_HOST = "https://pitloom.dev/provenance/"
_NEW_HOST = "https://bact.github.io/pitloom/provenance/"
_SECRET = "not-a-secret"
#: What a merge adds to every document: its own run record.
_ADDED = {"new-host", "run/1"}


def _statements(doc: dict[str, Any]) -> list[str]:
    return [e["statement"] for e in doc["@graph"] if e["type"] == "Annotation"]


def _lines(doc: dict[str, Any]) -> list[str]:
    return [
        line
        for e in doc["@graph"]
        for line in e.get("comment", "").split("\n")
        if line.startswith("Metadata provenance")
    ]


def _kinds(doc: dict[str, Any]) -> Counter[str]:
    """How many statements of each schema *doc* holds, ``fields/1`` etc."""
    return Counter(
        json.loads(s)["schema"].split("/provenance/")[1] for s in _statements(doc)
    )


def _forms(doc: dict[str, Any]) -> set[str]:
    """The forms of provenance *doc* holds."""
    lines = _lines(doc)
    forms = set(_kinds(doc))
    for statement in map(json.loads, _statements(doc)):
        schema = statement["schema"]
        forms |= {"old-host"} if schema.startswith(_OLD_HOST) else set()
        forms |= {"new-host"} if schema.startswith(_NEW_HOST) else set()
        if schema == _NEW_HOST + "fields/2":
            forms |= {"legacy-map"} if statement.get("legacy") else set()
            forms |= {"typed-claim"} if statement.get("field") else set()
    if any(line.startswith("Metadata provenance: ") for line in lines):
        forms.add("comment-line")
    if any(line.startswith("Metadata provenance/2: ") for line in lines):
        forms.add("comment-line/2")
    if any("inspect_caller" in text for text in lines):
        forms.add("caller-entry")
    if any(_SECRET in text for text in lines):
        forms.add("credential-in-line")
    if any(_SECRET in text for text in _statements(doc)):
        forms.add("credential-in-statement")
    return forms


def _load(path: str) -> dict[str, Any]:
    doc: dict[str, Any] = json.loads((corpus.CORPUS / path).read_bytes())
    return doc


def test_manifest_matches_the_files() -> None:
    held = {p.relative_to(corpus.CORPUS).as_posix() for p in _json_files()}
    assert held == set(_FILES) | {corpus.MANIFEST}
    for path, entry in _FILES.items():
        data = (corpus.CORPUS / path).read_bytes()
        assert hashlib.sha256(data).hexdigest() == entry["sha256"], path
        assert entry["ref"] in corpus.REFS.values(), path
        assert entry["command"], path
        assert b"\r" not in data, path
        assert not re.search(rb"/home/|/Users/|/tmp/|old-forms-|[A-Z]:\\\\", data), path
    assert sum(p.stat().st_size for p in _json_files()) < 200_000


def _json_files() -> list[Path]:
    return sorted(corpus.CORPUS.rglob("*.json"))


@pytest.mark.parametrize("path", sorted(_FILES))
def test_listed_forms_occur(path: str) -> None:
    assert sorted(_forms(_load(path))) == _FILES[path]["forms"]


def test_the_corpus_holds_every_form_it_is_for() -> None:
    assert {form for entry in _FILES.values() for form in entry["forms"]} >= {
        *("fields/1", "fields/2", "legacy-map", "typed-claim", "conflict/1"),
        *("enrichment/1", "artifact-metadata/2", "caller-entry", "comment-line"),
        *("credential-in-line", "credential-in-statement"),
    }


@pytest.mark.parametrize("name", sorted(corpus.HAND))
def test_hand_files_are_the_script_edit_of_the_release_file(name: str) -> None:
    base = (corpus.CORPUS / "v0.25.2/loom.spdx3.json").read_bytes()
    made = corpus.hand_edited(base, corpus.HAND[name][0])
    assert made == (corpus.CORPUS / f"hand/{name}.spdx3.json").read_bytes()


def _merge(
    tmp_path: Path, paths: list[str], credentials: CredentialPolicy | None = None
) -> dict[str, Any]:
    folder = tmp_path / "fragments"
    folder.mkdir()
    for path in paths:
        shutil.copyfile(corpus.CORPUS / path, folder / path.replace("/", "-"))
    doc: dict[str, Any] = json.loads(
        generate_merged_sbom(folder, credentials=credentials)
    )
    return doc


def _said(
    caplog: pytest.LogCaptureFixture, capsys: pytest.CaptureFixture[str]
) -> set[str | None]:
    """The codes of the lines said; no line, on any stream, shows the secret."""
    out, err = capsys.readouterr()
    lines = coded(caplog)
    assert _SECRET not in out + err + "".join(text for _, text in lines)
    return {code for code, _ in lines}


#: What a merge of one file says. An old form draws no line today. The fake
#: credential is found in a comment line, and not in a statement under the old
#: schema host (step 2, ruling O-8; release gate RG-C4 asks for both).
_CODES: dict[str, set[str]] = {
    "hand/credential-line.spdx3.json": {"credentials-unsafe/written"},
}


@pytest.mark.parametrize("path", sorted(_FILES))
def test_merge_of_one_file(
    path: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setenv("SOURCE_DATE_EPOCH", corpus.EPOCH)
    before = _load(path)
    after = _merge(tmp_path, [path])

    assert _said(caplog, capsys) == _CODES.get(path, set())
    # Every statement and provenance line stays as it was.
    assert not Counter(_statements(before)) - Counter(_statements(after))
    assert not Counter(_lines(before)) - Counter(_lines(after))
    assert _forms(after) == _forms(before) | _ADDED


#: Both releases' file of one input, merged: what is said, how many
#: statements of each kind are left, and which release has a provenance line
#: that is not left as it was (the merge keeps one form of an entry). Where the
#: two share ids (one document namespace), the second name's statement
#: (``v0.25.2-...``) is dropped as a conflict; a ``loom.run()`` fragment has
#: its own ids.
_PAIRS: dict[str, tuple[set[str], dict[str, int], set[str]]] = {
    "project": (
        {"fragment-conflict"},
        {"conflict/1": 2, "fields/2": 6, "run/1": 2},
        set(),
    ),
    "model": (
        {"fragment-conflict"},
        {
            "artifact-metadata/2": 1,
            "enrichment/1": 1,
            "fields/2": 3,
            "run/1": 2,
        },
        {"v0.25.2"},
    ),
    "loom": (
        set(),
        {"fields/1": 4, "fields/2": 4, "run/1": 1, "unification/2": 5},
        set(),
    ),
}


@pytest.mark.parametrize("case", sorted(_PAIRS))
def test_merge_of_both_releases(
    case: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setenv("SOURCE_DATE_EPOCH", corpus.EPOCH)
    paths = [f"{label}/{case}.spdx3.json" for label in corpus.REFS]
    after = _merge(tmp_path, paths)

    codes, kinds, rewritten = _PAIRS[case]
    assert _said(caplog, capsys) == codes
    assert dict(_kinds(after)) == kinds
    gone = {
        path.split("/")[0]
        for path in paths
        if set(_lines(_load(path))) - set(_lines(after))
    }
    assert gone == rewritten


@pytest.mark.parametrize(
    ("name", "refused"),
    [("credential-line", True), ("credential-statement", False)],
)
def test_merge_that_refuses_credentials(
    name: str,
    refused: bool,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setenv("SOURCE_DATE_EPOCH", corpus.EPOCH)
    path = f"hand/{name}.spdx3.json"
    error = ""
    try:
        _merge(tmp_path, [path], CredentialPolicy(refuse=True))
    except ValueError as exc:
        error = str(exc)

    assert bool(error) is refused
    assert _SECRET not in error
    expected = {"credentials-unsafe/refused"} if refused else set()
    assert _said(caplog, capsys) == expected


def test_stale_names_changed_added_and_missing_files(tmp_path: Path) -> None:
    (tmp_path / "same.json").write_bytes(b"{}")
    (tmp_path / "changed.json").write_bytes(b"{}\r\n")
    (tmp_path / "extra.json").write_bytes(b"{}")
    made = {"same.json": b"{}", "changed.json": b"{}\n", "missing.json": b"{}"}

    assert corpus.stale(made, tmp_path) == [
        "changed.json",
        "extra.json",
        "missing.json",
    ]


def test_check_says_a_ref_is_not_in_the_clone(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(corpus, "REFS", {"v0.25.2": "no-such-ref"})

    assert corpus.main(["--check"]) == 2
    assert "ref no-such-ref is not in this clone" in capsys.readouterr().err
