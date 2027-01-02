# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2027-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The cap on the number of values of a JSON document, on each surface that
reads an SBOM or an ID registry, or embeds an SBOM.

See also: tests/cli/test_cli_fragment_over_cap.py and
tests/assemble/test_embedded_sbom_over_cap.py (the caps in bytes).
"""

from __future__ import annotations

import io
import itertools
import json
import zipfile
from pathlib import Path

import pytest

from pitloom import _embed_stale
from pitloom._wheel_sbom_location import find_embedded_sbom
from pitloom.assemble.spdx3._fragments_read import read_fragment_bytes
from pitloom.core import given_file
from pitloom.core.given_file import json_values_cap, read_given_bytes
from pitloom.embed import embed_sbom_in_wheel
from pitloom.messages import CodedValueError, code_of
from pitloom.messages.files import SBOM_USE
from pitloom.messages.fragments import FragmentReadError
from pitloom.messages.wheels import WheelRefused
from pitloom.plugins import hatch
from tests._wheel_fixtures import DIST_INFO, make_wheel, run_cli, spdx3_sbom

pytestmark = pytest.mark.platform

_SBOM = spdx3_sbom()
_VALUES = sum(_SBOM.count(mark) for mark in (b",", b":", b"[", b"{"))
_MEMBER = f"{DIST_INFO}/sboms/demo.spdx3.json"


def _why(limit: int) -> str:
    return f"larger than the {limit}-value JSON-document cap"


@pytest.fixture(name="over")
def _over(monkeypatch: pytest.MonkeyPatch) -> str:
    """What is said of :data:`_SBOM`, now one value over the cap."""
    monkeypatch.setattr(given_file, "JSON_MAX_VALUES", _VALUES - 1)
    return _why(_VALUES - 1)


def _count(value: object) -> int:
    """The values of *value*, itself and a name of a member included."""
    if isinstance(value, dict):
        return 1 + sum(1 + _count(each) for each in value.values())
    if isinstance(value, list):
        return 1 + sum(map(_count, value))
    return 1


@pytest.mark.parametrize("as_text", [False, True], ids=["bytes", "text"])
def test_the_count_is_never_under_the_values_of_a_container(
    monkeypatch: pytest.MonkeyPatch, as_text: bool
) -> None:
    """Each mark counts: of every document of up to four of these parts."""
    parts: list[object] = [0, "", [], {}, [0, 0], {"a": 0, "b": [{}]}]
    seen = set()
    for size in range(5):
        for some in itertools.product(parts, repeat=size):
            for whole in (list(some), dict(zip("abcd", some, strict=False))):
                text = json.dumps(whole, separators=(",", ":"))
                # The one value of a document that is no container has no mark.
                least = _count(whole) - 1
                marks = sum(map(text.count, ",:[{"))
                assert marks >= least
                limit = marks - 1
                if limit < 0 or len(text) <= limit:
                    continue
                document = text if as_text else text.encode()
                monkeypatch.setattr(given_file, "JSON_MAX_VALUES", marks)
                assert json_values_cap(document) is None
                monkeypatch.setattr(given_file, "JSON_MAX_VALUES", limit)
                cap = json_values_cap(document)
                assert cap is not None and cap.reason == _why(limit)
                seen.add(marks)
    assert len(seen) > 10


def test_a_document_at_the_cap_is_read_and_embedded(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(given_file, "JSON_MAX_VALUES", _VALUES)
    file = tmp_path / "a.json"
    file.write_bytes(_SBOM)
    assert read_given_bytes(file, kind="SBOM file", use=SBOM_USE) == _SBOM
    assert read_fragment_bytes(file) == _SBOM
    wheel = make_wheel(tmp_path)
    embed_sbom_in_wheel(wheel, _SBOM, sbom_filename="demo.spdx3.json")
    found = find_embedded_sbom(wheel)
    assert found is not None and found.data == _SBOM


def test_a_given_document_over_it_is_refused(tmp_path: Path, over: str) -> None:
    file = tmp_path / "a.json"
    file.write_bytes(_SBOM)
    with pytest.raises(CodedValueError) as given:
        read_given_bytes(file, kind="SBOM file", use=SBOM_USE)
    assert code_of(given.value) == "over-cap" and over in str(given.value)
    with pytest.raises(FragmentReadError) as fragment:
        read_fragment_bytes(file)
    assert fragment.value.stage == "read" and str(fragment.value) == over


@pytest.mark.parametrize("name", [None, "demo.spdx3.json"], ids=["found", "named"])
def test_an_embedded_sbom_over_it_is_refused(
    tmp_path: Path, over: str, name: str | None
) -> None:
    wheel = make_wheel(tmp_path, extra={_MEMBER: _SBOM})
    before = wheel.read_bytes()
    with pytest.raises(WheelRefused) as read:
        find_embedded_sbom(wheel, name)
    assert str(read.value) == (
        f"ARCHIVE='{wheel.name}' ENTRY='{_MEMBER}': {over}; archive refused"
    )
    with pytest.raises(WheelRefused) as stale:
        embed_sbom_in_wheel(wheel, b"{}", sbom_filename="other.spdx3.json")
    assert str(stale.value) == str(read.value) and wheel.read_bytes() == before


def test_none_over_it_is_embedded(
    tmp_path: Path, over: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    wheel = make_wheel(tmp_path)
    before = wheel.read_bytes()
    with pytest.raises(WheelRefused, match=over):
        embed_sbom_in_wheel(wheel, _SBOM, sbom_filename="demo.spdx3.json")
    assert wheel.read_bytes() == before
    staging = tmp_path / "s"
    staging.mkdir()
    monkeypatch.setattr(hatch, "mkdtemp", lambda prefix: str(staging))
    with pytest.raises(CodedValueError) as staged:
        # pylint: disable-next=protected-access
        hatch._stage_sbom_file(_SBOM.decode(), "demo.spdx3.json")
    assert code_of(staged.value) == "over-cap" and not staging.exists()
    assert str(staged.value) == f"FILE=demo.spdx3.json: {over}; not embedded"


def test_a_command_says_it_once(
    tmp_path: Path,
    over: str,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    wheel = make_wheel(tmp_path, extra={_MEMBER: _SBOM})
    status, out, err = run_cli(monkeypatch, capsys, "verify-wheel", wheel)
    said = [line for line in err if over in line]
    assert status == 1 and out == [f"WHEEL={wheel.name} STATUS=failed"]
    assert len(said) == 1 and said[0].endswith("[over-cap]")


def test_no_more_than_one_chunk_over_the_size_is_read(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(given_file, "FETCH_MAX_BYTES", 10)
    handle = io.BytesIO(b" " * 100_000)
    with pytest.raises(CodedValueError, match="larger than the 10-byte"):
        # pylint: disable-next=protected-access
        given_file._read_capped(handle, "a.json", SBOM_USE)
    assert handle.tell() < 10_000


@pytest.mark.parametrize(("most", "foreign"), [(_VALUES, False), (_VALUES - 1, True)])
def test_a_replaced_sbom_over_it_is_one_not_known_as_pitlooms(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, most: int, foreign: bool
) -> None:
    monkeypatch.setattr(given_file, "JSON_MAX_VALUES", most)
    monkeypatch.setattr(_embed_stale, "looks_like_pitloom_sbom", lambda _data: True)
    with zipfile.ZipFile(make_wheel(tmp_path, extra={_MEMBER: _SBOM})) as wheel:
        info = wheel.getinfo(_MEMBER)
        assert _embed_stale.replaces_foreign_sbom(wheel, info, b"{}") is foreign
