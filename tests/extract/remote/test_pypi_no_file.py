# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What is said when a PyPI release has no usable file: the release skipped
for the one read (``release-unpinned``), and the refusal that names another
command only when that command would find a file
(``release-file-not-found``); on the library, and on the command line.

See also: tests/extract/remote/test_pypi_select.py (which release is
skipped), tests/extract/remote/test_pypi_fetch.py (the lines themselves).
"""

from __future__ import annotations

import logging
from collections.abc import Iterator, Sequence
from pathlib import Path

import pytest

from pitloom.assemble import generate
from pitloom.extract.remote.errors import RemoteSourceError
from pitloom.extract.remote.pypi import SDIST, WHEEL, fetch_pypi_file
from pitloom.messages import code_of, trusted_message
from tests._fake_pypi_server import Dist, FakePypi, publish
from tests._git_say_repos import printed
from tests.assemble._pypi_dists import PAGE, wheel_bytes
from tests.cli._pypi_cli import assert_clean_stderr, pinned_fake, run

pytestmark = pytest.mark.loopback

_WHEEL = "x-1.0-py3-none-any.whl"
_OTHER = "x-1.0-cp313-cp313-win_arm64.whl"
_SDIST = "x-1.0.tar.gz"
_URL = f"{PAGE}x/1.0/"
_ELSEWHERE = "https://files.example/x"


@pytest.fixture(name="fake")
def _fake(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Iterator[FakePypi]:
    yield from pinned_fake(monkeypatch, tmp_path)


_NO_VERSION = "no version given"
_STABLE = (
    f"{_NO_VERSION}; using the latest stable release with a usable file that is "
    "not yanked"
)
_PRERELEASE = (
    f"{_NO_VERSION} and no stable release has a usable file that is not yanked; "
    "using the newest pre-release that has one"
)
_YANKED = (
    f"{_NO_VERSION} and every release with a usable file is yanked; using the "
    "newest of them (yanked: bad)"
)


@pytest.mark.parametrize(
    ("version", "yanked", "level", "code", "text"),
    [
        ("1.0", False, "INFO", "release-unpinned", _STABLE),
        ("1.0b1", False, "INFO", "release-unpinned/prerelease", _PRERELEASE),
        ("1.0", True, "WARNING", "release-unpinned/yanked", _YANKED),
    ],
    ids=["stable", "prerelease", "yanked"],
)
@pytest.mark.parametrize("skipped", [None, "9.0", "9.0\n"])
# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def test_a_release_skipped_for_the_one_read_is_named(
    fake: FakePypi,
    version: str,
    yanked: bool,
    level: str,
    code: str,
    text: str,
    skipped: str | None,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Only when there is one; its key, which a parser accepts with a line
    break at its end, stays on the line."""
    read = Dist(f"x-{version}.tar.gz", yanked=yanked, reason="bad")
    releases: dict[str, Sequence[Dist]] = {version: [read]}
    if skipped is not None:
        releases[skipped] = [Dist("x-9.0.tar.gz", sha256=None)]
    publish(fake, "x", releases)
    with caplog.at_level(logging.INFO, logger="pitloom"):
        with fetch_pypi_file(f"{PAGE}x/", kind=SDIST) as got:
            assert got.version == version
    said = printed(caplog)[0]
    assert len(printed(caplog)) == 1
    if skipped is not None:
        shown = "9.0" if skipped == "9.0" else "'9.0\\n'"
        text += f"; skipped {shown} (no usable file)"
    assert said == f"{level}: PYPI=x VERSION={version}: {text} [{code}]"
    found = trusted_message(said)
    assert found is not None and found.code == code


_READABLE = [Dist(_WHEEL), Dist(_SDIST)]


@pytest.mark.parametrize(
    ("kind", "files", "code", "text"),
    [
        (
            WHEEL,
            [Dist(_SDIST)],
            "release-file-not-found",
            f"the release has no wheel; generate_pypi_sbom('{_URL}', "
            "kind='sdist') reads its sdist",
        ),
        (
            WHEEL,
            [],
            "release-file-not-found",
            "the release has no wheel, and no sdist Pitloom can read",
        ),
        (
            WHEEL,
            [Dist(_SDIST, sha256=None)],
            "release-file-not-found",
            "the release has no wheel, and no sdist Pitloom can read",
        ),
        (
            WHEEL,
            [Dist(_SDIST, url=_ELSEWHERE)],
            "release-file-not-found",
            "the release has no wheel, and no sdist Pitloom can read",
        ),
        (
            WHEEL,
            [Dist(_OTHER)],
            "release-file-not-found/compatible-wheel",
            f"no wheel matches this Python and platform (wheels: {_OTHER}), and "
            "the release has no sdist Pitloom can read",
        ),
        (
            SDIST,
            [Dist(_WHEEL)],
            "release-file-not-found/sdist",
            f"the release has no sdist; generate_pypi_sbom('{_URL}') reads a wheel",
        ),
        (
            SDIST,
            [Dist(_OTHER)],
            "release-file-not-found/sdist",
            "the release has no sdist, and no wheel Pitloom can read on this "
            "Python and platform",
        ),
        (
            SDIST,
            [],
            "release-file-not-found/sdist",
            "the release has no sdist, and no wheel Pitloom can read on this "
            "Python and platform",
        ),
    ],
    ids=[
        "sdist",
        "no-file",
        "sdist-without-digest",
        "sdist-elsewhere",
        "other-platform",
        "wheel",
        "wheel-of-another-platform",
        "no-file-for-project",
    ],
)
# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def test_a_refusal_names_a_command_only_when_it_finds_a_file(
    fake: FakePypi,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    kind: str,
    files: list[Dist],
    code: str,
    text: str,
) -> None:
    publish(fake, "x", {"1.0": files})
    with pytest.raises(RemoteSourceError) as raised:
        with fetch_pypi_file(_URL, kind=kind):
            pytest.fail("no file to read")
    assert str(raised.value) == f"PYPI=x VERSION=1.0: {text}"
    assert code_of(raised.value) == code
    command = "wheel" if kind == WHEEL else "project"
    assert run(monkeypatch, tmp_path, command, _URL) == 1
    err = capsys.readouterr().err
    said = [
        ("generate_pypi_sbom('" + _URL + "', kind='sdist')", f"'loom project {_URL}'"),
        ("generate_pypi_sbom('" + _URL + "')", f"'loom wheel {_URL}'"),
    ]
    for call, line in said:
        text = text.replace(call, line)
    assert f"PYPI=x VERSION=1.0: {text} [{code}]" in err
    assert_clean_stderr(err)


@pytest.mark.parametrize("surface", ["cli", "library"])
@pytest.mark.parametrize("sdist", [True, False], ids=["both", "wheel-only"])
def test_generate_names_the_sdist_only_when_there_is_one(
    fake: FakePypi,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capfd: pytest.CaptureFixture[str],
    surface: str,
    sdist: bool,
) -> None:
    name = "demo-3.0-py3-none-any.whl"
    files = [Dist(name, wheel_bytes(version="3.0"))]
    files += [Dist("demo-3.0.tar.gz")] if sdist else []
    publish(fake, "demo", {"3.0": files})
    url = f"{PAGE}demo/3.0/"
    if surface == "cli":
        assert run(monkeypatch, tmp_path, "generate", url, "-o", "x.json") == 0
    else:
        generate(url, output_path=tmp_path / "x.json")
    err = capfd.readouterr().err
    assert (tmp_path / "x.json").is_file()
    assert ("reads the sdist [file-ambiguous]" in err) is sdist, err
