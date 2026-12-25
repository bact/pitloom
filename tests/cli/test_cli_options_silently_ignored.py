# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""An option or a configuration key a run cannot act on is said, once, and one
it does act on is not: ``--allow-mismatch`` without ``--sbom``,
``--update-id-registry`` without a registry, ``--max-dataset-hash-bytes``
without a dataset, a key no wheel or model route reads, a base name no output
uses, and a creation tool given with no creation tool.

See also: :mod:`tests.test_sbom_basename_surfaces` (the base name where it is
used) and :mod:`tests.cli.test_cli_embed_consistency`.
"""

from __future__ import annotations

import sys
from functools import partial
from pathlib import Path

import pytest

from pitloom import __main__
from pitloom.assemble import (
    enrich_model,
    generate_env_sbom,
    generate_model_sbom,
    generate_project_sbom,
    generate_wheel_sbom,
)
from pitloom.core.config import PitloomConfig
from pitloom.core.config_cascade import ConfigOverrides
from pitloom.core.project import ProjectMetadata
from pitloom.embed import EmbedFileCache, embed_wheel_sbom
from pitloom.extract.project import read_project
from tests.assemble.conftest import _make_dummy_wheel
from tests.extract.conftest import make_hook
from tests.warning_helpers import count_naming

pytestmark = pytest.mark.platform

_GGUF = (
    Path(__file__).parents[1] / "fixtures/aimodels/gguf/ggml-vocab-phi-3.gguf"
).resolve()
_WHEELS = ["w1/one-1.0.0-py3-none-any.whl", "w2/two-1.0.0-py3-none-any.whl"]
_KEYS = "describe-relationship = true\nupdate-id-registry = true\n"
_WARNED = "WARNING: Options: "
_NOTED = "INFO: Options: "


@pytest.fixture(name="here", autouse=True)
def _here(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """The current folder: a project ``p``, two wheels, a model and a
    configuration file ``c.toml`` that sets two keys only a project uses."""
    (tmp_path / "p" / "src" / "p").mkdir(parents=True)
    (tmp_path / "p" / "src" / "p" / "__init__.py").write_text("", encoding="utf-8")
    _pyproject(tmp_path, "")
    empty = ProjectMetadata(name="env", version=None)
    monkeypatch.setattr(
        "pitloom.assemble._generators_env.read_environment", lambda: (empty, [])
    )
    (tmp_path / "p" / "d.csv").write_text("1\n", encoding="utf-8")
    for name in ("one", "two"):
        _make_dummy_wheel(tmp_path / ("w1" if name == "one" else "w2"), name, "1.0.0")
    (tmp_path / "m.gguf").write_bytes(_GGUF.read_bytes())
    (tmp_path / "c.toml").write_text(f"[tool.pitloom]\n{_KEYS}", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    return tmp_path


def _pyproject(here: Path, table: str) -> None:
    (here / "p" / "pyproject.toml").write_text(
        f'[project]\nname = "p"\nversion = "1"\n[tool.pitloom]\n{table}',
        encoding="utf-8",
    )


class _Loom:
    """``loom`` run in process."""

    def __init__(
        self, patch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
    ) -> None:
        self._patch = patch
        self._capsys = capsys

    def __call__(self, *argv: str, status: int = 0) -> list[str]:
        """The stderr lines of a run that exits *status*."""
        self._patch.setattr(sys, "argv", ["loom", *argv])
        try:
            found = __main__.main()
        except SystemExit as exc:
            found = int(exc.code or 0)
        lines = self.err()
        assert found == status, lines
        return lines

    def err(self) -> list[str]:
        """The stderr lines since the last call."""
        return self._capsys.readouterr().err.splitlines()


@pytest.fixture(name="loom")
def _loom(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> _Loom:
    return _Loom(monkeypatch, capsys)


# --- the base name of an SBOM no output is named by ---


@pytest.mark.parametrize("base", ["x y.spdx3.json", " x ", "x.spdx3.json.spdx3.json"])
@pytest.mark.parametrize(
    "argv",
    [
        ["project", "p", "--offline", "-o", "o.json"],
        ["embed-wheel", _WHEELS[0], "--project-dir", "p", "--sbom-basename", "y"],
        ["id", "generate", "--project-dir", "p", "-o", "r.json"],
        ["fragment", "list", "--project-dir", "p"],
        ["model", "m.gguf", "--config", "p/pyproject.toml"],
        ["wheel", _WHEELS[0], "--config", "p/pyproject.toml"],
        ["generate", "m.gguf", "--config", "p/pyproject.toml", "-o", "o.json"],
    ],
    ids=["output", "flag", "id-generate", "fragment-list", "model", "wheel", "gen"],
)
def test_a_base_name_no_output_uses_is_not_said(
    here: Path, loom: _Loom, argv: list[str], base: str
) -> None:
    _pyproject(here, f'sbom-basename = "{base}"\n')
    assert not [line for line in loom(*argv) if "basename" in line]


# --- --creation-tool with --no-creation-tool ---


@pytest.mark.parametrize("flipped", [False, True])
@pytest.mark.parametrize("command", [["project", "p"], ["model", "m.gguf"], ["env"]])
def test_a_creation_tool_with_no_creation_tool_is_refused(
    here: Path, loom: _Loom, command: list[str], flipped: bool
) -> None:
    pair = [["--creation-tool", "foo"], ["--no-creation-tool"]]
    first, second = pair[::-1] if flipped else pair
    line = loom(*command, *first, *second, "-o", "o.json", status=2)[-1]
    assert line == (
        f"ERROR: loom {command[0]}: argument {second[0]}: not allowed with "
        f"argument {first[0]} [option-conflict]"
    )
    assert not (here / "o.json").exists()


_NO_TOOL = "[tool.pitloom.creation]\nno-creation-tool = {none}\n"
_TOOL = '[[tool.pitloom.creation-tool]]\nname = "foo"\n'
_NONE_WINS = (
    "tool.pitloom.creation-tool has no effect with tool.pitloom.creation."
    "no-creation-tool = true, which wins: no creation tool is recorded "
    "[option-no-effect]"
)


@pytest.mark.parametrize(
    ("config", "tools", "said"),
    [
        (_NO_TOOL.format(none="true") + _TOOL, [], 1),
        (_NO_TOOL.format(none="true") + _TOOL * 2, [], 1),
        (_NO_TOOL.format(none="false") + _TOOL, ["foo"], 0),
        (_NO_TOOL.format(none="true"), [], 0),
        ("creation-tool = []\n" + _NO_TOOL.format(none="true"), [], 0),
    ],
    ids=["both", "two-tools", "false", "no-tool", "empty-list"],
)
def test_no_creation_tool_wins_in_a_configuration_and_says_so(
    here: Path, loom: _Loom, config: str, tools: list[str], said: int
) -> None:
    """The command, the library and the hook (the two flags are an error)."""
    _pyproject(here, config)
    lines = loom("project", "p", "--offline", "-o", "o.json")
    warned = [line for line in lines if line.endswith(_NONE_WINS)]
    assert len(warned) == len([x for x in lines if "creation-tool" in x]) == said
    for line in warned:
        assert line.startswith(_WARNED) and "pyproject.toml: " in line
    read = read_project(here / "p")[1]
    assert [tool.name for tool in read.tools or []] == tools
    make_hook(str(here / "p"), {}).initialize("standard", {})
    # the hook's run alone: a library read sets no log up
    assert sum("creation-tool has no" in line for line in loom.err()) == said


def test_no_creation_tool_wins_in_setup_cfg(here: Path, loom: _Loom) -> None:
    (here / "p" / "pyproject.toml").unlink()
    (here / "p" / "setup.cfg").write_text(
        "[metadata]\nname = p\nversion = 1\n[tool:pitloom:creation]\n"
        "no-creation-tool = true\ncreation-tool = foo\n",
        encoding="utf-8",
    )
    (line,) = [
        x for x in loom("project", "p", "--offline", "-o", "o.json") if "-tool" in x
    ]
    assert line.endswith(f"setup.cfg: {_NONE_WINS}")


# --- --allow-mismatch without --sbom ---


@pytest.mark.parametrize("project", [[], ["--project-dir", "p"]], ids=["alone", "dir"])
def test_allow_mismatch_without_an_sbom_is_said_once_a_batch(
    loom: _Loom, project: list[str]
) -> None:
    lines = loom("embed-wheel", *_WHEELS, "--allow-mismatch", "--offline", *project)
    subject = "p" if project else "embed-wheel"
    assert [line for line in lines if "mismatch" in line] == [
        f"{_WARNED}{subject}: --allow-mismatch has no effect without --sbom (a "
        "generated SBOM states the wheel's own identity) [option-no-effect]"
    ]


def test_allow_mismatch_with_an_sbom_is_not_said(loom: _Loom) -> None:
    loom("embed-wheel", _WHEELS[0], "-o", "s.json")
    for extra in ([], ["--allow-mismatch"]):
        lines = loom(
            "embed-wheel",
            _WHEELS[1],
            "--sbom",
            "s.json",
            *extra,
            status=1 - bool(extra),
        )
        assert not [line for line in lines if "has no effect" in line]


@pytest.mark.parametrize("sbom", [False, True])
def test_the_library_says_allow_mismatch_by_its_parameter(
    here: Path, loom: _Loom, sbom: bool
) -> None:
    embed_wheel_sbom(here / _WHEELS[0], output_path=here / "s.json")
    loom.err()
    given = here / "s.json" if sbom else None
    embed_wheel_sbom(here / _WHEELS[0], sbom_path=given, allow_mismatch=True)
    lines = loom.err()
    assert count_naming(lines, "allow_mismatch") == (0 if sbom else 1)
    if not sbom:
        assert "allow_mismatch has no effect without sbom_path (" in " ".join(lines)


def test_a_library_batch_says_allow_mismatch_once(here: Path, loom: _Loom) -> None:
    with EmbedFileCache() as cache:
        for wheel in _WHEELS:
            embed_wheel_sbom(here / wheel, allow_mismatch=True, file_cache=cache)
    assert count_naming(loom.err(), "allow_mismatch") == 1


# --- --update-id-registry with no registry ---

_UPDATE = "--update-id-registry/--no-update-id-registry has no effect without an ID"


@pytest.mark.parametrize("flag", ["--update-id-registry", "--no-update-id-registry"])
@pytest.mark.parametrize(
    "target",
    [["project", "p"], ["wheel", _WHEELS[0]], ["generate", "p"], ["env"]],
    ids=lambda target: target[0],
)
def test_update_id_registry_without_a_registry_is_said(
    here: Path, loom: _Loom, target: list[str], flag: str
) -> None:
    """To write to none loses what was asked for; not to write is what
    such a run does."""
    argv = [*target, flag, "--offline", "-o", "o.json"]
    lines = [line for line in loom(*argv) if "registry" in line]
    if flag == "--no-update-id-registry":
        assert not lines
    else:
        assert len(lines) == 1 and lines[0].startswith(_WARNED)
        assert f"{_UPDATE} registry (there is none to write ids to) " in lines[0]
    # named by the flag, then by the key: in effect, so quiet
    loom("id", "generate", "--project-dir", "p", "-o", "r.json")
    assert not [x for x in loom(*argv, "--id-registry", "r.json") if "no effect" in x]
    config = here / "k.toml"
    config.write_text('[tool.pitloom]\nid-registry = "r.json"\n', encoding="utf-8")
    assert not [x for x in loom(*argv, "--config", "k.toml") if "no effect" in x]


def test_the_key_alone_and_an_embed_are_not_said_to_lack_a_registry(
    here: Path, loom: _Loom
) -> None:
    """A key no flag gave is no request of this run; ``--embed`` keeps the
    registry from being written itself."""
    _pyproject(here, "update-id-registry = true\n")
    loom("id", "generate", "--project-dir", "p", "-o", "r.json")
    for argv in (
        ["project", "p", "-o", "o.json"],
        ["wheel", _WHEELS[0], "--embed"],
        ["wheel", _WHEELS[0], "--embed", "--id-registry", "r.json"],
    ):
        assert not [x for x in loom(*argv, "--offline") if "without an ID" in x]


@pytest.mark.parametrize("update", [True, False])
def test_the_library_says_update_id_registry_by_its_parameter(
    here: Path, loom: _Loom, update: bool
) -> None:
    for call in (
        partial(generate_project_sbom, here / "p"),
        partial(generate_wheel_sbom, here / _WHEELS[0]),
        generate_env_sbom,
    ):
        call(update_id_registry=update, offline=True)
        assert count_naming(loom.err(), "update_id_registry") == update
        call(offline=True)
        assert count_naming(loom.err(), "update_id_registry") == 0


# --- the keys a wheel or model route does not read ---

_BOTH_KEYS = ["tool.pitloom.describe-relationship", "tool.pitloom.update-id-registry"]
#: The keys each route cannot act on, set in ``c.toml``.
_ROUTES: dict[str, tuple[list[str], list[str]]] = {
    "embed-wheel": (["embed-wheel", *_WHEELS], _BOTH_KEYS),
    "wheel-embed": (["wheel", _WHEELS[0], "--embed"], _BOTH_KEYS),
    "model": (["model", "m.gguf"], _BOTH_KEYS[1:]),
    "generate-model": (["generate", "m.gguf", "-o", "o.json"], _BOTH_KEYS[1:]),
    "enrich": (["enrich", "m.gguf"], _BOTH_KEYS),
    "wheel": (["wheel", _WHEELS[0]], []),
    "project": (["project", "p"], []),
}


@pytest.mark.parametrize("route", sorted(_ROUTES))
def test_a_configured_key_with_no_effect_is_noted_once_on_every_route(
    loom: _Loom, route: str
) -> None:
    argv, keys = _ROUTES[route]
    lines = loom(*argv, "--config", "c.toml")
    noted = [line for line in lines if line.startswith(_NOTED)]
    assert len(noted) == len(keys)
    for key in _BOTH_KEYS:
        assert count_naming(noted, key) == (key in keys)
    assert not [line for line in lines if line.startswith(_WARNED)]


@pytest.mark.parametrize("route", ["embed-wheel", "wheel-embed", "model", "enrich"])
def test_a_flag_over_the_key_has_its_own_warning_alone(loom: _Loom, route: str) -> None:
    argv, keys = _ROUTES[route]
    flags = ["--no-update-id-registry", "--config", "c.toml"]
    lines = loom(*argv, *flags)
    assert count_naming(lines, "--update-id-registry") == 1
    assert count_naming(lines, _BOTH_KEYS[1]) == 0
    assert count_naming(lines, _BOTH_KEYS[0]) == (_BOTH_KEYS[0] in keys)


def test_a_parameter_of_an_embed_over_the_key_has_its_own_warning_alone(
    here: Path, loom: _Loom
) -> None:
    config = PitloomConfig(
        update_id_registry=True,
        describe_relationship=True,
        table_keys=frozenset({"update-id-registry", "describe-relationship"}),
    )
    given = ConfigOverrides(update_id_registry=False)
    embed_wheel_sbom(here / _WHEELS[0], pitloom_config=config, overrides=given)
    lines = loom.err()
    assert count_naming(lines, "update_id_registry") == 1
    assert [k for k in _BOTH_KEYS if count_naming(lines, k)] == _BOTH_KEYS[:1]


def test_the_library_notes_the_key_and_a_false_one_is_quiet(
    here: Path, loom: _Loom
) -> None:
    given = frozenset({"update-id-registry"})
    for on in (True, False):
        config = PitloomConfig(
            update_id_registry=on, describe_relationship=on, table_keys=given
        )
        for call, keys in (
            (generate_model_sbom, _BOTH_KEYS[1:]),
            (enrich_model, _BOTH_KEYS),
        ):
            call(here / "m.gguf", pitloom_config=config)
            lines = loom.err()
            assert [k for k in _BOTH_KEYS if count_naming(lines, k)] == keys * on
        embed_wheel_sbom(here / _WHEELS[0], pitloom_config=config)
        lines = loom.err()
        assert [k for k in _BOTH_KEYS if count_naming(lines, k)] == _BOTH_KEYS * on


# --- loom id generate --max-dataset-hash-bytes ---


@pytest.mark.parametrize(
    ("entities", "said"),
    [
        ([], True),
        (["d.csv:ai_AIPackage"], True),
        (["name only:dataset_DatasetPackage"], True),
        (["d.csv:dataset_DatasetPackage"], False),
        (["d.csv:ai_AIPackage", "d.csv:dataset_DatasetPackage"], False),
    ],
)
def test_a_dataset_ceiling_with_no_dataset_is_said(
    here: Path, loom: _Loom, entities: list[str], said: bool
) -> None:
    argv = ["id", "generate", "--project-dir", "p", "-o", "r.json"]
    argv += [part for entity in entities for part in ("-e", entity)]
    lines = loom(*argv, "--max-dataset-hash-bytes", "9")
    assert count_naming(lines, "--max-dataset-hash-bytes") == said
    # a key applies to later runs too: not noted
    _pyproject(here, "max-dataset-hash-bytes = 9\n")
    assert not count_naming(loom(*argv), "tool.pitloom.max-dataset-hash-bytes")


def test_a_base_name_that_is_a_path_exits_1_as_the_reference_says(loom: _Loom) -> None:
    lines = loom("embed-wheel", _WHEELS[0], "--sbom-basename", "a/b", status=1)
    assert lines[-1].endswith("[option-invalid]")


# --- -v for a model under generate ---


@pytest.mark.parametrize("target", ["m.gguf", "folder"])
def test_verbose_names_the_model_file_as_loom_model_does(
    here: Path, loom: _Loom, target: str
) -> None:
    """The one of a folder too, and each line of the run once."""
    (here / "folder").mkdir()
    file = (here / "m.gguf").rename(here / "folder" / "m.gguf")
    if target == "m.gguf":
        file = file.rename(here / "m.gguf")
    argv = [target, "-v", "-o", "o.json", "--use-lockfile"]
    said = loom("generate", *argv)
    named = [f"INFO: MODEL_FILE={file.resolve()}", "INFO: OUTPUT_PATH=o.json"]
    at = said.index(named[0])
    assert said[at : at + 2] == named
    assert set(named) <= set(loom("model", *argv[:-1]))
    assert len(said) == len(set(said))
    assert count_naming(said, "--use-lockfile") == 1


def test_verbose_names_a_hub_model_and_nothing_for_a_path_that_is_not_there(
    loom: _Loom,
) -> None:
    """Before the run is refused: ``loom model -v`` says the same."""
    url = "https://huggingface.co/o/m"
    argv = [url, "--offline", "-v", "-o", "o.json"]
    said = [loom(command, *argv, status=1)[1:3] for command in ("generate", "model")]
    assert said[0] == ["INFO: HF_MODEL=o/m", "INFO: OUTPUT_PATH=o.json"] == said[1]
    lines = loom("generate", "gone.gguf", "-v", "-o", "o.json", status=1)
    assert [line.split(":")[0] for line in lines] == ["ERROR"]
