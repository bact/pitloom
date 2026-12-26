# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Finding the Model Provenance Kit's executable: ``provenancekit`` on
``PATH`` (not one only in the current directory), or the file
``--provenance-kit-command`` names; none, or a named file without execute
permission, stops the run. The kit is a fake (:mod:`tests._fake_kit`).

See also: :mod:`tests.enrich.provenance_kit.test_runner` (the runs) and
:mod:`tests.enrich.provenance_kit.test_runner_hardening` (a batch file).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

from pitloom.cli._path_args import non_empty_path
from pitloom.core.program_lookup import path_lookup
from pitloom.core.provenance_scan_options import ProvenanceScanOptions
from pitloom.core.quote_source import quote_source
from pitloom.enrich.provenance_kit import _kit_executable
from pitloom.enrich.provenance_kit._kit_executable import find_kit
from pitloom.enrich.provenance_kit._runner import KitRunner
from pitloom.messages import CodedFileNotFoundError, CodedValueError, code_of
from tests._fake_kit import write_fake_kit

pytestmark = pytest.mark.platform  # processes, paths, an environment

_WINDOWS = sys.platform == "win32"


def test_no_kit_on_path_stops_the_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    monkeypatch.setenv("PATH", str(tmp_path / "empty"))
    with pytest.raises(CodedFileNotFoundError) as caught:
        KitRunner.create(ProvenanceScanOptions(), offline=False)
    assert code_of(caught.value) == "provenance-kit-missing"
    assert str(caught.value) == (
        "provenancekit is not on PATH; no provenance scan can run"
    )
    assert not caplog.records  # raised, not logged: said once, by its catcher


def test_the_kit_is_found_on_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    kit = write_fake_kit(tmp_path / "kit")
    monkeypatch.setenv("PATH", str(kit.parent))
    assert os.path.samefile(find_kit(None), kit)


@pytest.mark.parametrize(
    "path",
    ["empty", "project", "kit-after", "blank-entry"],
)
def test_one_in_the_current_directory_only_is_not_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, path: str
) -> None:
    """Only the directories PATH names are looked in: a project's own
    provenancekit in the current directory is not taken unless PATH names
    that directory, an empty entry of PATH names none, and the kit further
    along PATH is still found (Windows' own lookup would stop at the
    current directory)."""
    planted = write_fake_kit(tmp_path / "project")
    real = write_fake_kit(tmp_path / "real")
    monkeypatch.chdir(planted.parent)
    entries = {
        "empty": [str(tmp_path / "empty")],
        "project": [str(planted.parent), str(real.parent)],
        "kit-after": [str(tmp_path / "empty"), str(real.parent)],
        "blank-entry": ["", str(tmp_path / "empty"), ""],
    }[path]
    monkeypatch.setenv("PATH", os.pathsep.join(entries))
    if path in ("empty", "blank-entry"):
        with pytest.raises(CodedFileNotFoundError) as caught:
            find_kit(None)
        assert code_of(caught.value) == "provenance-kit-missing"
        return
    assert os.path.samefile(find_kit(None), planted if path == "project" else real)


def test_a_bare_name_is_looked_up_on_path_never_in_the_current_directory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """``--provenance-kit-command provenancekit`` is the program of that
    name on PATH, as the default is; the file of that name in the current
    directory is named with its directory, or by a path object."""
    planted = write_fake_kit(tmp_path / "project")
    real = write_fake_kit(tmp_path / "real")
    monkeypatch.chdir(planted.parent)
    monkeypatch.setenv("PATH", str(tmp_path / "empty"))
    with pytest.raises(CodedValueError) as caught:
        find_kit(planted.name)
    assert code_of(caught.value) == "provenance-scan-unusable/kit-command"
    assert str(caught.value) == (
        f"FILE={planted.name}: not run as the provenance kit: a name with no "
        "directory is looked up on PATH, which holds none (a file of the "
        "current directory is named with its directory, as ./NAME)"
    )
    monkeypatch.setenv("PATH", str(real.parent))
    for typed in (planted.name, non_empty_path(planted.name)):
        assert os.path.samefile(find_kit(typed), real)
    in_cwd = os.path.join(os.curdir, planted.name)
    for named in (in_cwd, non_empty_path(in_cwd), Path(planted.name)):
        found = find_kit(named)
        assert os.path.isabs(found) and os.path.samefile(found, planted)


@pytest.mark.parametrize(
    ("held", "asked", "pathext", "found"),
    [
        ("provenancekit.EXE", "provenancekit", None, "provenancekit.EXE"),
        ("provenancekit.CMD", "provenancekit", ".EXE|.CMD", "provenancekit.CMD"),
        ("provenancekit", "provenancekit", None, None),
        ("kit.exe", "kit.exe", None, "kit.exe"),
        ("kit.exe.EXE", "kit.exe", None, None),
        ("kit.py", "kit.py", "", None),
    ],
)
def test_a_windows_lookup_adds_the_suffixes_of_pathext(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    held: str,
    asked: str,
    pathext: str | None,
    found: str | None,
) -> None:
    """Dry-run of the Windows lookup: a name ending in none of PATHEXT's
    suffixes is tried with each of them and never as it is; one that ends
    in one is tried as it is."""
    (tmp_path / held).write_bytes(b"")
    os.chmod(tmp_path / held, 0o755)  # nosec B103
    monkeypatch.setenv("PATH", str(tmp_path))
    if pathext is None:
        monkeypatch.delenv("PATHEXT", raising=False)
    else:
        monkeypatch.setenv("PATHEXT", pathext.replace("|", os.pathsep))
    got = path_lookup(asked, windows=True)
    assert got == (None if found is None else str(tmp_path / found))
    assert path_lookup(held, windows=False) == str(tmp_path / held)


def test_with_path_unset_no_directory_is_looked_in(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Not ``os.defpath``, which on Windows (``.;C:\\bin``) names the
    current directory first: a kit there is never found."""
    kit = tmp_path / "provenancekit"
    kit.write_bytes(b"")
    os.chmod(kit, 0o755)  # nosec B103
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("PATH", raising=False)
    # As Windows spells it: the current directory first.
    monkeypatch.setattr(os, "defpath", os.pathsep.join((os.curdir, str(tmp_path))))
    assert path_lookup("provenancekit", windows=False) is None


@pytest.mark.parametrize("kind", ["missing", "a-directory"])
def test_a_command_that_is_no_file_stops_the_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, kind: str
) -> None:
    monkeypatch.chdir(tmp_path)
    command = os.path.join(os.curdir, "absent-kit") if kind == "missing" else os.curdir
    command = command if kind == "missing" else command + os.sep
    with pytest.raises(CodedFileNotFoundError) as caught:
        KitRunner.create(ProvenanceScanOptions(command=command), offline=False)
    assert code_of(caught.value) == "input-not-found"
    quoted = quote_source(command)
    assert f"provenance kit command not found: {quoted}" in str(caught.value)


@pytest.mark.skipif(_WINDOWS, reason="Windows keeps no execute permission")
def test_a_named_file_without_execute_permission_is_refused_before_any_run(
    tmp_path: Path,
) -> None:
    kit = write_fake_kit(tmp_path / "kit")
    kit.chmod(0o644)
    with pytest.raises(CodedValueError) as caught:
        KitRunner.create(ProvenanceScanOptions(command=kit), offline=False)
    assert code_of(caught.value) == "provenance-scan-unusable/kit-command"
    assert str(caught.value).endswith(
        ": not run as the provenance kit: no execute permission"
    )


@pytest.mark.parametrize("windows", [False, True], ids=["posix", "windows"])
def test_execute_permission_is_asked_only_off_windows(
    monkeypatch: pytest.MonkeyPatch, windows: bool
) -> None:
    """Dry-run of the Windows rule: an .exe is never asked os.access."""
    asked: list[str] = []

    def _access(path: str, _mode: int) -> bool:
        asked.append(path)
        return False

    monkeypatch.setattr(os, "access", _access)
    # pylint: disable-next=protected-access
    why = _kit_executable._named_refusal("C:\\k\\provenancekit.exe", windows=windows)
    assert (why, len(asked)) == (
        ("no execute permission", 1) if not windows else (None, 0)
    )
