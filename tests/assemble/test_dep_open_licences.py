# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The line that counts the dependencies whose licence is left open."""

from __future__ import annotations

import logging
import re
from collections.abc import Callable
from pathlib import Path

import pytest

from pitloom.__main__ import main
from pitloom.assemble import generate_project_sbom
from pitloom.assemble.spdx3._dep_open_licences import note_open_licence, one_run
from pitloom.core.creation import CreationMetadata
from pitloom.core.document import DocumentModel
from pitloom.core.internal_error import InternalError
from pitloom.core.licence_settings import LicenceSettings
from pitloom.core.project import ProjectMetadata
from pitloom.extract._license_root import RootLicence, RootLicences
from pitloom.messages import FIELDS
from tests._assembling import build, build_deployed
from tests._license_graph import hook_metadata
from tests._root_licence import MIT_TEXT, write_wheel

pytestmark = [pytest.mark.platform, pytest.mark.usefixtures("licenseid_db_path")]

_OWN = b"Acme terms. You shall pay Ann a fee each year for each seat you use.\n" * 9
_MIT = "License-Expression: MIT\n"
_POINTER = (
    b"version https://git-lfs.github.com/spec/v1\noid sha256:"
    + b"0" * 64
    + b"\nsize 12\n"
)
_READ = LicenceSettings(read_dependency_files=True)
_Files = dict[str, bytes]
#: Each dependency, whether it is counted, and whether it is in conflict.
_DEPENDENCIES: dict[str, tuple[str, _Files, bool, bool]] = {
    "differs": ("License: MIT\n", {"LICENSE": b"GPL\n"}, True, True),
    "own-words": ("License: MIT\n", {"LICENSE": _OWN}, True, False),
    "pointer": ("License: MIT\n", {"LICENSE": _POINTER}, True, False),
    "changed": (
        "License: MIT\n",
        {"LICENSE": MIT_TEXT.replace(b"free of charge", b"for a fee of ten coins")},
        True,
        False,
    ),
    # two reasons
    "twice": ("License: MIT\n", {"LICENSE": b"GPL\n", "COPYING": _POINTER}, True, True),
    "agrees": ("License: MIT\n", {"LICENSE": MIT_TEXT}, False, False),
    "silent": ("", {}, False, False),
    "placeholder": ("License: UNKNOWN\n", {}, False, False),
    "proprietary": ("License: Proprietary\n", {}, False, False),
    "its-own": ("", {"LICENSE": _OWN}, True, False),
}


def _installed(tmp: Path, names: list[str]) -> Path:
    """A project that depends on *names*, each installed in the folder ``s``."""
    for name in names:
        headers, files, *_ = _DEPENDENCIES[name]
        info = tmp / "s" / f"{name.replace('-', '_')}-1.0.dist-info"
        (info / "licenses").mkdir(parents=True)
        listed = "".join(f"License-File: {one}\n" for one in files)
        text = f"Metadata-Version: 2.4\nName: {name}\nVersion: 1.0\n{headers}{listed}"
        (info / "METADATA").write_bytes(text.encode())
        for one, data in files.items():
            (info / "licenses" / one).write_bytes(data)
        record = [f"{info.name}/METADATA,,", f"{info.name}/RECORD,,"]
        record += [f"{info.name}/licenses/{one},," for one in files]
        (info / "RECORD").write_bytes("\n".join(record).encode())
    (tmp / "p" / "demo").mkdir(parents=True)
    (tmp / "p" / "demo" / "__init__.py").write_bytes(b"")
    (tmp / "p" / "pyproject.toml").write_text(
        '[build-system]\nrequires = ["hatchling"]\nbuild-backend = "hatchling.build"\n'
        '[project]\nname = "demo"\nversion = "1.0"\nlicense = "MIT"\n'
        f"dependencies = {[f'{name}==1.0' for name in names]}\n",
        encoding="utf-8",
    )
    return tmp / "p"


def _library(root: Path, _names: list[str]) -> None:
    generate_project_sbom(root, offline=True, read_dependency_license_files=True)


def _hook(root: Path, _names: list[str]) -> None:
    doc = DocumentModel(
        project=hook_metadata(root), creation_metadata=CreationMetadata()
    )
    build(doc, offline=True, licence_settings=_READ)


def _env(_root: Path, names: list[str]) -> None:
    doc = DocumentModel(
        project=ProjectMetadata(name="env", version="0"),
        creation_metadata=CreationMetadata(),
    )
    each = [{"key": n, "package_name": n, "installed_version": "1.0"} for n in names]
    tree = [{"package": one} for one in each]
    build_deployed(doc, tree, offline=True, licence_settings=_READ)


def _loom(monkeypatch: pytest.MonkeyPatch, *args: str) -> int:
    options = ["--offline", "--read-dependency-license-files"]
    monkeypatch.setattr("sys.argv", ["loom", *args, *options])
    return main()


def _counts(lines: list[str]) -> list[str]:
    return [one for one in lines if "licence left open" in one]


@pytest.mark.parametrize("route", [_library, _hook, _env])
@pytest.mark.parametrize(
    ("names", "want"),
    [
        (list(_DEPENDENCIES), "for 6 dependencies, 2 of them in conflict"),
        (["own-words", "pointer", "agrees"], "for 2 dependencies"),
        (["differs", "silent"], "for 1 dependency, in conflict"),
        (["changed"], "for 1 dependency"),
        (["agrees", "silent", "placeholder", "proprietary"], None),
    ],
    ids="all none-in-conflict one-in-conflict one none".split(),
)
def test_the_count_of_a_run(
    route: Callable[[Path, list[str]], None],
    names: list[str],
    want: str | None,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    root = _installed(tmp_path, names)
    monkeypatch.syspath_prepend(str(tmp_path / "s"))
    with caplog.at_level(logging.INFO, logger="pitloom"):
        route(root, names)
    want_lines = [] if want is None else [f"licence left open {want}"]
    assert _counts(caplog.messages) == want_lines


_NAMED = re.compile(r"(?:PACKAGE=|FILE=)([a-z]+(?:[-_][a-z]+)?)(?=[-:]| )")


@pytest.mark.parametrize("is_verbose", [False, True])
def test_the_command_line_names_each_one_counted(
    is_verbose: bool,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    root = _installed(tmp_path, list(_DEPENDENCIES))
    monkeypatch.syspath_prepend(str(tmp_path / "s"))
    command = ["project", str(root), "-o", str(tmp_path / "o.json")]
    assert _loom(monkeypatch, *command, *["-v"] * is_verbose) == 0
    lines = capsys.readouterr().err.splitlines()
    hint = "" if is_verbose else "; -v names each"
    counted = "INFO: licence left open for 6 dependencies, 2 of them in conflict"
    assert _counts(lines) == [counted + hint]

    told = {m[1].replace("_", "-") for one in lines if (m := _NAMED.search(one))}
    want = {name for name, one in _DEPENDENCIES.items() if one[2]}
    if is_verbose:
        assert told & set(_DEPENDENCIES) - {"agrees"} == want
    else:
        assert told & want == {"differs", "pointer", "twice"}


def test_several_wheels_of_one_command_are_one_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _installed(tmp_path, ["differs", "own-words"])
    monkeypatch.syspath_prepend(str(tmp_path / "s"))
    wheels = []
    needs = "Requires-Dist: differs==1.0\nRequires-Dist: own-words==1.0\n"
    for at in ("a", "b"):
        (tmp_path / at).mkdir()
        wheels.append(str(write_wheel(tmp_path / at, needs)))
    command = ["embed-wheel", *wheels, "--project-dir", str(root)]
    assert _loom(monkeypatch, *command) == 0
    (said,) = _counts(capsys.readouterr().err.splitlines())
    assert "for 2 dependencies, 1 of them in conflict; -v" in said


_OPEN = RootLicences((RootLicence("MIT", ""),), is_open=True)


def test_a_later_source_settles_an_earlier_one(
    caplog: pytest.LogCaptureFixture,
) -> None:
    concluded = _OPEN._replace(concluded=RootLicence("MIT", ""))
    with caplog.at_level(logging.INFO, logger="pitloom"):
        with one_run():
            note_open_licence("A.b", "1", _OPEN, has_file=False)
            note_open_licence("a-b", "1", concluded, has_file=False)
            note_open_licence("c", None, _OPEN, has_file=False)
            note_open_licence("C", None, _OPEN, has_file=False)
        note_open_licence("outside", "1", _OPEN, has_file=False)
    assert caplog.messages == ["licence left open for 1 dependency"]


def test_a_run_that_fails_counts_nothing(caplog: pytest.LogCaptureFixture) -> None:
    with (
        caplog.at_level(logging.INFO, logger="pitloom"),
        pytest.raises(KeyError),
        one_run(),
    ):
        note_open_licence("a", "1", _OPEN, has_file=False)
        raise KeyError
    assert not caplog.messages


@pytest.mark.parametrize("value", [3, (1,), (1, 2), (1, -1)])
def test_a_count_takes_a_whole_and_its_part(value: object) -> None:
    with pytest.raises(InternalError, match="not a count"):
        FIELDS["dependencies_open"].write(value)
