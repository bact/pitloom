# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A library that is installed but fails to import is said with
``[library-unusable]`` on every surface: a project's scan (a
model reader's library), ``loom model`` naming a Hugging Face model,
``loom fragment validate`` and ``--content-type-detector magika`` on the
command line's stderr, the Hatchling build hook and the library. The broken
library is a package, on the child's import path, whose import raises.

See also: tests/messages/test_library_unusable.py (the rule and each
import).
"""

from __future__ import annotations

import importlib
import json
import logging
import sys
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble import generate_project_sbom
from pitloom.extract._file_headers import _get_magika
from pitloom.logging_config import CODE_ATTR
from tests._loom_child import coded_lines, run_loom
from tests._wheel_models import safetensors_bytes
from tests.extract.conftest import make_hook, staged_sbom

_CODE = "library-unusable"
_PYPROJECT = (
    b'[build-system]\nrequires = ["hatchling"]\nbuild-backend = "hatchling.build"\n'
    b'[project]\nname = "demo"\nversion = "1.0"\n'
    b'[tool.hatch.build.targets.wheel]\npackages = ["demo"]\n'
)
_RAISED = "libfake.so: cannot open shared object file"


def _broken(root: Path, *modules: str) -> Path:
    """A directory holding a package per module whose import raises."""
    for module in modules:
        (root / module).mkdir(parents=True)
        (root / module / "__init__.py").write_bytes(
            f"raise OSError({_RAISED!r})\n".encode()
        )
    return root


def _project(root: Path) -> Path:
    (root / "demo").mkdir(parents=True)
    (root / "pyproject.toml").write_bytes(_PYPROJECT)
    (root / "demo" / "__init__.py").write_bytes(b"")
    (root / "demo" / "m.safetensors").write_bytes(safetensors_bytes())
    return root


def test_a_project_scan_says_the_reader_library_is_broken(tmp_path: Path) -> None:
    project = _project(tmp_path / "proj")
    site = _broken(tmp_path / "site", "safetensors")
    args = ["project", str(project), "-o", str(tmp_path / "o.json")]
    done = run_loom(args, tmp_path, path=[site])
    assert done.returncode == 0, done.stderr
    (line,) = [ln for ln, code in coded_lines(done.stderr).items() if code == _CODE]
    assert line.startswith("WARNING: FORMAT=safetensors FILE=")
    assert line.endswith(
        f"m.safetensors: required library failed to import: {_RAISED}; reinstall "
        f"pitloom[safetensors] [{_CODE}]"
    )


@pytest.mark.parametrize(
    ("args", "module", "frame", "extra"),
    [
        (
            ["model", "google-bert/bert-base-uncased", "-o", "h.json"],
            "huggingface_hub",
            "loom model: ",
            "huggingface_hub",
        ),
        (
            ["fragment", "validate", "f.json"],
            "spdx3_validate",
            "loom fragment validate: ",
            "validate",
        ),
        (
            [
                "project",
                "proj",
                "--content-type",
                "--content-type-detector",
                "magika",
                "-o",
                "o.json",
            ],
            "magika",
            "loom project: ",
            "content-type",
        ),
    ],
    ids=["hub", "validate", "magika"],
)
# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def test_a_step_whose_library_is_broken_stops_with_its_code(
    tmp_path: Path, args: list[str], module: str, frame: str, extra: str
) -> None:
    """Before anything is fetched or read: no network."""
    _project(tmp_path / "proj")
    (tmp_path / "f.json").write_text("{}", encoding="utf-8")  # a file that is there
    site = _broken(tmp_path / "site", module)
    done = run_loom(args, tmp_path, path=[site])
    assert done.returncode == 1, done.stderr
    assert coded_lines(done.stderr) == {
        f"ERROR: {frame}required library failed to import: {module}: {_RAISED}; "
        f"reinstall pitloom[{extra}] [{_CODE}]": _CODE
    }


def test_auto_content_types_keep_the_files_and_warn_once(tmp_path: Path) -> None:
    """A broken magika under ``--content-type`` (method ``auto``): every
    file keeps its extension's type, with one warning for the run."""
    project = _project(tmp_path / "proj")
    (project / "demo" / "b.py").write_bytes(b"x = 1\n")
    site = _broken(tmp_path / "site", "magika")
    args = ["project", "proj", "--content-type", "-o", "o.json"]
    done = run_loom(args, tmp_path, path=[site])
    assert done.returncode == 0, done.stderr
    assert list(coded_lines(done.stderr).values()) == [_CODE]
    sbom = (tmp_path / "o.json").read_text(encoding="utf-8")
    assert '"text/x-python"' in sbom


_FILES = ["demo/__init__.py", "demo/b.py", "demo/m.safetensors"]
#: What ``Magika`` does wrong, and the line that says it.
_MAGIKA_FAILS = {
    "on-content": (
        b"def identify_bytes(self, data): raise RuntimeError('bad session')",
        "required library failed on file content: magika: bad session; content "
        f"types from file extensions: {', '.join(_FILES)}",
    ),
    "at-start": (
        b"def __init__(self): raise OSError('model file gone')",
        "required library failed to import: magika: model file gone; content "
        "types from file extensions; reinstall pitloom[content-type]",
    ),
}


@pytest.fixture(name="magika_line", params=list(_MAGIKA_FAILS))
def fixture_magika_line(tmp_path: Path, request: pytest.FixtureRequest) -> str:
    """The line a scan of ``proj``, which asks for content types, says with
    the failing ``magika`` of ``site``."""
    project = _project(tmp_path / "proj")
    (project / "demo" / "b.py").write_bytes(b"x = 1\n")
    with (project / "pyproject.toml").open("ab") as config:
        config.write(b"[tool.pitloom.content-type]\nenabled = true\n")
    method, line = _MAGIKA_FAILS[request.param]
    (tmp_path / "site" / "magika").mkdir(parents=True)
    (tmp_path / "site" / "magika" / "__init__.py").write_bytes(
        b"class Magika:\n    " + method + b"\n"
    )
    return line


def _demo_files(sbom: bytes) -> dict[str, str | None]:
    """The content type of each file of ``demo`` in *sbom*."""
    return {
        element["name"]: element.get("contentType")
        for element in json.loads(sbom)["@graph"]
        if element["type"] == "software_File" and element["name"] in _FILES
    }


_TYPES = dict(zip(_FILES, ["text/x-python", "text/x-python", None], strict=True))


def test_the_command_line_keeps_the_files_magika_fails_on(
    tmp_path: Path, magika_line: str
) -> None:
    args = ["project", "proj", "-o", "o.json"]
    done = run_loom(args, tmp_path, path=[tmp_path / "site"])
    assert done.returncode == 0, done.stderr
    assert coded_lines(done.stderr) == {f"WARNING: {magika_line} [{_CODE}]": _CODE}
    assert _demo_files((tmp_path / "o.json").read_bytes()) == _TYPES


@pytest.mark.parametrize("surface", ["hook", "library"])
def test_a_build_and_the_library_keep_the_files_magika_fails_on(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    surface: str,
    magika_line: str,
) -> None:
    project = tmp_path / "proj"
    monkeypatch.syspath_prepend(str(tmp_path / "site"))
    for name in [n for n in sys.modules if n.partition(".")[0] == "magika"]:
        monkeypatch.delitem(sys.modules, name)
    _get_magika.cache_clear()
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        if surface == "hook":
            hook = make_hook(str(project), {})
            build_data: dict[str, Any] = {}
            hook.initialize("standard", build_data)
            staged = staged_sbom(build_data)
            assert staged is not None
            sbom = staged.read_bytes()
            hook.finalize("standard", build_data, "")
        else:
            out = tmp_path / "o.json"
            generate_project_sbom(project, output_path=out, offline=True)
            sbom = out.read_bytes()
    _get_magika.cache_clear()
    sys.modules.pop("magika")
    said = [r.getMessage() for r in caplog.records if hasattr(r, CODE_ATTR)]
    assert said == [magika_line]
    assert _demo_files(sbom) == _TYPES


@pytest.fixture(name="broken_safetensors")
def fixture_broken_safetensors(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """``safetensors`` broken in this process (its real modules hidden)."""
    monkeypatch.syspath_prepend(str(_broken(tmp_path / "site", "safetensors")))
    for name in [n for n in sys.modules if n.partition(".")[0] == "safetensors"]:
        monkeypatch.delitem(sys.modules, name)
    importlib.invalidate_caches()


def _codes(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [getattr(r, CODE_ATTR) for r in caplog.records if hasattr(r, CODE_ATTR)]


@pytest.mark.usefixtures("broken_safetensors")
def test_the_build_hook_says_it_with_its_code(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    hook = make_hook(str(_project(tmp_path / "proj")), {})
    build_data: dict[str, Any] = {}
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        hook.initialize("standard", build_data)
    hook.finalize("standard", build_data, "")
    assert staged_sbom(build_data) is not None
    assert _codes(caplog) == [_CODE]


@pytest.mark.usefixtures("broken_safetensors")
def test_the_library_puts_the_code_on_its_record(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    project = _project(tmp_path / "proj")
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        generate_project_sbom(project, output_path=tmp_path / "o.json", offline=True)
    assert _codes(caplog) == [_CODE]
