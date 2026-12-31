# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Files ``magika`` raises on take their extension's content type, and one
``WARNING:`` per scan names them; a ``magika`` that cannot start is
``library-unusable`` as one that cannot be imported is.

See also: tests/test_library_unusable_surfaces.py (the surfaces),
tests/extract/test_file_headers.py (``guess_content_type``).
"""

from __future__ import annotations

import gc
import logging
import sys
import weakref
from collections.abc import Callable, Iterator
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Any

import pytest

from pitloom.assemble.spdx3 import _deps_authors_file as deps_authors
from pitloom.core import _models_wheel
from pitloom.core._models_wheel_types import IncludedFile
from pitloom.core.content_type_failures import ContentTypeFailures
from pitloom.core.models import get_wheel_files
from pitloom.core.project import ProjectFile
from pitloom.extract._file_headers import _get_magika, guess_content_type
from pitloom.extract.remote.authors_file import AuthorsText
from pitloom.logging_config import CODE_ATTR
from pitloom.messages import CodedImportError

pytestmark = pytest.mark.platform

_LINE = (
    "required library failed on file content: magika: {error}; content types "
    "from file extensions: {files}"
)


# pylint: disable-next=too-few-public-methods
class _Magika:
    """Raises on content that starts with ``bad``, saying it; knows none
    of the rest."""

    def identify_bytes(self, data: bytes) -> Any:
        if data.startswith(b"bad"):
            raise RuntimeError(data.decode())
        return SimpleNamespace(
            output=SimpleNamespace(label="unknown", mime_type="x/y", is_text=False)
        )


@pytest.fixture(name="magika", autouse=True)
def fixture_magika(
    monkeypatch: pytest.MonkeyPatch,
) -> Iterator[Callable[[Callable[[], Any]], None]]:
    """``magika`` as :class:`_Magika`, or as the factory the test sets."""

    def install(factory: Callable[[], Any]) -> None:
        module = ModuleType("magika")
        monkeypatch.setattr(module, "Magika", factory, raising=False)
        monkeypatch.setitem(sys.modules, "magika", module)
        _get_magika.cache_clear()

    install(_Magika)
    yield install
    _get_magika.cache_clear()


@pytest.fixture(name="scan")
def fixture_scan(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Callable[..., list[ProjectFile]]:
    """Scan a project of the given files, each named ``pkg/<name>``."""

    def scan(
        files: dict[str, bytes], detector: str = "auto", project: str = "p"
    ) -> list[ProjectFile]:
        folder = tmp_path / project / "pkg"
        folder.mkdir(parents=True, exist_ok=True)
        for name, data in files.items():
            (folder / name).write_bytes(data)
        found = [IncludedFile(str(folder / name), f"pkg/{name}") for name in files]
        monkeypatch.setattr(
            _models_wheel, "_discover_included_files", lambda *_a, **_k: (found, _none)
        )
        _root, scanned, _cleanup = get_wheel_files(
            folder.parent, detect_content_type=True, content_type_detector=detector
        )
        return scanned

    return scan


def _none() -> None:
    """No cleanup."""


def _said(caplog: pytest.LogCaptureFixture) -> list[str]:
    records = [r for r in caplog.records if r.levelno >= logging.WARNING]
    assert all(getattr(r, CODE_ATTR) == "library-unusable" for r in records)
    return [r.getMessage() for r in records]


@pytest.mark.parametrize("detector", ["auto", "magika"])
def test_one_line_names_the_files_of_a_scan(
    scan: Callable[..., list[ProjectFile]],
    caplog: pytest.LogCaptureFixture,
    detector: str,
) -> None:
    """In name order, whatever the order they are read in; a file magika
    does not know (``ok.py``) is no failure."""
    files = scan(
        {"b.qqq": b"bad b", "ok.py": b"fine", "a.py": b"bad a"}, detector=detector
    )
    assert _said(caplog) == [_LINE.format(error="bad a", files="pkg/a.py, pkg/b.qqq")]
    assert [(f.content_type, f.content_type_method) for f in files] == [
        ("text/x-python", "extension_guess"),
        (None, None),
        ("text/x-python", "extension_guess"),
    ]


@pytest.mark.parametrize(("number", "more"), [(5, ""), (6, " and 1 more")])
def test_the_rest_after_five_files_are_counted(
    scan: Callable[..., list[ProjectFile]],
    caplog: pytest.LogCaptureFixture,
    number: int,
    more: str,
) -> None:
    scan({f"m{index}.py": b"bad" for index in range(number)})
    named = ", ".join(f"pkg/m{index}.py" for index in range(5))
    assert _said(caplog) == [_LINE.format(error="bad", files=named + more)]


def test_a_file_is_said_once_however_often_it_is_scanned(
    scan: Callable[..., list[ProjectFile]], caplog: pytest.LogCaptureFixture
) -> None:
    """Another project's file of the same name is another file."""
    for project in ("p", "p", "q"):
        scan({"a.py": b"bad"}, project=project)
    assert _said(caplog) == [_LINE.format(error="bad", files="pkg/a.py")] * 2


def test_an_error_is_kept_as_text() -> None:
    """Its traceback holds the bytes of the file: those of a whole wheel, when
    ``magika`` fails on each."""

    class Failed(RuntimeError):
        """One that takes a weak reference."""

    failures = ContentTypeFailures()
    exc = Failed("bad")
    kept = weakref.ref(exc)
    failures.add("a.txt", exc)
    del exc
    gc.collect()
    assert kept() is None


def test_a_file_that_ships_at_two_paths_is_named_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    (tmp_path / "a.py").write_bytes(b"bad")
    found = [IncludedFile(str(tmp_path / "a.py"), path) for path in ("a.py", "b.py")]
    monkeypatch.setattr(
        _models_wheel, "_discover_included_files", lambda *_a, **_k: (found, _none)
    )
    _root, files, _cleanup = get_wheel_files(tmp_path, detect_content_type=True)
    assert len(files) == 2
    assert _said(caplog) == [_LINE.format(error="bad", files="a.py")]


def test_text_of_a_name_or_an_error_stays_on_the_line(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A direct call, with no scan to say it later, says it at once."""
    found = guess_content_type(b"bad\n[forged]", "a\nb.py")
    assert found == ("text/x-python", "extension_guess")
    (line,) = _said(caplog)
    assert "\n" not in line and line.endswith(": 'a\\nb.py'")


@pytest.mark.parametrize("exc", [OSError("gone"), RuntimeError("gone")])
def test_a_magika_that_cannot_start_leaves_every_file_listed(
    scan: Callable[..., list[ProjectFile]],
    caplog: pytest.LogCaptureFixture,
    magika: Callable[[Callable[[], Any]], None],
    exc: Exception,
) -> None:
    started: list[None] = []

    def start() -> Any:
        started.append(None)
        raise exc

    magika(start)
    files = scan({"a.py": b"x", "b.py": b"y"})
    assert [f.content_type for f in files] == ["text/x-python"] * 2
    assert _said(caplog) == [
        "required library failed to import: magika: gone; content types from "
        "file extensions; reinstall pitloom[content-type]"
    ]
    assert len(started) == 1


def test_authors_files_of_a_run_are_one_line(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """The remote authors files of dependencies (``loom wheel``, ``loom
    env``), by their pages; outside a run each is said by itself."""
    monkeypatch.setattr(
        deps_authors, "fetch_authors_text", lambda *_a: AuthorsText(b"bad")
    )
    deps_authors.resolve_remote_authors_file.cache_clear()
    pages = [f"https://github.com/o/r{n}/blob/HEAD/AUTHORS.md" for n in range(3)]

    def ask(number: int) -> None:
        deps_authors.authors_file_in_run(
            f"https://github.com/o/r{number}", "AUTHORS.md", False, "auto"
        )

    with deps_authors.one_authors_run():
        ask(1)
        ask(0)
    ask(2)
    deps_authors.resolve_remote_authors_file.cache_clear()
    assert _said(caplog) == [
        _LINE.format(error="bad", files=", ".join(pages[:2])),
        _LINE.format(error="bad", files=pages[2]),
    ]


@pytest.mark.parametrize("detector", ["magika", "auto"])
def test_an_authors_file_is_not_typed_without_the_magika_asked_for(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    magika: Callable[[Callable[[], Any]], None],
    detector: str,
) -> None:
    """``loom wheel`` and ``loom env`` scan no file, so nothing before this
    asks for ``magika``; ``auto`` takes the extension's type."""

    def start() -> Any:
        raise OSError("gone")

    fetched: list[object] = []

    def fetch(*args: object) -> AuthorsText:
        fetched.append(args)
        return AuthorsText(b"Jane")

    magika(start)
    monkeypatch.setattr(deps_authors, "fetch_authors_text", fetch)
    deps_authors.resolve_remote_authors_file.cache_clear()
    ask = ("https://github.com/o/r", "AUTHORS.md", False, detector)
    if detector == "magika":
        with pytest.raises(CodedImportError) as caught:
            deps_authors.authors_file_in_run(*ask)
        assert getattr(caught.value, CODE_ATTR) == "library-unusable"
        assert not fetched and not _said(caplog)
    else:
        assert deps_authors.authors_file_in_run(*ask).content_type == "text/markdown"
        assert len(fetched) == len(_said(caplog)) == 1
    deps_authors.resolve_remote_authors_file.cache_clear()


def test_the_error_said_is_the_first_file_s_cut(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """By name, not by the order read; an error may be as long as it likes."""
    failures = ContentTypeFailures()
    for name in ("b", "a", "c"):
        failures.add(name, RuntimeError(name * 10_000))
    failures.say()
    assert _said(caplog) == [_LINE.format(error="a" * 500 + "...", files="a, b, c")]
