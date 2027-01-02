# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2027-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A fragment over the cap on a JSON document, or that is no regular file, is
not read, on each command that reads one.

See also: tests/assemble/test_fragments_read_stages.py (the reader's stages).
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any
from unittest import mock

import pytest

from pitloom import __main__
from pitloom.assemble.spdx3._fragments_read import read_fragment_bytes
from pitloom.cli.commands import utils
from pitloom.core import given_file
from pitloom.messages.fragments import FragmentReadError
from tests._fifo import CAN_FIFO, call_beside_fifo

pytestmark = pytest.mark.platform

_AGENT = "https://e.org/a#A"
_FRAGMENT = json.dumps(
    {
        "@context": "https://spdx.org/rdf/3.0.1/spdx-context.jsonld",
        "@graph": [
            {
                "type": "CreationInfo",
                "@id": "_:c",
                "specVersion": "3.0.1",
                "created": "2024-01-01T00:00:00Z",
                "createdBy": [_AGENT],
            },
            {
                "type": "SoftwareAgent",
                "spdxId": _AGENT,
                "name": "x",
                "creationInfo": "_:c",
            },
        ],
    }
).encode()
_CAP = len(_FRAGMENT)
_WHY = f"larger than the {_CAP}-byte JSON-document cap"


@pytest.fixture(name="here")
def _here(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """The current directory: ``at.json`` of the cap, ``over.json`` one byte
    over it, each a valid fragment."""
    monkeypatch.setattr(given_file, "FETCH_MAX_BYTES", _CAP)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("SOURCE_DATE_EPOCH", "1700000000")
    (tmp_path / "parts").mkdir()
    (tmp_path / "parts" / "at.json").write_bytes(_FRAGMENT)
    (tmp_path / "parts" / "over.json").write_bytes(_FRAGMENT + b"\n")
    return tmp_path


def _loom(monkeypatch: pytest.MonkeyPatch, *args: str) -> int:
    monkeypatch.setattr("sys.argv", ["loom", *args])
    return __main__.main()


def _configure(here: Path, name: str, *, required: bool) -> None:
    (here / "pyproject.toml").write_text(
        '[project]\nname = "demo"\nversion = "1.0"\n[tool.pitloom.fragment]\n'
        f'files = [{{ path = "parts/{name}.json", '
        f"required = {str(required).lower()} }}]\n",
        encoding="utf-8",
    )


@pytest.mark.parametrize("required", [False, True], ids=["optional", "required"])
@pytest.mark.parametrize("command", ["generate", "list"])
@pytest.mark.parametrize("name", ["at", "over"])
def test_a_configured_fragment(
    here: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    name: str,
    command: str,
    required: bool,
) -> None:
    _configure(here, name, required=required)
    args = {"generate": ["generate", ".", "-o", "o.json"], "list": ["fragment", "list"]}
    code = _loom(monkeypatch, *args[command])
    said = [x for x in capsys.readouterr().err.splitlines() if "fragment-" in x]
    failed = name == "over" and required
    assert code == int(failed)
    if command == "generate":
        written = Path("o.json")
        assert written.exists() is not failed
        if not failed:
            assert (_AGENT in written.read_text(encoding="utf-8")) is (name == "at")
    if name == "at":
        assert not said
        return
    end = "required, so the merge will fail" if required else "not merged"
    assert said[0] == (
        "WARNING: FILE=parts/over.json: SBOM fragment could not be read "
        f"({_WHY}); {end} [fragment-unreadable]"
    )
    assert len(said) == (2 if failed and command == "generate" else 1)


def test_loom_merge_leaves_it_out(
    here: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    assert _loom(monkeypatch, "merge", "parts", "-o", "merged.spdx3.json") == 0
    err = capsys.readouterr().err
    assert err.count(_WHY) == 1 and "over.json" in err and "at.json" not in err
    assert _AGENT in (here / "merged.spdx3.json").read_text(encoding="utf-8")


def test_validate_refuses_it_and_checks_no_file(
    here: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    del here
    assert _loom(monkeypatch, "fragment", "validate", "parts/over.json") == 1
    out, err = capsys.readouterr()
    lines = [x for x in err.splitlines() if "parts/over.json" in x]
    assert not out and len(lines) == 1
    assert lines[0].startswith(
        f"ERROR: loom fragment validate: FILE=parts/over.json: {_WHY} "
    )
    assert lines[0].endswith("; not read [over-cap]")


def test_validate_reads_a_file_once(
    here: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """What is checked is what was read under the cap."""
    pytest.importorskip("spdx3_validate")
    given: list[bytes] = []

    def validate(_core: object, paths: list[str], **kwargs: Any) -> list[object]:
        given.extend(kwargs["contents"][path] for path in paths)
        return []

    monkeypatch.setattr(utils, "validate_documents", validate)
    with mock.patch.object(Path, "read_bytes", autospec=True) as again:
        status = _loom(monkeypatch, *["fragment", "validate"], *["parts/at.json"] * 2)
    capsys.readouterr()
    assert status == 0 and not again.called
    assert given == [(here / "parts" / "at.json").read_bytes()] * 2


@pytest.mark.skipif(not CAN_FIFO, reason="no FIFO on this system")
def test_a_fragment_that_is_a_fifo_is_not_waited_for(tmp_path: Path) -> None:
    def refused() -> str:
        with pytest.raises(FragmentReadError) as raised:
            read_fragment_bytes(tmp_path / "f.json")
        return f"{raised.value.stage}: {raised.value}"

    waited, found = call_beside_fifo(tmp_path / "f.json", refused)
    assert not waited and found == ["read: not a regular file"]


@pytest.mark.skipif(not os.path.exists(os.devnull), reason="no null device")
def test_a_fragment_that_is_a_device_is_not_read() -> None:
    with pytest.raises(FragmentReadError) as raised:
        read_fragment_bytes(Path(os.devnull))
    assert raised.value.stage == "read"
