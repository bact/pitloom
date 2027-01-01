# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What a re-embed removes from ``.dist-info/sboms/``: a Pitloom SBOM of type
build or analyzed for the same name and version, and nothing else.

See also: test_embed_internals.py (the archive rewrite itself).
"""

from __future__ import annotations

import io
import json
import logging
import zipfile
from pathlib import Path

import pytest
from installer.sources import WheelFile

from pitloom._embed_stale import stale_sboms
from pitloom._embed_wheel import embed_sbom_in_wheel
from pitloom.embed import embed_wheel_sbom
from pitloom.logging_config import CODE_ATTR
from tests._wheel_fixtures import DIST_INFO, make_wheel, spdx3_sbom

from .conftest import _SAMPLE_SPDX3_JSON, _make_dummy_wheel, _spdx3_json_with_subject

_DIST = "stalepkg-1.0.0.dist-info/sboms/"
_NEW = _spdx3_json_with_subject("stalepkg", "1.0.0", pitloom_sbom_types=["build"])


@pytest.mark.parametrize(
    ("name", "version", "types", "removed"),
    [
        ("stalepkg", "1.0.0", ["build"], True),
        ("stalepkg", "1.0.0", ["analyzed", "deployed"], True),
        ("StalePkg", "1.0", ["build"], True),
        ("stalepkg", "1.0.0", ["design"], False),
        ("stalepkg", "1.0.0", [], False),
        ("otherpkg", "1.0.0", ["build"], False),
        ("stalepkg", "2.0.0", ["build"], False),
        ("stalepkg", None, ["build"], False),
    ],
    ids=[
        "build",
        "analyzed",
        "name-and-version-spelt-otherwise",
        "design",
        "no-type",
        "other-name",
        "other-version",
        "no-version",
    ],
)
def test_only_a_build_or_analyzed_sbom_of_the_wheel_is_replaced(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    name: str,
    version: str | None,
    types: list[str],
    removed: bool,
) -> None:
    wheel = _make_dummy_wheel(tmp_path, "stalepkg", "1.0.0")
    old = _spdx3_json_with_subject(name, version, pitloom_sbom_types=types)
    embed_sbom_in_wheel(wheel, old, sbom_filename="first.spdx3.json")
    with caplog.at_level(logging.WARNING):
        embed_sbom_in_wheel(wheel, _NEW, sbom_filename="second.spdx3.json")
    with zipfile.ZipFile(wheel) as zf:
        names = zf.namelist()
        record = zf.read("stalepkg-1.0.0.dist-info/RECORD").decode("utf-8")
    assert f"{_DIST}second.spdx3.json" in names
    assert (f"{_DIST}first.spdx3.json" not in names) is removed
    assert (f"{_DIST}first.spdx3.json" in record) is not removed
    assert len(caplog.messages) == (0 if removed else 1)
    if not removed:
        assert f"ENTRY='{_DIST}first.spdx3.json'" in caplog.messages[0]
        assert caplog.messages[0].endswith("; kept")
        assert getattr(caplog.records[0], CODE_ATTR) == "wheel-sbom-conflict/held"
    with WheelFile.open(wheel) as wf:
        wf.validate_record()


_KEPT = "not a build or analyzed one of this wheel's name and version; kept"
_NOT_COMPARABLE = "name or version cannot be compared with this wheel's; kept"


@pytest.mark.parametrize(
    ("wheel_id", "subject", "said"),
    [
        # The same text, or the same absence: the same wheel.
        (("demo", "2024-jan"), ("demo", "2024-jan"), None),
        (("demo", None), ("demo", None), None),
        (("demo", "UNKNOWN"), ("demo", None), None),
        ((None, "1.0"), ("unknown", "1.0"), None),
        ((None, None), (None, None), None),
        (("UNKNOWN", "1.0"), ("unknown", "1.0.0"), None),
        # Only one side can be told, or neither can be compared.
        ((None, "1.0"), ("demo", "1.0"), _NOT_COMPARABLE),
        (("demo", "1.0"), (None, "1.0"), _NOT_COMPARABLE),
        (("demo", None), ("demo", "1.0"), _NOT_COMPARABLE),
        (("demo", "2024-jan"), ("demo", "1.0"), _NOT_COMPARABLE),
        (("demo", "2024-jan"), ("demo", "2024-feb"), _NOT_COMPARABLE),
        # One part that differs decides, whatever the other is.
        (("demo", None), ("other", "1.0"), _KEPT),
        ((None, "1.0"), ("demo", "2.0"), _KEPT),
        # A project that is really called "unknown" is not every wheel.
        (("demo", "1.0"), ("unknown", "1.0"), _KEPT),
    ],
)
def test_a_wheel_with_no_comparable_identity_is_known_by_the_same_text(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    wheel_id: tuple[str | None, str | None],
    subject: tuple[str | None, str | None],
    said: str | None,
) -> None:
    old = spdx3_sbom(*subject, pitloom_types=["build"])
    wheel = make_wheel(tmp_path, sboms={"first.spdx3.json": old})
    with caplog.at_level(logging.WARNING):
        embed_sbom_in_wheel(
            wheel, _NEW, sbom_filename="second.spdx3.json", identity=wheel_id
        )
    with zipfile.ZipFile(wheel) as zf:
        kept = f"{DIST_INFO}/sboms/first.spdx3.json" in zf.namelist()
    assert kept is (said is not None)
    assert [m.rpartition(", ")[2] for m in caplog.messages if said == _KEPT] == (
        [_KEPT] if said == _KEPT else []
    )
    assert len(caplog.messages) == int(kept)
    assert all(m.endswith(str(said)) for m in caplog.messages)


def test_an_sbom_whose_subject_cannot_be_told_is_not_comparable(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    old = spdx3_sbom(pitloom_types=["build"]).replace(b"software_Package", b"Person")
    wheel = make_wheel(tmp_path, sboms={"first.spdx3.json": old})
    with caplog.at_level(logging.WARNING):
        embed_sbom_in_wheel(wheel, _NEW, sbom_filename="second.spdx3.json")
    (message,) = caplog.messages
    assert message.endswith(_NOT_COMPARABLE)


@pytest.mark.parametrize(
    "header",
    ["Name: demo\n", "Version: 1.0\n", "", "Name: demo\nVersion: 2024-jan\n"],
    ids=["no-version", "no-name", "neither", "not-pep-440"],
)
def test_an_embed_twice_leaves_one_sbom_whatever_the_metadata_states(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, header: str
) -> None:
    """The first SBOM is the one Pitloom itself generated for this wheel."""
    meta = {f"{DIST_INFO}/METADATA": f"Metadata-Version: 2.1\n{header}".encode()}
    wheel = make_wheel(tmp_path, extra=meta)
    for basename in ("first", "second"):
        embed_wheel_sbom(wheel, sbom_basename=basename)
    with zipfile.ZipFile(wheel) as zf:
        sboms = [n for n in zf.namelist() if "/sboms/" in n]
    assert sboms == [f"{DIST_INFO}/sboms/second.spdx3.json"]
    codes = [getattr(r, CODE_ATTR, "") for r in caplog.records]
    assert "wheel-sbom-conflict/held" not in codes


def test_a_sbom_not_made_by_pitloom_stays_silently(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    wheel = _make_dummy_wheel(tmp_path, "stalepkg", "1.0.0")
    foreign = _spdx3_json_with_subject("stalepkg", "1.0.0").replace("Pitloom", "x")
    embed_sbom_in_wheel(wheel, foreign, sbom_filename="first.spdx3.json")
    with caplog.at_level(logging.WARNING):
        embed_sbom_in_wheel(wheel, _NEW, sbom_filename="second.spdx3.json")
    with zipfile.ZipFile(wheel) as zf:
        assert f"{_DIST}first.spdx3.json" in zf.namelist()
    assert not caplog.messages


def test_the_sample_sbom_without_an_sbom_node_stays(tmp_path: Path) -> None:
    """The sample has a Pitloom agent but no ``software_Sbom``: no type, so
    it is not a build SBOM to replace."""
    wheel = _make_dummy_wheel(tmp_path, "stalepkg", "1.0.0")
    embed_sbom_in_wheel(wheel, _SAMPLE_SPDX3_JSON, sbom_filename="first.spdx3.json")
    embed_sbom_in_wheel(wheel, _NEW, sbom_filename="second.spdx3.json")
    with zipfile.ZipFile(wheel) as zf:
        assert f"{_DIST}first.spdx3.json" in zf.namelist()


def test_a_failed_chmod_is_one_warning(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    wheel = _make_dummy_wheel(tmp_path, "stalepkg", "1.0.0")

    def refuse(*_args: object, **_kwargs: object) -> None:
        raise PermissionError("denied")

    monkeypatch.setattr("pitloom._embed_wheel.os.chmod", refuse)
    with caplog.at_level(logging.WARNING):
        embed_sbom_in_wheel(wheel, _NEW)
    assert caplog.messages == [f"FILE={wheel.name}: file mode not restored; denied"]
    assert getattr(caplog.records[0], CODE_ATTR) == "file-unwritable/mode"


def test_a_held_sbom_of_an_in_memory_archive_is_said_and_never_crashes(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """An in-memory ``ZipFile`` has no ``filename``: the line still comes,
    naming the wheel as the caller gives it, not raising."""
    archive = "given-1.0.0-py3-none-any.whl"
    other = _spdx3_json_with_subject("otherpkg", "1.0.0", pitloom_sbom_types=["build"])
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as zf:
        zf.writestr(
            zipfile.ZipInfo(f"{_DIST}first.spdx3.json", (1980, 1, 1, 0, 0, 0)), other
        )
    with zipfile.ZipFile(buffer) as zf:
        assert zf.filename is None
        members = {info.filename: info for info in zf.infolist()}
        with caplog.at_level(logging.WARNING):
            stale = stale_sboms(
                zf,
                members,
                "stalepkg-1.0.0.dist-info/",
                f"{_DIST}second.spdx3.json",
                ("stalepkg", "1.0.0"),
                archive=archive,
            )
    assert stale == frozenset()
    (record,) = caplog.records
    assert getattr(record, CODE_ATTR) == "wheel-sbom-conflict/held"
    assert record.getMessage().startswith(f"ARCHIVE={archive!r} ")
    assert f"ENTRY='{_DIST}first.spdx3.json'" in record.getMessage()


@pytest.mark.parametrize("old", ["Stale-Pkg-1.0.0", "stale.pkg-1.0.0"])
def test_an_sbom_under_the_name_as_written_is_replaced(
    tmp_path: Path, old: str
) -> None:
    """One SBOM is left, named as the wheel is, where an earlier Pitloom named
    its own with the project's name as written."""
    subject = ("Stale-Pkg", "1.0.0")
    wheel = _make_dummy_wheel(tmp_path, "stale_pkg", "1.0.0")
    first, second = (
        _spdx3_json_with_subject(*subject, pitloom_sbom_types=[kind])
        for kind in ("build", "analyzed")
    )
    embed_sbom_in_wheel(wheel, first, sbom_filename=f"{old}.spdx3.json")
    embed_sbom_in_wheel(wheel, second, identity=subject)
    folder = "stale_pkg-1.0.0.dist-info/sboms/"
    with zipfile.ZipFile(wheel) as zf:
        held = [name for name in zf.namelist() if name.startswith(folder)]
        assert held == [f"{folder}stale_pkg-1.0.0.spdx3.json"]
        assert json.loads(zf.read(held[0])) == json.loads(second)
        assert old not in zf.read("stale_pkg-1.0.0.dist-info/RECORD").decode("utf-8")
    with WheelFile.open(wheel) as wf:
        wf.validate_record()


@pytest.mark.parametrize(
    "old", ["Stale-Pkg-1.0.0.spdx3.json", "stale.pkg-1.0.0.cdx.json"]
)
def test_another_tools_sbom_under_the_name_as_written_stays_and_is_said(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, old: str
) -> None:
    member = f"stale_pkg-1.0.0.dist-info/sboms/{old}"
    wheel = _make_dummy_wheel(tmp_path, "stale_pkg", "1.0.0")
    with zipfile.ZipFile(wheel, "a") as zf:
        zf.writestr(member, b"{}")
    embed_sbom_in_wheel(wheel, _NEW, identity=("Stale-Pkg", "1.0.0"))
    with zipfile.ZipFile(wheel) as zf:
        assert zf.read(member) == b"{}"
    (said,) = caplog.messages
    assert f"ENTRY='{member}': an SBOM of the same name in another" in said
