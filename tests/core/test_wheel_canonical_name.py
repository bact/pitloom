# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The canonical file name of a wheel, rebuilt from its ``METADATA`` and
``WHEEL``: never a path, never two lines, ``None`` where the metadata
cannot give one.

See also: tests/extract/scanner/test_scanner_source_outcome.py (the
container of a source outcome).
"""

from __future__ import annotations

import time
import zipfile
from pathlib import Path

import pytest
from packaging.version import Version

from pitloom.core import wheel_canonical_name as canonical_module
from pitloom.core import wheel_dist_info
from pitloom.core.wheel_canonical_name import (
    canonical_wheel_name,
    same_wheel_name,
    wheel_canonical_name,
)
from pitloom.core.wheel_dist_info import WheelRefused, wheel_members

pytestmark = pytest.mark.platform  # wheels on disk

_ANY = ("py3-none-any",)


@pytest.mark.parametrize(
    ("name", "version", "tags", "build", "expected"),
    [
        ("demo", "1.0", _ANY, None, "demo-1.0-py3-none-any.whl"),
        ("My.Pkg--x", "1.0.0", _ANY, None, "my_pkg_x-1.0.0-py3-none-any.whl"),
        ("demo", "1.0-rc1", _ANY, None, "demo-1.0rc1-py3-none-any.whl"),
        ("demo", "1.0", _ANY, "1abc", "demo-1.0-1abc-py3-none-any.whl"),
        ("demo", "1.0", ("PY3-None-ANY",), None, "demo-1.0-py3-none-any.whl"),
        ("demo", "1.0", ("py3-none-\u212any",), None, None),
        ("demo", "1.0+\u017f", _ANY, None, None),
        (
            "demo",
            "1.0",
            ("py3-none-any", "py2-none-any"),
            None,
            "demo-1.0-py2.py3-none-any.whl",
        ),
        (
            "demo",
            "2",
            ("cp313-abi3-linux_x86_64", "cp313-abi3-macosx_11_0_arm64"),
            None,
            "demo-2-cp313-abi3-linux_x86_64.macosx_11_0_arm64.whl",
        ),
        # Not the product of their parts: no compressed set names them.
        ("demo", "1.0", ("py2-none-any", "py3-abi3-any"), None, None),
        # A path, a line break, a control character, a dot segment.
        ("a/b", "1.0", _ANY, None, None),
        ("demo", "1.0\nx", _ANY, None, None),
        ("demo", "1.0", ("py3-none-any\x1b",), None, None),
        ("demo", "1.0", ("../x-none-any",), None, None),
        ("demo", "1.0", _ANY, "../1", None),
        (None, "1.0", _ANY, None, None),
        ("demo", None, _ANY, None, None),
        ("demo", "not a version", _ANY, None, None),
        ("demo", "1.0", (), None, None),
        ("demo", "1.0", ("py3-none",), None, None),
        ("demo", "1.0", ("py3-none-any",) * 257, None, None),
    ],
    ids=[
        "plain",
        "name",
        "version",
        "build",
        "tag-case",
        "kelvin-sign-tag",
        "long-s-version",
        "two-pythons",
        "two-platforms",
        "not-a-product",
        "slash",
        "newline",
        "control",
        "dot-segment",
        "bad-build",
        "no-name",
        "no-version",
        "bad-version",
        "no-tag",
        "short-tag",
        "too-many-tags",
    ],
)
def test_the_name_or_none(
    name: str | None,
    version: str | None,
    tags: tuple[str, ...],
    build: str | None,
    expected: str | None,
) -> None:
    found = canonical_wheel_name(name, version, tags, build)
    assert found == expected
    if found is not None:
        assert not set("/\\\n") & set(found)


def _zip(path: Path, members: dict[str, bytes]) -> Path:
    with zipfile.ZipFile(path, "w") as archive:
        for name, data in members.items():
            archive.writestr(zipfile.ZipInfo(name, (2020, 1, 1, 0, 0, 0)), data)
    return path


_METADATA = b"Metadata-Version: 2.1\nName: Demo\nVersion: 1.0\n\nbody\n"
_WHEEL = b"Wheel-Version: 1.0\nTag: py3-none-any\nBuild: 7\n"


@pytest.mark.parametrize(
    ("members", "expected"),
    [
        (
            {"d-1.0.dist-info/METADATA": _METADATA, "d-1.0.dist-info/WHEEL": _WHEEL},
            "demo-1.0-7-py3-none-any.whl",
        ),
        ({"d-1.0.dist-info/METADATA": _METADATA}, None),
        ({"d-1.0.dist-info/WHEEL": _WHEEL}, None),
        ({"m.py": b""}, None),
        (
            {
                "a-1.0.dist-info/METADATA": _METADATA,
                "a-1.0.dist-info/WHEEL": _WHEEL,
                "b-1.0.dist-info/METADATA": _METADATA,
            },
            None,
        ),
    ],
    ids=["read", "no-wheel", "no-metadata", "no-dist-info", "two-dist-infos"],
)
def test_a_wheel_s_name_from_its_own_dist_info(
    tmp_path: Path, members: dict[str, bytes], expected: str | None
) -> None:
    path = _zip(tmp_path / "x.whl", members)
    with zipfile.ZipFile(path) as zf:
        found = wheel_canonical_name(zf, wheel_members(zf, path.name), path.name)
    assert found == expected


def test_a_wheel_member_over_the_header_cap_gives_none(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The ``WHEEL`` headers are read under the cap of every header block."""
    big = b"Wheel-Version: 1.0\nTag: py3-none-any\nX: " + b"a" * 200 + b"\n"
    members = {"d-1.0.dist-info/METADATA": _METADATA, "d-1.0.dist-info/WHEEL": big}
    path = _zip(tmp_path / "x.whl", members)
    monkeypatch.setattr(wheel_dist_info, "MAX_METADATA_BYTES", 150)
    with zipfile.ZipFile(path) as zf:
        assert wheel_canonical_name(zf, wheel_members(zf, path.name), path.name) is None


def test_an_unreadable_wheel_member_refuses_the_wheel(tmp_path: Path) -> None:
    members = {"d-1.0.dist-info/METADATA": _METADATA, "d-1.0.dist-info/WHEEL": _WHEEL}
    path = _zip(tmp_path / "x.whl", members)
    raw = bytearray(path.read_bytes())
    at = raw.find(b"Wheel-Version")
    raw[at : at + 5] = b"XXXXX"  # its CRC no longer matches
    path.write_bytes(bytes(raw))
    with zipfile.ZipFile(path) as zf, pytest.raises(WheelRefused):
        wheel_canonical_name(zf, wheel_members(zf, path.name), path.name)


def test_256_distinct_tags_are_counted_not_multiplied() -> None:
    """256 tags with distinct parts are no compressed set: found by
    counting, in well under a second (building their product would be
    16.7 million tuples)."""
    tags = tuple(f"p{n}-a{n}-l{n}" for n in range(256))
    start = time.monotonic()
    assert canonical_wheel_name("demo", "1.0", tags) is None
    assert time.monotonic() - start < 0.5


_PUBLISHED = "numpy-2.0.0-cp312-cp312-manylinux_2_17_x86_64.manylinux2014_x86_64.whl"
_REBUILT = "numpy-2.0.0-cp312-cp312-manylinux2014_x86_64.manylinux_2_17_x86_64.whl"


@pytest.mark.parametrize(
    ("given", "same"),
    [
        (_REBUILT, True),
        (_PUBLISHED, True),  # auditwheel's order: the same tag set
        ("NumPy-2.0-cp312-cp312-manylinux_2_17_x86_64.manylinux2014_x86_64.whl", True),
        (_PUBLISHED.replace("numpy", "numpi"), False),
        (_PUBLISHED.replace("2.0.0", "2.0.1"), False),
        (_PUBLISHED.replace("2.0.0-", "2.0.0-1-"), False),
        (_PUBLISHED.replace(".manylinux2014_x86_64", ""), False),
        ("x.whl", False),
        ("numpy-2.0.0.tar.gz", False),
        ("numpy-x y-cp312-cp312-any.whl", False),
        ("a/b-1.0-py3-none-any.whl", False),
        (
            "numpy-2.0.0-" + ".".join(f"p{n}" for n in range(300)) + "-none-any.whl",
            False,
        ),
    ],
    ids=[
        "itself",
        "tag-order",
        "name-and-version-spelling",
        "name",
        "version",
        "build",
        "tag-set",
        "not-a-wheel-name",
        "not-a-wheel",
        "bad-version",
        "bad-name",
        "too-many-tags",
    ],
)
def test_a_given_name_is_compared_as_the_ecosystem_does(given: str, same: bool) -> None:
    assert same_wheel_name(given, _REBUILT) is same


_DEMO = "demo-1.0-py3-none-any.whl"
_BUILT = "demo-1.0-7-py3-none-any.whl"


@pytest.mark.parametrize(
    ("given", "canonical", "same"),
    [
        (_BUILT, _BUILT, True),
        ("demo-1.0-07-py3-none-any.whl", _BUILT, True),
        ("demo-1.0-7a-py3-none-any.whl", _BUILT, False),
        ("demo-1.0-8-py3-none-any.whl", _BUILT, False),
        ("demo-1.0-x7-py3-none-any.whl", _BUILT, False),
        ("demo-1.0-PY3-None-Any.whl", _DEMO, True),
        ("demo-1.0-py3-none-\u212any.whl", "demo-1.0-py3-none-kny.whl", False),
        ("demo-1.0 -py3-none-any.whl", _DEMO, True),
        ("demo-v1.0-py3-none-any.whl", _DEMO, True),
    ],
    ids=[
        "build-both",
        "build-leading-zero",
        "build-rest",
        "build-number",
        "not-a-build",
        "tag-case",
        "kelvin-sign",
        "version-space",
        "version-v",
    ],
)
def test_build_tags_case_and_version_spellings(
    given: str, canonical: str, same: bool
) -> None:
    """As ``packaging`` reads a wheel file name: a build tag is its number
    then the rest (PEP 427 sorts ``07`` as ``7``), a tag lower-case, a
    version parsed (PEP 440: a trailing space and a ``v`` prefix are the
    same version); a name that is not ASCII is not a wheel name."""
    assert same_wheel_name(given, canonical) is same


class _OldVersion(Version):
    """A version as ``packaging`` before 26 can give it: its regular
    expression, compiled ``IGNORECASE``, lets U+017F through a local
    label."""

    def __str__(self) -> str:
        return "1.0+\u017f"


def test_a_version_not_ascii_gives_no_name(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(canonical_module, "parse_version", lambda _: _OldVersion("1"))
    assert canonical_wheel_name("demo", "1.0+s", _ANY) is None
