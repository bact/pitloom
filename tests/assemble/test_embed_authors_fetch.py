# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""``content_type_detector`` decides whether the remote authors file is fetched.

A dependency whose author is "and others (see AUTHORS.txt)" has its authors
file fetched from the repository host, unless ``content_type_detector`` is
``extension`` (stdlib-only, no detector needing the content) or the run is
offline. The method
reaches that decision only through the assembler, so a surface that drops it
fetches anyway.

No real network access: the HTTP client's opener is replaced and records
every request (tests/_fake_opener.py). See
:mod:`tests.assemble.test_embed_build_seam` for the argument-level
counterpart, and :mod:`tests.assemble.embed_surfaces_shared`
for the surfaces run here.
"""

from __future__ import annotations

import http.client
from collections.abc import Iterator
from pathlib import Path
from urllib.error import URLError

import pytest

from pitloom.assemble import generate_wheel_sbom
from pitloom.assemble.spdx3._deps_authors_file import resolve_remote_authors_file
from pitloom.core.creation import CreationMetadata
from tests._fake_opener import answer, fake_opener
from tests.assemble._run_record import run_settings, without_run_record
from tests.assemble.conftest import _FakeMetadata, _make_dummy_wheel
from tests.assemble.embed_surfaces_shared import (
    RUNNERS,
    config_toml,
    demo_wheel,
    run_cli,
)

_AUTHORS_HOST = "raw.githubusercontent.com"
_AUTHORS_URL = f"https://{_AUTHORS_HOST}/example/fakedep/HEAD/AUTHORS.txt"


@pytest.fixture(autouse=True)
def _fresh_authors_cache() -> Iterator[None]:
    """The fetch is memoised per process: a hit from an earlier test would
    hide a fetch that should have happened."""
    resolve_remote_authors_file.cache_clear()
    yield
    resolve_remote_authors_file.cache_clear()


@pytest.fixture(name="requests")
def _requests_fixture(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Record every URL opened and serve the authors host. The refusal of
    any other host is a backstop: ``tests/conftest.py`` already stubs the
    PyPI lookup, so nothing else is expected to reach the opener."""

    def serve(url: str) -> http.client.HTTPResponse:
        if _AUTHORS_HOST not in url:
            raise URLError("blocked in test")
        return answer(b"Jane Doe\n")

    return fake_opener(monkeypatch, serve).urls


@pytest.fixture(autouse=True)
def _installed_dependency(monkeypatch: pytest.MonkeyPatch) -> None:
    """``fakedep`` 1.0 is "installed", authored by "and others"."""
    meta = _FakeMetadata(
        {"Version": "1.0", "Author": "and others (see AUTHORS.txt)"},
        project_urls=["Repository, https://github.com/example/fakedep"],
    )
    monkeypatch.setattr(
        "pitloom.assemble.spdx3.deps_installed.get_pkg_metadata", lambda _name: meta
    )


_CASES = [
    # (config method, per-run override, expected authors-file fetches)
    # "auto" is the control: it proves the fixture reaches the fetch at all.
    pytest.param((None, None, 1), id="default-fetches"),
    pytest.param(("extension", None, 0), id="config-extension"),
    pytest.param((None, "extension", 0), id="override-extension"),
    pytest.param(("auto", "extension", 0), id="override-extension-beats-auto"),
    pytest.param(("extension", "auto", 1), id="override-auto-beats-extension"),
]


@pytest.mark.parametrize("surface", sorted(RUNNERS))
@pytest.mark.parametrize("case", _CASES)
def test_authors_file_fetch_follows_content_type_detector(
    surface: str,
    case: tuple[str | None, str | None, int],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    requests: list[str],
) -> None:
    config, override, expected = case
    RUNNERS[surface](
        tmp_path, monkeypatch, config_toml(config, None), override, None, offline=False
    )
    fetched = [url for url in requests if _AUTHORS_HOST in url]
    assert fetched == [_AUTHORS_URL] * expected


@pytest.mark.usefixtures("requests")
def test_two_detectors_give_two_sboms_and_two_run_records(tmp_path: Path) -> None:
    """The detector acts on the authors file with no content type detected."""
    wheel = demo_wheel(tmp_path)
    fixed = CreationMetadata(creation_datetime="2026-01-01T00:00:00Z")
    auto, extension = (
        generate_wheel_sbom(
            wheel, content_type_detector=detector, creation_metadata=fixed
        )
        for detector in ("auto", "extension")
    )
    assert without_run_record(auto) != without_run_record(extension)
    one, two = run_settings(auto), run_settings(extension)
    assert one["content_type_detection"] == two["content_type_detection"] == "off"
    assert {k for k in one if one[k] != two[k]} == {"content_type_detector"}


def test_the_wheels_of_one_command_are_one_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Five wheels, each of a dependency with an authors file of its own; the
    host gives no answer: three fetches, and one line for the other two."""

    def refuse(_url: str) -> http.client.HTTPResponse:
        raise URLError(ConnectionRefusedError("refused"))

    def metadata(name: str) -> _FakeMetadata:
        return _FakeMetadata(
            {"Version": "1.0", "Author": "and others (see AUTHORS.txt)"},
            project_urls=[f"Repository, https://github.com/example/{name}"],
        )

    monkeypatch.setattr(
        "pitloom.assemble.spdx3.deps_installed.get_pkg_metadata", metadata
    )
    opener = fake_opener(monkeypatch, refuse)
    monkeypatch.chdir(tmp_path)
    wheels = [
        _make_dummy_wheel(tmp_path / "dist", f"demo{n}", requires_dist=(f"dep{n}==1",))
        for n in range(5)
    ]
    run_cli(["embed-wheel", *map(str, wheels), "--no-offline"], monkeypatch)
    assert len([url for url in opener.urls if _AUTHORS_HOST in url]) == 3
    said = capsys.readouterr().err
    assert said.count("stopped asking, authors files not read: 2") == 1
