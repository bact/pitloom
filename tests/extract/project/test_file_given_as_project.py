# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A file that is no sdist, given where a project is read, is
``input-not-found`` naming it as given, on every surface.

See also: tests/test_unreadable_input_surfaces.py (whether or not it opens),
tests/messages/test_input_not_found.py (the line).
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble import generate, generate_project_sbom
from pitloom.embed import embed_wheel_sbom
from pitloom.extract.project import read_project
from pitloom.extract.project._readable import refuse_other_file
from pitloom.messages import code_of
from tests._wheel_fixtures import make_wheel, run_cli

pytestmark = pytest.mark.platform  # paths in the lines

_NAMES = ("pyproject.toml", "notes.txt")
_TAIL = " is not a directory or an sdist archive"
_MODEL = Path(__file__).parents[2] / "fixtures/aimodels/gguf/ggml-vocab-bert-bge.gguf"


@pytest.fixture(autouse=True)
def _files(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    folder = tmp_path / "demo"
    folder.mkdir()
    (folder / "pyproject.toml").write_text(
        '[project]\nname = "demo"\nversion = "1"\n', encoding="utf-8"
    )
    (folder / "notes.txt").write_bytes(b"x")
    make_wheel(tmp_path)


@pytest.mark.parametrize("name", _NAMES)
@pytest.mark.parametrize(
    "argv",
    [
        ("project", "FILE", "-o", "o.json"),
        ("generate", "FILE", "-o", "o.json"),
        ("embed-wheel", "WHEEL", "--project-dir", "FILE"),
        ("embed-wheel", "WHEEL", "--project-dir", "FILE", "--config", "c.toml"),
        ("enrich", _MODEL, "--project-dir", "FILE", "-o", "o.json"),
    ],
    ids=["project", "generate", "embed", "embed-config", "enrich"],
)
def test_the_command_line_names_the_file_as_typed(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    argv: tuple[Any, ...],
    name: str,
) -> None:
    Path("c.toml").write_text("[tool.pitloom]\nenrich = false\n", encoding="utf-8")
    (wheel,) = tmp_path.glob("*.whl")
    before = wheel.read_bytes()
    given = f"demo/{name}"
    args = [{"FILE": given, "WHEEL": wheel.name}.get(str(a), a) for a in argv]
    run = run_cli(monkeypatch, capsys, *args)
    assert (run.status, run.codes) == (1, ["input-not-found"])
    assert run.err[-1] == (
        f"ERROR: loom {argv[0]}: project path not found: '{given}'{_TAIL} "
        "[input-not-found]"
    )
    assert wheel.read_bytes() == before and not Path("o.json").exists()


@pytest.mark.parametrize("name", _NAMES)
@pytest.mark.parametrize(
    "call",
    [
        read_project,
        generate,
        generate_project_sbom,
        lambda path: embed_wheel_sbom(next(Path().glob("*.whl")), project_dir=path),
    ],
    ids=["read_project", "generate", "generate_project_sbom", "embed_wheel_sbom"],
)
def test_the_library_raises_file_not_found(
    call: Callable[[Path], Any], name: str
) -> None:
    with pytest.raises(FileNotFoundError) as caught:
        call(Path("demo") / name)
    assert code_of(caught.value) == "input-not-found"
    assert str(caught.value).endswith(f"{name}'{_TAIL}")


def test_a_path_gone_since_it_was_seen_is_not_said_to_be_there() -> None:
    with pytest.raises(FileNotFoundError) as caught:
        refuse_other_file(Path("gone"))
    assert str(caught.value) == "project path not found: 'gone'"
