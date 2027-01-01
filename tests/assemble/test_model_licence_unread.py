# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A licence file of a model, or its card, that is there and was not read: what is
stated is declared, none is concluded, and the reason is said once.

See also: tests/assemble/test_licence_file_unread.py (a project's and a package's)
and tests/assemble/test_model_licences.py (the files that are read).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
import logging
import os
from collections.abc import Iterator
from contextlib import contextmanager, nullcontext
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest

from pitloom.assemble import generate_model_sbom
from pitloom.assemble.spdx3._model_licences import own_licences
from pitloom.core import claim as cm
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.beside_licences import BesideLicences
from pitloom.core.clone_mark import reading_remote_clone
from pitloom.enrich._readme_claims import card_claim
from pitloom.extract._license_detect import LICENSE_FILE_MAX_BYTES
from pitloom.extract._license_text_length import LONGEST_MATCHED
from pitloom.extract.card_licence import CARD_LICENSE_LISTER
from pitloom.extract.remote._http_errors import remote_error
from pitloom.messages.network import DOWNLOAD_FAILED, DOWNLOAD_FAILED_LINE
from tests._license_graph import license_targets
from tests._root_licence import MIT_TEXT
from tests._symlink import CAN_SYMLINK
from tests._wheel_models import safetensors_bytes
from tests.extract.remote.hf_patches._hf_patches_base import patch_hub_fetch

pytestmark = [pytest.mark.platform, pytest.mark.usefixtures("licenseid_db_path")]

_END = "so Pitloom concludes no licence"
_POINTER = (
    b"version https://git-lfs.github.com/spec/v1\n"
    b"oid sha256:" + b"a" * 64 + b"\nsize 99\n"
)
_BIG = b"x" * (LICENSE_FILE_MAX_BYTES + 1)
_LONG = MIT_TEXT * (LONGEST_MATCHED // 1000)
_CARD = b"---\nlicense: mit\n---\n"
_NOT_YAML = b"---\nlicense: [mit\n---\n"
_UTF_16 = _CARD.decode().encode("utf-16")


def _licences(sbom: str) -> tuple[list[str], list[str]]:
    graph = json.loads(sbom)["@graph"]
    declared, concluded = (
        sorted(license_targets(graph, (kind,)))
        for kind in ("hasDeclaredLicense", "hasConcludedLicense")
    )
    return declared, concluded


def _outcomes(sbom: str) -> list[str]:
    said = [
        json.loads(e["statement"])
        for e in json.loads(sbom)["@graph"]
        if e["type"] == "Annotation"
    ]
    return [one for s in said for one in s.get("source_outcome", ())]


def _said(caplog: pytest.LogCaptureFixture) -> list[tuple[int, str]]:
    """The lines that say that nothing is concluded."""
    return [
        (r.levelno, r.getMessage()) for r in caplog.records if _END in r.getMessage()
    ]


def _folder(tmp_path: Path, own: str | None, files: dict[str, bytes]) -> Path:
    pytest.importorskip("safetensors")
    folder = tmp_path / "m"
    folder.mkdir()
    stated = {"k": "v"} if own is None else {"modelspec.license": own}
    (folder / "m.safetensors").write_bytes(safetensors_bytes(metadata=stated))
    for name, text in files.items():
        (folder / name).write_bytes(text)
    return folder


_UNREAD = [
    pytest.param(_BIG, id="over-cap"),
    pytest.param(_LONG, id="over-long"),
    pytest.param(_POINTER, id="pointer"),
    pytest.param(b"%PDF-1.7\n\0\1\2\xff\xfe" * 20, id="no-text"),
]


@pytest.mark.parametrize("text", _UNREAD)
@pytest.mark.parametrize("beside", [None, MIT_TEXT], ids=["model", "file"])
def test_a_licence_file_of_a_folder(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    text: bytes,
    beside: bytes | None,
) -> None:
    """Beside the licence of the model file, or of another licence file."""
    files = {"LICENSE-B": text} | ({} if beside is None else {"LICENSE": beside})
    folder = _folder(tmp_path, "MIT" if beside is None else None, files)
    with caplog.at_level(logging.INFO, logger="pitloom"):
        sbom = generate_model_sbom(folder)
    assert _licences(sbom) == (["MIT"], [])
    ((level, line),) = _said(caplog)
    assert level == logging.WARNING and line.startswith("FILE=LICENSE-B: ")
    assert len([one for one in _outcomes(sbom) if "LICENSE-B" in one]) == 1


@pytest.mark.skipif(not CAN_SYMLINK, reason="no symlink privilege")
@pytest.mark.parametrize(
    ("target", "is_open"),
    [
        ("../LICENSE", False),
        ("../gone", True),
        ("gone", True),
        ("LICENSE", True),
        ("../loop", True),
    ],
)
@pytest.mark.parametrize("in_clone", [False, True], ids=["folder", "clone"])
def test_a_link_that_is_not_followed(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    target: str,
    is_open: bool,
    in_clone: bool,
) -> None:
    """A link to nothing leaves the licence open, and so does a loop, wherever they
    lead; one to a file out of the folder has no effect."""
    (tmp_path / "LICENSE").write_bytes(MIT_TEXT)
    (tmp_path / "loop").symlink_to("loop")
    folder = _folder(tmp_path, "MIT", {})
    os.symlink(Path(target), folder / "LICENSE")  # Windows follows no "/"
    clone = reading_remote_clone(str(tmp_path)) if in_clone else nullcontext()
    with clone, caplog.at_level(logging.INFO, logger="pitloom"):
        sbom = generate_model_sbom(folder)
    assert _licences(sbom) == (["MIT"], [] if is_open else ["MIT"])
    assert [level for level, _ in _said(caplog)] == [logging.WARNING] * is_open
    (outcome,) = [one for one in _outcomes(sbom) if "LICENSE" in one]
    why = "file-unreadable" if is_open else "outside-project"
    assert f"Reason: {why} " in outcome


@pytest.mark.skipif(not CAN_SYMLINK, reason="no symlink privilege")
@pytest.mark.parametrize("is_there", [True, False])
def test_a_licence_file_of_a_cached_snapshot(tmp_path: Path, is_there: bool) -> None:
    """A blob that the cache lacks is a file of the model that was not read."""
    folder = _folder(tmp_path, "MIT", {})
    snapshot = tmp_path / "models--o--m" / "snapshots" / "1"
    snapshot.parent.mkdir(parents=True)
    folder.rename(snapshot)
    blobs = tmp_path / "models--o--m" / "blobs"
    blobs.mkdir()
    if is_there:
        (blobs / "abc").write_bytes(MIT_TEXT)
    (snapshot / "LICENSE").symlink_to(Path("../../blobs/abc"))
    sbom = generate_model_sbom(snapshot)
    assert _licences(sbom) == (["MIT"], ["MIT"] if is_there else [])
    unread = [one for one in _outcomes(sbom) if "Reason: file-unreadable" in one]
    assert len(unread) == (not is_there)


@contextmanager
def _hub(tmp_path: Path, files: dict[str, bytes | None]) -> Iterator[None]:
    """The Hub model ``o/m`` of *files*; the download of one with ``None`` fails.
    ``GONE`` is listed and not there."""

    def serve(_repo: str, filename: str, **_: Any) -> Path | None:
        if filename not in files:
            return None
        if (text := files[filename]) is None:
            raise remote_error(
                "huggingface.download-failed",
                DOWNLOAD_FAILED,
                DOWNLOAD_FAILED_LINE,
                url=f"https://huggingface.co/o/m/resolve/1/{filename}",
                failure=OSError("HTTP 500"),
            )
        path = tmp_path / filename
        path.write_bytes(text)
        return path

    names = [name for name in files if name.startswith("LICENSE")]
    info = {"id": "o/m", "sha": "1", "license_files": names or ["LICENSE"]}
    asked = "pitloom.extract.remote.huggingface_fetch._load_model_info"
    with patch_hub_fetch(serve), patch(asked, autospec=True, return_value=info):
        yield


@pytest.mark.parametrize("text", [*_UNREAD, pytest.param(None, id="not-downloaded")])
def test_a_licence_file_of_a_hub_model(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, text: bytes | None
) -> None:
    files = {"README.md": _CARD, "LICENSE": MIT_TEXT, "LICENSE-B": text}
    with _hub(tmp_path, files), caplog.at_level(logging.INFO, logger="pitloom"):
        sbom = generate_model_sbom("o/m")
    assert _licences(sbom) == (["MIT"], [])
    ((level, line),) = _said(caplog)
    assert level == logging.WARNING and "LICENSE-B" in line
    assert len([one for one in _outcomes(sbom) if "LICENSE-B" in one]) == 1


@pytest.mark.parametrize(
    "card",
    [None, _NOT_YAML, _UTF_16, _POINTER],
    ids=["not-downloaded", "broken", "utf-16", "pointer"],
)
def test_the_card_of_a_hub_model(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, card: bytes | None
) -> None:
    files = {"README.md": card, "LICENSE": MIT_TEXT}
    with _hub(tmp_path, files), caplog.at_level(logging.INFO, logger="pitloom"):
        sbom = generate_model_sbom("o/m")
    assert _licences(sbom) == (["MIT"], [])
    assert _said(caplog) == [
        (
            logging.INFO,
            "FILE=o/m/README.md: model card not read, which may state another "
            f"licence than MIT, {_END}",
        )
    ]
    warned = [r for r in caplog.records if r.levelno == logging.WARNING]
    assert len(warned) == 1
    assert len([one for one in _outcomes(sbom) if "README.md" in one]) == 1


@pytest.mark.parametrize(
    "files",
    [{"LICENSE": MIT_TEXT}, {"README.md": _CARD}, {"README.md": b"# No fields\n"}],
    ids=["no-card", "no-file", "card-silent"],
)
def test_what_the_hub_does_not_hold_leaves_nothing_open(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, files: dict[str, bytes | None]
) -> None:
    if "LICENSE" not in files and files["README.md"] != _CARD:
        files = {**files, "LICENSE": MIT_TEXT}
    with _hub(tmp_path, files), caplog.at_level(logging.INFO, logger="pitloom"):
        assert _licences(generate_model_sbom("o/m")) == (["MIT"], ["MIT"])
    assert not _said(caplog)


_OPEN_CARD = b"---\nlicense: mit\n" + b"#" * (1024 * 1024)


@pytest.mark.parametrize(
    ("card", "reason"),
    [
        (_NOT_YAML, "source-malformed"),
        (_OPEN_CARD, "source-malformed"),
        (_UTF_16, "format-unsupported"),
        (_UTF_16[2:], "format-unsupported"),
        (_POINTER, "lfs-pointer"),
        pytest.param(
            "nothing",
            "file-unreadable",
            marks=pytest.mark.skipif(not CAN_SYMLINK, reason="no symlink privilege"),
        ),
        pytest.param(
            "../CARD",
            "outside-project",
            marks=pytest.mark.skipif(not CAN_SYMLINK, reason="no symlink privilege"),
        ),
    ],
    ids=[
        *("broken", "over-cap", "utf-16", "utf-16-no-mark", "pointer"),
        *("dead-link", "link-out"),
    ],
)
def test_the_card_of_a_folder(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, card: bytes | str, reason: str
) -> None:
    """Read with ``--enrich`` only."""
    (tmp_path / "CARD").write_bytes(_CARD)
    folder = _folder(tmp_path, "MIT", {"LICENSE": MIT_TEXT})
    if isinstance(card, str):
        os.symlink(Path(card), folder / "README.md")
    else:
        (folder / "README.md").write_bytes(card)
    with caplog.at_level(logging.INFO, logger="pitloom"):
        assert _licences(generate_model_sbom(folder)) == (["MIT"], ["MIT"])
        assert not _said(caplog)
        sbom = generate_model_sbom(folder, enrich=True)
    assert _licences(sbom) == (["MIT"], [])
    assert [level for level, _ in _said(caplog)] == [logging.INFO]
    levels = [r.levelno for r in caplog.records]
    assert levels.count(logging.WARNING) == 1
    (outcome,) = [one for one in _outcomes(sbom) if "README.md" in one]
    assert f"Reason: {reason}" in outcome


def test_a_card_that_is_a_dead_link_beside_another(tmp_path: Path) -> None:
    """The one that can be read is the card."""
    if not CAN_SYMLINK:
        pytest.skip("no symlink privilege")
    folder = _folder(tmp_path, "MIT", {"MODEL_CARD.md": _CARD})
    os.symlink(Path("nothing"), folder / "README.md")
    sbom = generate_model_sbom(folder, enrich=True)
    assert _licences(sbom) == (["MIT"], ["MIT"])


def test_no_variant_is_chosen_beside_a_card_that_is_not_read(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    folder = _folder(tmp_path, "GPL-3.0", {"README.md": _NOT_YAML})
    assert _licences(generate_model_sbom(folder))[1] == ["GPL-3.0-only"]
    with caplog.at_level(logging.INFO, logger="pitloom"):
        sbom = generate_model_sbom(folder, enrich=True)
    assert _licences(sbom) == (["GPL-3.0"], [])
    ((_, line),) = _said(caplog)
    assert f"another licence than GPL-3.0, {_END}" in line


def test_the_card_of_a_model_with_no_licence(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """No conclusion is lost, so nothing is said of one."""
    folder = _folder(tmp_path, None, {"README.md": _NOT_YAML})
    with caplog.at_level(logging.INFO, logger="pitloom"):
        assert _licences(generate_model_sbom(folder, enrich=True)) == ([], [])
    assert "while parsing a flow sequence" in caplog.text
    assert not _said(caplog)


@pytest.mark.parametrize("stated", [None, ""])
def test_licences_beside_no_licence_of_the_model_have_no_record(
    stated: str | None,
) -> None:
    """As a library caller may give them: there is nothing for them to differ from."""
    card = ("MIT", card_claim("README.md", "license", cm.LICENSE_FIELD))
    beside = BesideLicences((card,), ("MIT",), CARD_LICENSE_LISTER)
    found = own_licences(
        AiModelMetadata(name="m", license=stated, beside_licences=beside)
    )
    assert (found.declared, found.concluded, found.record) == ((), None, None)
