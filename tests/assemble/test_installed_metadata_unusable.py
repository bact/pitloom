# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""An installed dependency of a project whose metadata file cannot be read:
it stays in the SBOM, and one ``installed-metadata-unusable/package`` line names
the file and what the package lacks.

See also: tests/extract/test_env_left_out.py (``loom env``) and
tests/core/test_core_metadata_text.py (a text that is not UTF-8).
"""

from __future__ import annotations

import errno
import json
import logging
from collections.abc import Iterator
from contextlib import AbstractContextManager, contextmanager, nullcontext
from pathlib import Path
from typing import Any
from unittest import mock

import pytest

from pitloom import generate_project_sbom
from pitloom.core import core_metadata_text
from pitloom.core.internal_error import InternalError
from pitloom.core.path_confine import open_regular_file
from pitloom.core.wheel_dist_info import MAX_METADATA_HEADERS
from pitloom.extract import installed_headers
from pitloom.messages.metadata import (
    METADATA_HEADERS_OVER_CAP,
    METADATA_NO_NAME,
    METADATA_NOT_UTF8,
    warn_dependency_metadata_unread,
)
from tests._code_records import coded
from tests._unreadable import refused

pytestmark = pytest.mark.platform

_CODE = "installed-metadata-unusable/package"
_WHOLE = b"""Metadata-Version: 2.1
Name: Loom.Dep
Version: 1.0
License-Expression: MIT
"""
_REFUSED = "could not be opened"
_NO_VERSION = "without a version, licence or authors from it"
_VERSION_ONLY = "without a licence or authors from it"


def _install(site: Path, content: bytes | None, info: str) -> Path:
    """The metadata file of an installed ``loom-dep`` holding *content*
    (``None``: not there)."""
    file = site / info / ("METADATA" if info.endswith("dist-info") else "PKG-INFO")
    file.parent.mkdir(parents=True)
    if content is not None:
        file.write_bytes(content)
    return file


def _graph(tmp_path: Path, *dependencies: str) -> list[dict[str, Any]]:
    project = tmp_path / "p"
    project.mkdir()
    (project / "demo.py").write_text("", encoding="utf-8")
    (project / "pyproject.toml").write_text(
        '[build-system]\nrequires = ["hatchling"]\n'
        'build-backend = "hatchling.build"\n[project]\nname = "demo"\n'
        f'version = "1"\ndependencies = {json.dumps(dependencies)}\n',
        encoding="utf-8",
    )
    graph: list[dict[str, Any]] = json.loads(
        generate_project_sbom(project, offline=True)
    )["@graph"]
    return [e for e in graph if e["type"] == "software_Package"]


def test_metadata_of_another_package_gives_no_detail_and_is_said(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Named twice and on the path twice, said once; nothing is taken of it."""
    stated = _WHOLE.replace(b"Loom.Dep", b"notloom\x1b").replace(b"1.0", b"2.0")
    _install(tmp_path / "site", stated, "loom_dep-1.0.dist-info")
    monkeypatch.syspath_prepend(str(tmp_path / "site"))
    monkeypatch.syspath_prepend(str(tmp_path / "site"))
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        packages = _graph(tmp_path, "Loom_Dep", "loom-dep>=0")
    (package,) = [p for p in packages if p["name"] == "loom-dep"]
    assert "software_packageVersion" not in package
    assert "installed metadata" not in package.get("comment", "")
    assert [one for one in coded(caplog) if one[0] != "dependency-pin-conflict"] == [
        (
            "installed-metadata-unusable/name",
            f"DIR={tmp_path / 'site' / 'loom_dep-1.0.dist-info'}: named for "
            "loom_dep 1.0, its metadata states 'notloom\\x1b 2.0'; nothing is taken "
            "for loom-dep",
        )
    ]


@contextmanager
def _failing(file: Path, code: int) -> Iterator[None]:
    """Each read of *file* ends in the errno *code*, as a looped link
    (``ELOOP``) or a bad disk (``EIO``) does; ``importlib.metadata`` lets
    these through."""
    real, regular = Path.open, open_regular_file

    def opened(self: Path, *args: Any, **kwargs: Any) -> Any:
        if self == file:
            raise OSError(code, "no", str(self))
        return real(self, *args, **kwargs)

    def opened_regular(path: Path) -> Any:
        if path == file:
            raise OSError(code, "no", str(path))
        return regular(path)

    with (
        mock.patch.object(Path, "open", opened),
        mock.patch.object(installed_headers, "open_regular_file", opened_regular),
        mock.patch.object(core_metadata_text, "open_regular_file", opened_regular),
    ):
        yield


#: What the file holds, how the read of it ends, and what the line says is
#: wrong with it: ``None`` for no line.
_FILES: dict[str, tuple[bytes | None, int | None, str | None]] = {
    "refused": (_WHOLE, errno.EACCES, _REFUSED),
    "looped": (_WHOLE, errno.ELOOP, _REFUSED),
    "bad-disk": (_WHOLE, errno.EIO, _REFUSED),
    "missing": (None, None, "no such file"),
    "empty": (b"", None, METADATA_NO_NAME),
    "over-cap": (
        _WHOLE + b"X: y\n" * MAX_METADATA_HEADERS,
        None,
        METADATA_HEADERS_OVER_CAP,
    ),
    "over-cap-not-utf8": (
        _WHOLE.replace(b"1.0", b"1.0\nX: \xff") + b"X: y\n" * MAX_METADATA_HEADERS,
        None,
        METADATA_HEADERS_OVER_CAP,
    ),
    "blank-lines": (b"\n\n", None, None),
    "no-name": (_WHOLE.replace(b"Name: Loom.Dep", b"Summary: x"), None, None),
    "no-version": (_WHOLE.replace(b"Version: 1.0", b"Summary: x"), None, None),
    "blank-version": (_WHOLE.replace(b"Version: 1.0", b"Version: "), None, None),
    "whole": (_WHOLE, None, None),
}


@pytest.mark.parametrize("info", ["loom_dep-1.0.dist-info", "loom_dep.egg-info"])
@pytest.mark.parametrize("dependency", ["Loom_Dep>=1", "loom-dep==1.0"])
@pytest.mark.parametrize("case", _FILES)
def test_a_dependency_is_kept_and_what_it_lacks_is_said(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    case: str,
    dependency: str,
    info: str,
) -> None:
    """Named twice, said once, whether or not a pin gives the version."""
    content, code, why = _FILES[case]
    file = _install(tmp_path / "site", content, info)
    monkeypatch.syspath_prepend(str(tmp_path / "site"))
    ends: AbstractContextManager[Any] = nullcontext()
    if code == errno.EACCES:
        ends = refused(file, monkeypatch)
    elif code is not None:
        ends = _failing(file, code)
    with ends:
        packages = _graph(tmp_path, dependency, f"{dependency}; python_version > '3'")
    (found,) = [p for p in packages if p["name"].lower().startswith("loom")]
    pinned = "==" in dependency
    known = pinned or case in ("whole", "no-name")
    assert found.get("software_packageVersion") == ("1.0" if known else None)
    # Its one line is that it has no headers, of another code.
    assert len(caplog.records) == (case == "blank-lines" or why is not None)
    lacks = _VERSION_ONLY if pinned else _NO_VERSION
    said = [one for one in coded(caplog) if one[0] != "text-malformed/no-headers"]
    assert said == (
        []
        if why is None
        else [
            (
                _CODE,
                f"FILE={file}: metadata of an installed package: {why}; "
                f"the package is kept {lacks}",
            )
        ]
    )


def test_a_problem_that_is_not_an_unread_file_is_a_programming_error() -> None:
    with pytest.raises(InternalError):
        warn_dependency_metadata_unread(
            logging.getLogger("x"),
            file="f",
            problem=METADATA_NOT_UTF8,
            version_known=True,
        )
