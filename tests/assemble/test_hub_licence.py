# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The licence files of a Hugging Face Hub model: which are read, and what they
declare and conclude beside its card.

See also: test_model_licences.py (the same rules for a local model folder) and
tests/extract/remote/test_huggingface_license_core.py (the card).
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble import generate_model_sbom
from pitloom.assemble.spdx3._model_licences import model_licences, own_licences
from pitloom.core import claim as cm
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.claim.outcome_names import REASON_OVER_LICENSE_FILE_LIMIT
from pitloom.core.fetch_policy import RemoteFetchPolicy
from pitloom.extract._license_detect import LICENSE_FILES_MAX
from pitloom.extract.remote import _hub_licence
from pitloom.extract.remote._hub_claims import HubRepo
from pitloom.extract.remote._hub_files import FileKind, HubFiles
from pitloom.extract.remote._hub_licence import licence_file_names, read_licence_files
from pitloom.extract.remote._hub_local_name import local_name
from pitloom.extract.remote.huggingface import read_huggingface
from tests._author_routes import CREATED
from tests._code_records import coded
from tests._license_graph import license_targets
from tests._root_licence import APACHE_TEXT, MIT_TEXT, graph_of_sbom
from tests.assemble._licence_notes_models import _hub_graph, _safetensors
from tests.extract.remote.hf_patches._hf_patches_base import (
    _make_card_data,
    _patch_hf_calls,
    fake_hub,
    hub_failure,
    patch_hub_fetch,
)

pytestmark = [pytest.mark.platform, pytest.mark.usefixtures("licenseid_db_path")]

_REPO = HubRepo("https://huggingface.co/o/m")
_POINTER = (
    b"version https://git-lfs.github.com/spec/v1\n"
    b"oid sha256:" + b"0" * 64 + b"\nsize 12\n"
)
_OWN_WORDS = b"Acme model terms. You may use this model for tea only.\n" * 3
_MIT, _APACHE = {"LICENSE": MIT_TEXT}, {"LICENSE": APACHE_TEXT}
_MORE = "MIT \u975e\u5546\u7528"
_ACME = "LicenseRef-Acme"
_TWO = {**_MIT, "COPYING": APACHE_TEXT}
_CONFLICT = "license-conflict/license-file"
_PASSED = "metadata-no-effect/no-license-named"
_INVALID = "license-expression-invalid"
_RESOLVED = "license-expression-invalid/resolved"
_OWN = "license-ambiguous/custom-text"


@pytest.mark.parametrize(
    ("card", "files", "declared", "concluded", "said"),
    [
        ("mit", _MIT, ["MIT"], ["MIT"], []),
        ("mit", {}, ["MIT"], ["MIT"], []),
        ("mit", _APACHE, ["Apache-2.0", "MIT"], [], [_CONFLICT]),
        (["mit", "isc"], _APACHE, ["Apache-2.0", "ISC", "MIT"], [], [_CONFLICT]),
        (["mit", "isc"], _MIT, ["ISC", "MIT"], [], [_CONFLICT]),
        (["mit", "apache-2.0"], _TWO, ["Apache-2.0", "MIT"], [], []),
        (None, _MIT, ["MIT"], ["MIT"], []),
        (None, {}, [], [], []),
        ("other", _MIT, ["MIT"], ["MIT"], [_PASSED]),
        ("other", {}, ["other"], [], []),
        ("other", {"LICENSE": _POINTER}, ["other"], [], ["license-lfs-pointer"]),
        ("unknown", _MIT, ["MIT"], ["MIT"], ["metadata-no-effect/placeholder"]),
        ("unknown", {}, ["NOASSERTION"], [], []),
        (None, _TWO, ["Apache-2.0", "MIT"], [], [_CONFLICT]),
        ("mit", {"NOTICE": APACHE_TEXT}, ["MIT"], ["MIT"], []),
        (None, {"NOTICE": APACHE_TEXT}, [], [], []),
        ("mit", {"sub/LICENSE": APACHE_TEXT}, ["MIT"], ["MIT"], []),
        ("mit", {"LICENSE": _POINTER}, ["MIT"], [], ["license-lfs-pointer"]),
        ("mit", {"LICENSE": b" \n"}, ["MIT"], ["MIT"], []),
        ("mit", {"LICENSE": _OWN_WORDS}, ["MIT"], [], [_OWN]),
        ("llama3", _APACHE, ["Apache-2.0", "llama3"], [], [_CONFLICT]),
        ("apache-2", _APACHE, ["Apache-2.0"], ["Apache-2.0"], [_RESOLVED]),
        ("llama3", {"LICENSE": _OWN_WORDS}, ["llama3"], [], [_OWN]),
        ("mit", {**_MIT, "LICENSE.md": _OWN_WORDS}, ["MIT"], [], [_OWN]),
        ("other", {**_MIT, "LICENSE.md": _OWN_WORDS}, ["MIT"], [], [_PASSED, _OWN]),
        ("MIT and Acme", _MIT, ["MIT", "MIT and Acme"], [], [_CONFLICT, _INVALID]),
        (_MORE, _MIT, ["MIT", _MORE], [], [_CONFLICT]),
        ("ASL 2.0", _APACHE, ["Apache-2.0"], ["Apache-2.0"], [_PASSED]),
        ("mit", {"LICENSE": b"Proprietary"}, ["MIT", "Proprietary"], [], [_CONFLICT]),
        ("mit", {"LICENSE": b"MIT License"}, ["MIT"], ["MIT"], [_RESOLVED]),
        ("gpl-3.0", {"LICENSE": b"GPL"}, ["GPL-3.0"], ["GPL-3.0-only"], []),
        ("gpl-3.0", {}, ["GPL-3.0"], ["GPL-3.0-only"], []),
        (["mit", "isc"], {"LICENSE": _OWN_WORDS}, ["ISC", "MIT"], [], [_OWN]),
        (_ACME, {"LICENSE": _OWN_WORDS}, [_ACME], [_ACME], []),
        (_ACME, {"LICENSE": _OWN_WORDS, "COPYING": b"Pay."}, [_ACME], [], [_OWN] * 2),
    ],
    ids="agree card-only differ list-differs list-part list-agrees file-only silent "
    "other other-only other-pointer unknown unknown-only two-files notice notice-only "
    "nested pointer blank own-words named-differs spelling named-own-words "
    "agree-own-words other-own-words one-of-two more-words short-name proprietary name "
    "bare-name old-id list-own-words custom-own-words custom-two-own-words".split(),
)
# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def test_a_card_and_the_files_of_its_repository(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    card: object,
    files: dict[str, bytes],
    declared: list[str],
    concluded: list[str],
    said: list[str],
) -> None:
    with caplog.at_level(logging.INFO, logger="pitloom"):
        graph = _hub_graph(tmp_path, {"license": card}, files)
    assert sorted(license_targets(graph, ("hasDeclaredLicense",))) == declared
    assert license_targets(graph, ("hasConcludedLicense",)) == concluded
    told = [c for c, _ in coded(caplog) if c and ("licen" in c or "no-effect" in c)]
    assert told == said
    records = [e for e in graph if '"conflict/1' in e.get("statement", "")]
    records += [e for e in graph if '"conflict"' in e.get("statement", "")]
    assert bool(records) == (_CONFLICT in said)


def test_a_file_in_words_of_its_own_is_declared_whole(tmp_path: Path) -> None:
    graph = _hub_graph(tmp_path, {"license": "other"}, {"LICENSE.md": _OWN_WORDS})
    (declared,) = license_targets(graph, ("hasDeclaredLicense",))
    assert declared == _OWN_WORDS.decode().strip()
    assert not license_targets(graph, ("hasConcludedLicense",))


def test_the_names_read_are_those_of_a_local_folder() -> None:
    held = "COPYING LICENSE.txt LICENSE NOTICE docs/LICENSE LICENSE-MIT README.md"
    assert licence_file_names(held.split()) == [
        "LICENSE",
        "LICENSE.txt",
        "COPYING",
        "LICENSE-MIT",
    ]
    # one no file can be saved under on every platform
    assert not licence_file_names(["C:LICENSE", "a\\LICENSE"])


def test_a_name_no_file_can_have_is_said_and_the_next_is_read(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """And one that Windows allows for no file is read, saved under another."""
    names = ["LICENSE-\0", "LICENSE-\udc80", "LICENSE-a:b", "LICENSE-<c>.txt"]
    asked: list[str] = []

    def serve(_repo: str, filename: str, **_: Any) -> Path:
        asked.append(filename)
        path = tmp_path / local_name(filename)
        path.write_bytes(MIT_TEXT)
        return path

    held = licence_file_names(names)
    assert sorted(held) == sorted(names)
    info = {"id": "o/m", "sha": "a" * 40, "license_files": held}
    card = _make_card_data(license="mit")
    with _patch_hf_calls(card_data=card, hub_info=info), patch_hub_fetch(serve):
        sbom = generate_model_sbom("o/m", creation_metadata=CREATED)
    assert [n for n in asked if n in names] == [n for n in held if n in names[2:]]
    graph = graph_of_sbom(sbom)
    assert license_targets(graph, ("hasDeclaredLicense",)) == ["MIT"]
    # the two not asked for may state another
    assert license_targets(graph, ("hasConcludedLicense",)) == []
    said = [m for code, m in coded(caplog) if code == "file-unreadable"]
    assert len(said) == 2 and all("so Pitloom concludes no licence" in m for m in said)
    assert local_name("LICENSE-a:b") == "LICENSE-a_b"
    assert local_name("LICENSE-<c>.txt") == "LICENSE-_c_.txt"


@pytest.mark.parametrize("names", [None, []], ids=["unknown", "none-held"])
def test_with_no_file_named_none_is_asked_for(names: list[str] | None) -> None:
    hub = fake_hub()
    found = read_licence_files(hub, "o/m", names, _REPO, None)
    assert (found.stated, found.tried.labels) == ((), ())
    hub.read.assert_not_called()


def test_with_the_hub_refused_none_is_asked_for(tmp_path: Path) -> None:
    hub = HubFiles(RemoteFetchPolicy(), tmp_path, None, base=None)
    found = read_licence_files(hub, "o/m", ["LICENSE"], _REPO, None)
    assert found.tried.labels == ()


def test_a_file_that_cannot_be_downloaded_is_said_and_the_next_is_read(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """The failure is an outcome of the model's sources."""
    (tmp_path / "COPYING").write_bytes(MIT_TEXT)

    def serve(repo_id: str, filename: str, **kw: Any) -> Path:
        if filename == "LICENSE":
            raise hub_failure(repo_id, filename, OSError("download failed"), **kw)
        return tmp_path / filename

    info = {"id": "o/m", "sha": "a" * 40, "license_files": ["LICENSE", "COPYING"]}
    with _patch_hf_calls(hub_info=info), patch_hub_fetch(serve):
        model = read_huggingface("o/m")
    assert model.licence_files is not None
    assert [one.source.label for one in model.licence_files.stated] == ["COPYING"]
    (line,) = [m for m in caplog.messages if "download failed" in m]
    assert "LICENSE" in line and line.endswith(
        "license file not read, so Pitloom concludes no licence"
    )
    (outcome,) = [o for o in model.source_outcome if o.source.label == "LICENSE"]
    assert outcome.source.kind == cm.KIND_PACKAGE_FILE
    model.license = "MIT"
    found = model_licences(model)
    assert {one.value for one in found.declared} == {"MIT"}
    assert found.concluded is None  # the one not read may state another


def test_a_file_that_cannot_be_opened_is_said_and_recorded(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    found = read_licence_files(fake_hub(tmp_path), "o/m", ["LICENSE"], _REPO, None)
    (outcome,) = found.tried.outcomes
    assert (outcome.outcome, outcome.source.container) == (cm.OUTCOME_FAILED, _REPO.url)
    (line,) = [r.getMessage() for r in caplog.records if r.levelno >= logging.WARNING]
    assert "o/m/LICENSE" in line and str(tmp_path) not in line
    gone = fake_hub(tmp_path / "gone")
    assert not read_licence_files(gone, "o/m", ["LICENSE"], _REPO, None).stated


@pytest.mark.parametrize("each", [30.0, 50.0], ids=["in-time", "late"])
def test_the_files_have_one_time_limit_together(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    each: float,
) -> None:
    """By a clock that each download moves; the files left are not asked for."""
    (tmp_path / "LICENSE").write_bytes(MIT_TEXT)
    clock = [1000.0]
    monkeypatch.setattr(_hub_licence, "monotonic", lambda: clock[0])
    given: list[float] = []
    why: list[tuple[str, str | None]] = []
    hub = fake_hub(tmp_path / "LICENSE")

    def serve(*_: Any, kind: FileKind, **__: Any) -> Path:
        assert kind.deadline is not None
        given.append(kind.deadline)
        why.append((kind.over_time.reason, kind.over_time.note))
        clock[0] += each
        return tmp_path / "LICENSE"

    hub.read.side_effect = serve
    names = [f"LICENSE-{n}" for n in range(4 if each == 30.0 else 10)]
    found = read_licence_files(hub, "o/m", names, _REPO, None)
    warned = [r.getMessage() for r in caplog.records if r.levelno >= logging.WARNING]
    if each == 30.0:
        assert given == [30.0] * 4 and not found.tried.is_open and not warned
        return
    assert given == [30.0, 30.0, 20.0]
    own = (cm.REASON_OVER_HUB_FETCH_LIMIT, "Hub license file, second limit 30")
    joint = (REASON_OVER_LICENSE_FILE_LIMIT, "license download, second limit 120")
    assert why == [own, own, joint]
    assert (len(found.stated), found.tried.is_open) == (3, True)
    late = found.tried.outcomes
    assert [one.source.label for one in late] == names[3:]
    assert {(one.outcome, one.note) for one in late} == {
        (cm.OUTCOME_REFUSED, "license download, second limit 120")
    }
    assert warned == [
        f"FILE={_REPO.url}: larger than the 120-second license-download cap; "
        "LICENSE-3, LICENSE-4, LICENSE-5, LICENSE-6, LICENSE-7 and 2 more not read, "
        "so Pitloom concludes no licence"
    ]


def test_a_file_that_the_time_limit_cuts_short_is_not_named_as_left(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """Its download has its own warning and record."""
    clock = [1000.0]
    monkeypatch.setattr(_hub_licence, "monotonic", lambda: clock[0])
    hub = fake_hub(tmp_path / "LICENSE")
    takes = iter([1.0, 119.0])

    def serve(*_: Any, **__: Any) -> None:
        clock[0] += next(takes)

    hub.read.side_effect = serve
    names = ["LICENSE", "COPYING", "LICENSE'B\n", "LICENSE-\udcff"]
    found = read_licence_files(hub, "o/m", names, _REPO, None)
    assert [
        (one.source.label, one.reason, one.note) for one in found.tried.outcomes
    ] == [
        (name, REASON_OVER_LICENSE_FILE_LIMIT, "license download, second limit 120")
        for name in (names[2], "LICENSE-\\udcff")
    ]
    (line,) = [m for m in caplog.messages if "second" in m]
    assert "COPYING" not in line and "LICENSE" in line and "\n" not in line


def test_no_more_files_are_read_than_of_a_folder(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    (tmp_path / "LICENSE").write_bytes(MIT_TEXT)
    names = [f"LICENSE-{n}" for n in range(LICENSE_FILES_MAX + 1)]
    hub = fake_hub(tmp_path / "LICENSE")
    found = read_licence_files(hub, "o/m", names, _REPO, None)
    assert hub.read.call_count == len(found.stated) == LICENSE_FILES_MAX
    assert len(found.tried.past) == 1
    (line,) = [r.getMessage() for r in caplog.records if r.levelno >= logging.WARNING]
    assert line.startswith(f"FILE={_REPO.url}: ")


@pytest.mark.parametrize("card", [None, ["mit", "isc"]], ids=["file-only", "list"])
@pytest.mark.parametrize("commit", ["a" * 40, None], ids=["commit", "branch"])
def test_only_a_claim_of_a_file_says_the_default_branch_beside_a_card(
    tmp_path: Path, card: list[str] | None, commit: str | None
) -> None:
    graph = _hub_graph(tmp_path, {"license": card}, _APACHE, commit)
    held = [json.loads(e["statement"]) for e in graph if "fields/1" in str(e)]
    claims = [c for one in held for c in one.get("field", {}).get("license", [])]
    (claim,) = [c for c in claims if c.get("source") == "LICENSE"]
    assert claim.get("rule") == (None if commit else "default-branch")


def test_a_named_other_of_a_list_is_compared_with_the_file(tmp_path: Path) -> None:
    card = {"license": ["mit", "other"], "license_name": "acme-terms"}
    graph = _hub_graph(tmp_path, card, _MIT)
    assert license_targets(graph, ("hasDeclaredLicense",)) == ["MIT", "acme-terms"]
    assert not license_targets(graph, ("hasConcludedLicense",))
    held = [json.loads(e["statement"]) for e in graph if "fields/1" in str(e)]
    claims = [c for one in held for c in one.get("field", {}).get("license", [])]
    named = [c for c in claims if "/license_name" in str(c.get("location"))]
    assert [c["value"] for c in named] == ["acme-terms"]


@pytest.mark.parametrize("stated", ["other", "custom", "unknown"])
@pytest.mark.parametrize("text", [MIT_TEXT, b" \n"], ids=["file", "blank-file"])
def test_a_card_that_names_no_licence_is_said_as_that_of_a_local_folder(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, stated: str, text: bytes
) -> None:
    """One card and one file: the same line, and the same outcome."""

    def heard(graph: list[dict[str, Any]]) -> tuple[list[object], list[str]]:
        held = [json.loads(e["statement"]) for e in graph if "fields/1" in str(e)]
        told = [one for one in coded(caplog) if "no-effect" in str(one[0])]
        caplog.clear()
        outcomes = [o for one in held for o in one.get("source_outcome", [])]
        page = " | Container: https://huggingface.co/acme/model"
        return [*told], [o.replace(page, "") for o in outcomes if "README" in o]

    folder = _safetensors(tmp_path / "m").parent
    (folder / "LICENSE").write_bytes(text)
    (folder / "README.md").write_bytes(f"---\nlicense: {stated}\n---\n".encode())
    with caplog.at_level(logging.INFO, logger="pitloom"):
        sbom = generate_model_sbom(folder, creation_metadata=CREATED, enrich=True)
        local = heard(graph_of_sbom(sbom))
        hub = heard(_hub_graph(tmp_path / "h", {"license": stated}, {"LICENSE": text}))
    assert hub == local
    assert len(hub[0]) == (text == MIT_TEXT)
    # a placeholder is no claim, so it has no outcome
    assert len(hub[1]) == (text == MIT_TEXT and stated != "unknown")


@pytest.mark.parametrize("stated", [None, ""])
def test_a_model_that_states_no_licence_declares_none(stated: str | None) -> None:
    found = own_licences(AiModelMetadata(name="m", license=stated))
    assert (found.declared, found.concluded, found.record) == ((), None, None)
