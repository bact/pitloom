# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A value taken from how Pitloom was started is an ordinary claim of the
SBOM's author (owner, 2026-12-09, "D"): on the command line its source is
``command line``, kind ``config``, at the argument's name; called as a
library, the caller's script, kind ``caller``.

See also: tests/extract/remote/test_hub_route_sbom.py (each surface of the
Hub route).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
import os
from pathlib import Path, PureWindowsPath
from types import FunctionType

import pytest

from pitloom._loom_caller import cwd_relative_label
from pitloom.core import claim as cm
from pitloom.core import invocation
from pitloom.core.config import PitloomConfig
from pitloom.core.config_cascade import ConfigOverrides
from pitloom.core.content_type_config import ContentTypeOverride
from pitloom.core.internal_error import InternalError
from pitloom.core.invocation import (
    COMMAND_LINE,
    TARGET_ARGUMENT,
    caller_claim,
    caller_file,
    find_caller_file,
    invocation_claim,
    under,
)
from pitloom.embed import embed_wheel_sbom
from pitloom.messages import SURFACE_CLI, SURFACE_HOOK, advice_surface
from tests._wheel_fixtures import make_wheel

pytestmark = pytest.mark.platform  # paths and frames, every OS


def test_on_the_command_line_the_argument_is_the_source() -> None:
    with advice_surface(SURFACE_CLI):
        claim = invocation_claim("name", TARGET_ARGUMENT)
    assert claim.source == cm.SourceRef(
        label=COMMAND_LINE, kind=cm.KIND_CONFIG, location="target"
    )
    assert (claim.asserter, claim.basis) == (cm.SBOM_AUTHOR, cm.DECLARED)
    assert not cm.claim_problems(claim)


@pytest.mark.parametrize("surface", [None, SURFACE_HOOK], ids=["library", "hook"])
def test_a_library_call_names_its_caller(surface: str | None) -> None:
    """The calling script, from the current directory, as the loom library
    names its caller; no location."""
    if surface is None:
        claim = invocation_claim("name", TARGET_ARGUMENT)
    else:
        with advice_surface(surface):
            claim = invocation_claim("name", TARGET_ARGUMENT)
    assert claim.source == cm.SourceRef(
        label=cwd_relative_label(__file__), kind=cm.KIND_CALLER
    )
    assert claim.asserter == cm.SBOM_AUTHOR
    assert not cm.claim_problems(claim)


def test_the_caller_is_the_first_frame_outside_the_package() -> None:
    assert Path(caller_file()) == Path(__file__)


def test_a_script_is_the_source_of_what_it_gives_an_embed(tmp_path: Path) -> None:
    """Not ``contextlib.py``, the frame of a block used as a decorator."""
    project = tmp_path / "p"
    (project / "demo").mkdir(parents=True)
    (project / "demo" / "__init__.py").write_bytes(b"")
    (project / "pyproject.toml").write_bytes(
        b'[build-system]\nrequires = ["hatchling"]\n'
        b'build-backend = "hatchling.build"\n'
        b'[project]\nname = "demo"\nversion = "1.0"\n'
    )
    given = (ContentTypeOverride("demo/*", "text/x-mine"),)
    output = tmp_path / "demo.spdx3.json"
    embed_wheel_sbom(
        make_wheel(tmp_path),
        project_dir=project,
        pitloom_config=PitloomConfig(content_type_overrides=given),
        output_path=output,
        overrides=ConfigOverrides(content_type=True),
    )
    (written,) = (
        json.loads(element["statement"])["field"]["content_type"]
        for element in json.loads(output.read_bytes())["@graph"]
        if '"content_type"' in element.get("statement", "")
        and '"kind":"fields"' in element["statement"]
    )
    assert (Path(written["source"]).name, written["kind"]) == (
        Path(__file__).name,
        cm.KIND_CALLER,
    )


def test_code_that_is_no_file_is_a_caller_wherever_it_runs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """``python -c``, standard input or ``exec``, run with the package's own
    directory as the current one, or one that is gone."""
    code = compile("found = caller_file()", "<string>", "exec")
    space: dict[str, object] = {"caller_file": caller_file}
    monkeypatch.chdir(Path(invocation.__file__).parent)
    exec(code, space)  # noqa: S102  # pylint: disable=exec-used  # nosec B102
    assert space["found"] == "<string>"

    monkeypatch.chdir(tmp_path)
    absolute = os.path.abspath

    def _gone(path: str) -> str:
        if not os.path.isabs(path):
            raise FileNotFoundError(path)
        return absolute(path)

    monkeypatch.setattr("os.path.abspath", _gone)
    # pylint: disable-next=protected-access
    assert not invocation._inside("run.py", tmp_path)
    monkeypatch.setattr(invocation, "caller_file", lambda: "<string>")
    assert caller_claim("name").source == cm.SourceRef(
        label="<string>", kind=cm.KIND_CALLER
    )


def test_no_frame_outside_the_package_is_a_programming_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Every frame inside the package: no caller. Arranged by the check
    itself, not by a root path: on Windows no one root holds every frame
    (the interpreter's own files may lie on another drive than the tests)."""
    monkeypatch.setattr(invocation, "_inside", lambda filename, root: True)
    with pytest.raises(InternalError):
        caller_file()


@pytest.mark.parametrize(
    ("path", "root", "inside"),
    [
        (r"C:\Users\A\Pitloom\core\x.py", r"c:\users\a\pitloom", True),
        ("C:/Users/A/pitloom/core/x.py", r"C:\Users\A\pitloom", True),
        (r"D:\a\pitloom\src\pitloom\core\x.py", "C:\\", False),
        (r"C:\Users\A\pitloom-other\x.py", r"C:\Users\A\pitloom", False),
    ],
    ids=["letter-case", "separator", "other-drive", "name-prefix"],
)
def test_a_windows_path_is_compared_the_windows_way(
    path: str, root: str, inside: bool
) -> None:
    """Dry run of Windows on every OS: the package check compares as
    Windows does (a drive and a name in any case, either separator), and
    a name that only starts like the package's is not inside it."""
    assert under(PureWindowsPath(path), PureWindowsPath(root)) is inside


def test_the_package_compiled_in_another_folder_is_not_the_caller(
    tmp_path: Path,
) -> None:
    """Bytecode installed without its source names the folder it was compiled
    in."""
    old = tmp_path / "pitloom"
    code = find_caller_file.__code__.replace(
        co_filename=str(old / "core" / "invocation.py")
    )
    moved = FunctionType(
        code, find_caller_file.__globals__, "f", find_caller_file.__defaults__
    )
    space: dict[str, object] = {"f": moved}
    # pylint: disable-next=exec-used
    exec(compile("found = f()", str(old / "loom.py"), "exec"), space)  # nosec B102
    assert space["found"] == __file__


def test_the_standard_library_is_no_script(monkeypatch: pytest.MonkeyPatch) -> None:
    """A file of the library is no one's script; a package installed below it
    is, as is any file of an interpreter that shows no library folder."""
    library = Path(os.__file__).parent
    inside = str(library / "threading.py")
    installed = str(library / "site-packages" / "tool" / "run.py")
    monkeypatch.setattr(invocation, "find_caller_file", lambda: inside)
    assert not invocation.called_by_script()
    monkeypatch.setattr(invocation, "find_caller_file", lambda: installed)
    assert invocation.called_by_script()
    monkeypatch.setattr(invocation, "find_caller_file", lambda: inside)
    monkeypatch.setattr(invocation, "os", object())
    assert invocation.called_by_script()
