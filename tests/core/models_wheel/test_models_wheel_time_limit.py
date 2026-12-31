# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The time limit on reading a project's file list: a listing that takes too
long is stopped with its process, and the files are then not known.

See also: ``tests/core/test_own_process.py`` (the process itself) and
``test_models_wheel_guard.py`` (the check within a process).
"""

from __future__ import annotations

import logging
import math
import os
import signal
import subprocess
import sys
import time
from collections.abc import Callable
from pathlib import Path

import pytest

from pitloom.core import discovery_limit
from pitloom.core._discovery_run import needs_process
from pitloom.core._models_wheel import get_wheel_files
from pitloom.core._models_wheel_types import IncludedFile
from pitloom.core._project_code import ProjectCode
from pitloom.core.build_options import BuildOptions
from pitloom.core.clone_mark import reading_remote_clone
from pitloom.core.unseen_payload import LISTED_LABEL, UnseenPayload
from pitloom.logging_config import CODE_ATTR
from tests._slow_listing import DEEP, FOLDERS, LONG_NAME, STARS, limit_past
from tests._symlink import CAN_SYMLINK

pytestmark = [pytest.mark.platform, pytest.mark.own_process]

_LEVELS = "/".join(["**"] * 12) + "/no.x"
_LONG_NAME = f"pkg/{LONG_NAME}"
_DEEP = f"pkg/{DEEP}"
_ANY = " and ".join(
    f"(os_name == 'o{n}' or platform_machine == 'p{n}' or platform_system == 'q{n}')"
    for n in range(14)
)
_POETRY = '[tool.poetry]\nname = "pkg"\nversion = "1"\ndescription = ""\nauthors = []\n'


def _pep621(backend: str, more: str, project: str = "") -> str:
    return (
        f'[build-system]\nrequires = []\nbuild-backend = "{backend}"\n'
        f'[project]\nname = "pkg"\nversion = "1"\n{project}{more}'
    )


def _poetry(more: str) -> str:
    return (
        '[build-system]\nrequires = []\nbuild-backend = "poetry.core.masonry.api"\n'
        + _POETRY
        + more
    )


_HATCH, _PDM, _SETUPTOOLS = "hatchling.build", "pdm.backend", "setuptools.build_meta"
_DATA = '[tool.setuptools]\npackages = ["pkg"]\n[tool.setuptools.package-data]\npkg = '
_SLOW = {
    "hatch-exclude": (
        _pep621(_HATCH, f'[tool.hatch.build]\nexclude = ["{STARS}"]\n'),
        _LONG_NAME,
    ),
    "poetry-exclude": (_poetry(f'exclude = ["pkg/{FOLDERS}"]\n'), _DEEP),
    "poetry-marker": (
        _poetry(
            '[tool.poetry.dependencies]\npython = ">=3.10"\n'
            f'requests = {{version = "*", markers = "{_ANY}"}}\n'
        ),
        "pkg/f.txt",
    ),
    "poetry-marker-pep621": (
        _pep621(
            "poetry.core.masonry.api", "", f'dependencies = ["requests; {_ANY}"]\n'
        ),
        "pkg/f.txt",
    ),
    "pdm-includes": (
        _pep621(_PDM, f'[tool.pdm.build]\nincludes = ["pkg", "{_LEVELS}"]\n'),
        _DEEP,
    ),
    "setuptools-data": (_pep621(_SETUPTOOLS, f'{_DATA}["{_LEVELS}"]\n'), _DEEP),
}


def _project(root: Path, pyproject: str, *files: str) -> Path:
    for name in ("pkg/__init__.py", *files):
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"")
    (root / "pyproject.toml").write_bytes(pyproject.encode())
    return root


def _codes(caplog: pytest.LogCaptureFixture) -> list[object]:
    return [getattr(record, CODE_ATTR, None) for record in caplog.records]


def _assert_not_listed(project: Path, caplog: pytest.LogCaptureFixture) -> None:
    unseen = UnseenPayload()
    with caplog.at_level(logging.INFO, logger="pitloom"):
        merkle, files, cleanup = get_wheel_files(project, unseen=unseen)
    cleanup()
    assert (merkle, files) == (None, [])
    assert _codes(caplog) == ["over-cap"]
    assert "second file-discovery cap; file list not read" in caplog.text
    (outcome,) = unseen.outcomes()
    assert (outcome.source.label, outcome.outcome) == (LISTED_LABEL, "failed")
    assert (outcome.note or "").startswith("file discovery, second limit ")


@pytest.fixture(name="kept", scope="module")
def _kept(tmp_path_factory: pytest.TempPathFactory) -> float:
    """A limit that an ordinary listing keeps: setuptools', the slowest to
    import."""
    project = _project(tmp_path_factory.mktemp("ordinary"), _pep621(_SETUPTOOLS, ""))

    def listing() -> None:
        _merkle, files, cleanup = get_wheel_files(project)
        cleanup()
        assert files

    return limit_past(listing)


@pytest.fixture(name="limit")
def _limit(kept: float, monkeypatch: pytest.MonkeyPatch) -> float:
    """That limit, in force."""
    monkeypatch.setattr(discovery_limit, "FILE_LIST_SECONDS", kept)
    return kept


@pytest.mark.parametrize(
    ("case", "clone"),
    [
        *((case, False) for case in _SLOW),
        ("hatch-exclude", True),
        ("pdm-includes", True),
    ],
)
@pytest.mark.usefixtures("limit")
def test_a_slow_listing_is_stopped_and_leaves_no_list(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, case: str, clone: bool
) -> None:
    project = _project(tmp_path, *_SLOW[case])
    started = time.monotonic()
    if clone:
        with reading_remote_clone(str(project)):
            _assert_not_listed(project, caplog)
    else:
        _assert_not_listed(project, caplog)
    assert time.monotonic() - started < 60


@pytest.mark.usefixtures("limit")
def test_an_ignore_file_is_matched_within_the_limit(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    project = _project(tmp_path, _pep621(_HATCH, ""), _LONG_NAME)
    (project / ".gitignore").write_bytes(STARS.encode() + b"\n")
    _assert_not_listed(project, caplog)


@pytest.mark.skipif(not CAN_SYMLINK, reason="needs a symlink")
@pytest.mark.usefixtures("limit")
def test_folder_links_in_a_local_project_are_read_within_the_limit(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    project = _project(tmp_path, _pep621(_SETUPTOOLS, f'{_DATA}["**/*.txt"]\n'))
    for name in ("a", "b"):
        (project / "pkg" / name).symlink_to(".", target_is_directory=True)
    _assert_not_listed(project, caplog)


_ORDINARY = {
    "hatch": _pep621(_HATCH, '[tool.hatch.build]\nexclude = ["*.tmp"]\n'),
    "poetry": _poetry('exclude = ["pkg/*.tmp"]\n'),
    "pdm": _pep621(_PDM, '[tool.pdm.build]\nexcludes = ["pkg/*.tmp"]\n'),
    "setuptools": _pep621(_SETUPTOOLS, f'{_DATA}["*.txt"]\n'),
    "flit": _pep621("flit_core.buildapi", "", 'description = "d"\n'),
}


@pytest.mark.parametrize("backend", list(_ORDINARY))
def test_an_own_process_lists_what_this_one_does(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    backend: str,
) -> None:
    """The files, the hash and every line are the same either way."""
    files = ["pkg/f.txt", "pkg/g.tmp", "pkg/sub/__init__.py"]
    project = _project(tmp_path, _ORDINARY[backend], *files)
    found = []
    for own in (True, False):
        if not own:
            monkeypatch.setattr(
                "pitloom.core._discovery_run.needs_process", lambda _code: False
            )
        caplog.clear()
        merkle, listed, cleanup = get_wheel_files(project)
        cleanup()
        found.append((merkle, listed, caplog.messages))
    assert found[0] == found[1]
    assert found[0][0] and any(
        f.physical_path.endswith("__init__.py") for f in found[0][1]
    )


def test_the_limit_is_that_of_the_block(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, limit: float
) -> None:
    project = _project(tmp_path, *_SLOW["hatch-exclude"])
    with discovery_limit.file_list_limit(limit + 1):
        _assert_not_listed(project, caplog)
    assert f"larger than the {math.ceil(limit + 1)}-second" in caplog.text
    assert discovery_limit.file_list_seconds() == discovery_limit.FILE_LIST_SECONDS


@pytest.mark.parametrize("built", [True, False], ids=["built", "build-fails"])
def test_a_build_the_user_allowed_lists_what_the_static_reading_did_not(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    limit: float,
    built: bool,
) -> None:
    """A real build's list is a measured one; without it none takes its place."""
    project = _project(tmp_path, *_SLOW["poetry-exclude"])
    listed = [IncludedFile(str(project / "pkg/__init__.py"), "pkg/__init__.py")]

    def build(
        *_args: object, **_kwargs: object
    ) -> tuple[list[IncludedFile], Callable[[], None]] | None:
        return (listed, lambda: None) if built else None

    monkeypatch.setattr(
        "pitloom.core._models_wheel_build_and_read.build_and_read_wheel", build
    )
    unseen = UnseenPayload()
    _merkle, files, cleanup = get_wheel_files(
        project, build_options=BuildOptions(allow=True, timeout=1), unseen=unseen
    )
    cleanup()
    assert len(files) == (1 if built else 0) and bool(unseen) is not built
    assert _codes(caplog)[0] == "over-cap" and limit > 1


def _killed(monkeypatch: pytest.MonkeyPatch) -> None:
    code = "import os; os.write(1, b'pitloom-answer\\n'); os._exit(9)"
    monkeypatch.setattr("pitloom.core.own_process._BOOT", code)


def _no_memory(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "pitloom.core._discovery_run.needs_process", lambda _code: False
    )
    monkeypatch.setattr("flit_core.config.read_flit_config", _raise(MemoryError()))


def _raise(error: Exception) -> Callable[..., object]:
    def call(*_args: object) -> object:
        raise error

    return call


@pytest.mark.parametrize(
    ("ends", "why"),
    [
        (_killed, "its process ended with status 9"),
        (_no_memory, "out of memory"),
    ],
    ids=["killed", "no-memory"],
)
def test_a_listing_that_the_system_ended_leaves_no_list(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    ends: Callable[[pytest.MonkeyPatch], None],
    why: str,
) -> None:
    """The list of the heuristic would pass for the project's."""
    project = _project(tmp_path, _ORDINARY["flit"])
    ends(monkeypatch)
    unseen = UnseenPayload()
    merkle, files, cleanup = get_wheel_files(project, unseen=unseen)
    cleanup()
    assert (merkle, files) == (None, [])
    assert _codes(caplog) == ["file-discovery-unusable"]
    assert f": file list not read; {why}" in caplog.text
    (outcome,) = unseen.outcomes()
    assert (outcome.outcome, outcome.note) == ("failed", why)


@pytest.mark.parametrize(
    ("at_exit", "hashed"),
    [(False, True), (True, True), (True, False)],
    ids=["kept", "removed", "removed-no-hash"],
)
def test_a_build_hook_may_list_files_of_a_temporary_directory(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    at_exit: bool,
    hashed: bool,
) -> None:
    """They are read after the process that listed them ended, so one that
    went with it is said, and leaves the package no hash."""
    project = _project(tmp_path, _pep621(_PDM, ""))
    removal = "atexit.register(shutil.rmtree, made)" if at_exit else "pass"
    (project / "pdm_build.py").write_text(
        "import atexit, pathlib, shutil, tempfile\n"
        "def pdm_build_update_files(context, files):\n"
        "    made = pathlib.Path(tempfile.mkdtemp())\n"
        "    (made / 'made.py').write_bytes(b'')\n"
        "    files['pkg/made.py'] = made / 'made.py'\n"
        f"    {removal}\n",
        encoding="utf-8",
    )
    (tmp_path / "temp").mkdir()
    for name in ("TMPDIR", "TEMP", "TMP"):
        monkeypatch.setenv(name, str(tmp_path / "temp"))
    unseen = UnseenPayload() if hashed else None
    merkle, files, cleanup = get_wheel_files(
        project, build_options=BuildOptions(allow=True), unseen=unseen
    )
    cleanup()
    listed = {f.distribution_path for f in files}
    assert ("pkg/made.py" in listed) is not at_exit
    assert ("file-unreadable" in _codes(caplog)) is at_exit
    if unseen is not None:
        assert unseen.files == ({"pkg/made.py"} if at_exit else set())
    else:
        assert merkle is not None  # the hash of what is there, as asked


@pytest.mark.skipif(not CAN_SYMLINK, reason="needs a symlink")
def test_a_link_to_nothing_is_not_taken_for_a_file_that_went(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """It was not there as the listing ended either."""
    project = _project(tmp_path, _ORDINARY["hatch"])
    (project / "pkg" / "dead.py").symlink_to("nowhere.py")
    unseen = UnseenPayload()
    merkle, _files, cleanup = get_wheel_files(
        project, build_options=BuildOptions(allow=True), unseen=unseen
    )
    cleanup()
    assert merkle is not None
    assert not unseen
    assert "file-unreadable" not in _codes(caplog)


def test_a_build_the_user_started_lists_in_its_own_process() -> None:
    in_process = [code for code in ProjectCode if not needs_process(code)]
    assert in_process == [ProjectCode.RUN_IN_BUILD]


def _command(project: Path, tmp: Path) -> subprocess.Popen[bytes]:
    env = {**os.environ, "TMPDIR": str(tmp), "TEMP": str(tmp), "TMP": str(tmp)}
    command = [sys.executable, "-m", "pitloom", "project", str(project), "--offline"]
    # pylint: disable-next=consider-using-with
    return subprocess.Popen(
        [*command, "-o", str(tmp.parent / "sbom.json")],
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )


@pytest.mark.skipif(sys.platform == "win32", reason="no SIGTERM from outside")
def test_sigterm_stops_the_listing_and_removes_its_directory(tmp_path: Path) -> None:
    project = _project(tmp_path / "p", *_SLOW["hatch-exclude"])
    tmp = tmp_path / "tmp"
    tmp.mkdir()
    with _command(project, tmp) as proc:
        give_up = time.monotonic() + 40
        while not any(tmp.iterdir()):
            assert time.monotonic() < give_up and proc.poll() is None
            time.sleep(0.05)
        proc.send_signal(signal.SIGTERM)
        _out, err = proc.communicate(timeout=40)
    assert proc.returncode == -signal.SIGTERM
    assert b"received SIGTERM during the file discovery" in err
    assert not list(tmp.iterdir())
