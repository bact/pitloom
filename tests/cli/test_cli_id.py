# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for `loom id generate`/`id import` through the CLI entry point."""

from __future__ import annotations

import argparse
import runpy
import sys
from pathlib import Path
from typing import Any

import pytest

from pitloom import __main__
from pitloom.cli.id import _load_or_create_registry, _run_id_command
from pitloom.cli.parser import _build_parser
from pitloom.id_registry import (
    AI_PACKAGE_TYPE,
    DATASET_PACKAGE_TYPE,
    DEFAULT_ID_REGISTRY_FILENAME,
    FILE_TYPE,
    PACKAGE_TYPE,
    IdRegistry,
)

FIXTURE_DIR = Path(__file__).parent.parent / "fixtures"
SAFETENSORS_FIXTURE = (
    FIXTURE_DIR / "aimodels" / "safetensors" / "whisper-tiny-random.safetensors"
)
ONNX_FIXTURE = FIXTURE_DIR / "aimodels" / "onnx" / "squeezenet1.1-7.onnx"


def test_id_import_cli_end_to_end(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """`loom id import` smoke test through main(): harvests ids from a real
    SBOM produced by `loom project`."""
    pyproject_content = """\
[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[project]
name = "importable-pkg"
version = "1.0.0"
"""
    (tmp_path / "pyproject.toml").write_text(pyproject_content, encoding="utf-8")
    monkeypatch.chdir(tmp_path)

    sbom_path = tmp_path / "importable-pkg-1.0.0.spdx3.json"
    monkeypatch.setattr(sys, "argv", ["loom", "project", str(tmp_path)])
    assert __main__.main() == 0
    assert sbom_path.exists()

    registry_path = tmp_path / DEFAULT_ID_REGISTRY_FILENAME
    monkeypatch.setattr(
        sys,
        "argv",
        ["loom", "id", "import", str(sbom_path), "--id-registry", str(registry_path)],
    )
    assert __main__.main() == 0

    assert registry_path.exists()
    registry = IdRegistry.load(registry_path)
    # The imported package keyed by the name and version its SBOM states.
    assert registry.get(PACKAGE_TYPE, "importable-pkg@1.0.0") is not None
    assert registry.get(PACKAGE_TYPE, "importable-pkg") is None


def test_id_generate_registry_load_fails(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    # _load_or_create_registry returns None when it fails (e.g. invalid JSON)
    registry_path = tmp_path / DEFAULT_ID_REGISTRY_FILENAME
    registry_path.write_text("invalid json")

    monkeypatch.setattr(
        sys, "argv", ["loom", "id", "generate", "--id-registry", str(registry_path)]
    )
    result = __main__.main()
    assert result == 1


def test_id_generate_no_paths(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    empty_dir = tmp_path / "empty"
    empty_dir.mkdir()
    monkeypatch.chdir(empty_dir)

    # We provide no paths and the default path resolution fails. -o names
    # the target explicitly: no project config to declare id-registry here,
    # so an explicit flag is required to get past registry resolution and
    # reach the "no source/data directories" check this test targets.
    registry_path = empty_dir / "registry.json"
    monkeypatch.setattr(
        sys, "argv", ["loom", "id", "generate", "--id-registry", str(registry_path)]
    )
    result = __main__.main()
    assert result == 1
    assert (
        "ERROR: loom id generate: no source or data directory under"
        in capsys.readouterr().err
    )


def test_id_generate_uses_project_own_id_registry_key_no_hint(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """No ``--id-registry`` flag: the project's own ``[tool.pitloom]
    id-registry`` key is used, and (since the path did come from that
    key) the "add to [tool.pitloom]" hint is not logged."""
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "a.py").write_text("x = 1\n")
    (tmp_path / "pyproject.toml").write_text(
        '[project]\nname = "demo"\nversion = "0.1.0"\n\n'
        '[tool.pitloom]\nid-registry = "custom/registry.json"\n'
    )
    monkeypatch.chdir(tmp_path)

    parser = _build_parser()
    args = parser.parse_args(["id", "generate"])
    with caplog.at_level("INFO"):
        exit_code = _run_id_command(args)

    assert exit_code == 0
    registry_path = tmp_path / "custom" / "registry.json"
    assert registry_path.is_file()
    assert "to use this registry" not in caplog.text


def test_id_import_uses_cwd_own_id_registry_key_no_hint(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """``id import`` reads its cwd's own ``[tool.pitloom] id-registry``
    (import's project dir is always cwd): when the path came from that
    key, the "add to [tool.pitloom]" hint is not logged."""
    (tmp_path / "pyproject.toml").write_text(
        '[project]\nname = "demo"\nversion = "0.1.0"\n\n'
        '[tool.pitloom]\nid-registry = "custom/registry.json"\n'
    )
    sbom_path = tmp_path / "external.spdx3.json"
    sbom_path.write_text(
        '{"@context": "https://spdx.org/rdf/3.0.1/spdx-context.jsonld", "@graph": []}',
        encoding="utf-8",
    )
    monkeypatch.chdir(tmp_path)

    parser = _build_parser()
    args = parser.parse_args(["id", "import", str(sbom_path)])
    with caplog.at_level("INFO"):
        exit_code = _run_id_command(args)

    assert exit_code == 0
    assert (tmp_path / "custom" / "registry.json").is_file()
    assert "to use this registry" not in caplog.text


def test_id_import_sbom_not_found(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    nonexistent = tmp_path / "does_not_exist.json"
    monkeypatch.setattr(sys, "argv", ["loom", "id", "import", str(nonexistent)])
    result = __main__.main()
    assert result == 1
    assert "ERROR: loom id import: SBOM file not found" in capsys.readouterr().err


def test_id_import_registry_load_fails(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    sbom_path = tmp_path / "valid.json"
    sbom_path.write_text("{}")

    registry_path = tmp_path / DEFAULT_ID_REGISTRY_FILENAME
    registry_path.write_text("invalid json")

    monkeypatch.setattr(
        sys,
        "argv",
        ["loom", "id", "import", str(sbom_path), "--id-registry", str(registry_path)],
    )
    result = __main__.main()
    assert result == 1


@pytest.mark.uncoded_output(r"^ERROR: loom id import: Simulated failure$")
def test_id_import_fails(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    sbom_path = tmp_path / "valid.json"
    sbom_path.write_text("{}")

    # Force an exception during import_sbom

    def fake_import(*args: Any, **kwargs: Any) -> Any:
        raise ValueError("Simulated failure")

    monkeypatch.setattr(IdRegistry, "import_sbom", fake_import)

    registry_path = tmp_path / "registry.json"
    monkeypatch.setattr(
        sys,
        "argv",
        ["loom", "id", "import", str(sbom_path), "--id-registry", str(registry_path)],
    )
    result = __main__.main()
    assert result == 1
    # An uncoded error is relayed as it is, by the command's error handler.
    assert capsys.readouterr().err == "ERROR: loom id import: Simulated failure\n"


def test_id_cli_invalid_command() -> None:
    # argparse will normally catch this, but if we bypass it
    # or test `_run_id_command` directly
    args = argparse.Namespace(id_command="invalid")
    result = _run_id_command(args)
    assert result == 1


def test_id_generate_cli_entity_flag(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`--entity NAME[:TYPE]` registers entities up front, before the model
    file exists, so loom.set_model() can already share the id."""
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "raw.txt").write_text("raw\n")
    monkeypatch.chdir(tmp_path)

    registry_path = tmp_path / DEFAULT_ID_REGISTRY_FILENAME
    parser = _build_parser()
    args = parser.parse_args(
        [
            "id",
            "generate",
            "data",
            "--id-registry",
            str(registry_path),
            "--entity",
            "sentimentdemo",
            "--entity",
            "other:dataset_DatasetPackage",
        ]
    )
    exit_code = _run_id_command(args)
    assert exit_code == 0

    registry = IdRegistry.load(registry_path)
    entry = registry.get(AI_PACKAGE_TYPE, "sentimentdemo")
    assert entry is not None  # non-vacuous
    assert entry.spdx_id.endswith("#AIPackage-1")
    assert registry.get(DATASET_PACKAGE_TYPE, "other") is not None
    assert registry.get(FILE_TYPE, "data/raw.txt") is not None


_HF_IMDB = "https://huggingface.co/datasets/imdb"
_DRIVE_PATH = "C:\\data\\t.txt"


@pytest.mark.parametrize(
    ("spec", "expected"),
    [
        (f"{_HF_IMDB}:{DATASET_PACKAGE_TYPE}", (DATASET_PACKAGE_TYPE, _HF_IMDB)),
        (_HF_IMDB, (AI_PACKAGE_TYPE, _HF_IMDB)),
        (f"{_DRIVE_PATH}:{DATASET_PACKAGE_TYPE}", (DATASET_PACKAGE_TYPE, _DRIVE_PATH)),
        (_DRIVE_PATH, (AI_PACKAGE_TYPE, _DRIVE_PATH)),
        ("m:ai_AIPackage", (AI_PACKAGE_TYPE, "m")),
        ("model:v2", (AI_PACKAGE_TYPE, "model:v2")),
        ("http://h:8080", (AI_PACKAGE_TYPE, "http://h:8080")),
    ],
    ids=["url", "url-no-type", "drive", "drive-no-type", "plain", "colon-name"]
    + ["port"],
)
def test_id_generate_entity_spec_splits_at_the_last_known_type(
    tmp_path: Path, spec: str, expected: tuple[str, str]
) -> None:
    """``NAME:TYPE`` splits at the last ``:``, and only when what follows is
    a registry type: a URL's or a drive letter's ``:`` stays in NAME."""
    registry_path = tmp_path / "reg.json"
    args = _build_parser().parse_args(
        ["id", "generate", str(tmp_path), "--project-dir", str(tmp_path)]
        + ["-o", str(registry_path), "-e", spec]
    )

    assert _run_id_command(args) == 0

    loaded = IdRegistry.load(registry_path)
    assert [key for key in loaded.elements if key[0] != FILE_TYPE] == [expected]


@pytest.mark.parametrize(
    "spec",
    [
        "m:dataset_Datasetpackage",
        "m:AI_AIPackage",
        "m:software_Snippet",
        ":ai_AIPackage",
        "",
        ":",
        "m:",
        "m:ai_AIPackage:",
        "m: software_File",
        "m:software_File ",
        "m:ai_AIPackage\n",
        "m\tn",
        " \u00a0:ai_AIPackage",
        "m:software_Snippet ",
        "m: Software_File",
        "@1.0:software_Package",
        " @1.0:software_Package",
    ],
    ids=["typo", "case-typo", "unsupported", "no-name", "empty", "colon"]
    + ["no-type", "trailing-colon", "space-type", "type-space", "newline"]
    + ["control", "blank-name", "unknown-type-space", "case-type-space"]
    + ["package-no-name", "package-blank-name"],
)
def test_id_generate_entity_spec_rejects_an_unknown_type(
    spec: str, capsys: pytest.CaptureFixture[str]
) -> None:
    """A ``prefix_Name`` suffix that is not a registry type is a typo, not
    part of NAME: exit 2, the argparse way."""
    with pytest.raises(SystemExit) as exc_info:
        _build_parser().parse_args(["id", "generate", "-e", spec])

    assert exc_info.value.code == 2
    assert "argument -e/--entity" in capsys.readouterr().err


def test_id_generate_entity_flag_hits_env_lookup(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`--entity PyYAML@6.0:software_Package` registers the package under
    its declared (mixed-case) name and version; a later
    ``generate_env_sbom()`` lookup, which only has pipdeptree's lowercased
    ``key`` and ``installed_version`` to query with, must still hit it --
    ``IdRegistry``'s own PEP 503 and PEP 440 canonicalization
    (:func:`pitloom.id_registry._types._element_key`) is what makes a raw
    ``--entity`` registration and a real deployed-dependency lookup agree,
    not anything specific to harvest."""
    # pylint: disable=import-outside-toplevel
    import json
    import subprocess
    from unittest.mock import patch

    from pitloom.assemble import generate_env_sbom
    from pitloom.core.creation import CreationMetadata

    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "raw.txt").write_text("raw\n")
    monkeypatch.chdir(tmp_path)
    registry_path = tmp_path / DEFAULT_ID_REGISTRY_FILENAME
    parser = _build_parser()
    args = parser.parse_args(
        [
            "id",
            "generate",
            "data",
            "--id-registry",
            str(registry_path),
            "--entity",
            "PyYAML@6.0:software_Package",
        ]
    )
    assert _run_id_command(args) == 0
    tree = [
        {
            "package": {
                "key": "pyyaml",
                "package_name": "PyYAML",
                "installed_version": "6.0",
            }
        }
    ]
    fake_result = subprocess.CompletedProcess(
        args=["pipdeptree", "--json"],
        returncode=0,
        stdout=json.dumps(tree),
        stderr="",
    )
    entry = IdRegistry.load(registry_path).get(PACKAGE_TYPE, "pyyaml@6")
    assert entry is not None
    registered_id = entry.spdx_id

    with patch("pitloom.extract.env.run_timed", return_value=fake_result):
        sbom = generate_env_sbom(
            id_registry=registry_path,
            creation_metadata=CreationMetadata(
                creation_datetime="2026-01-01T00:00:00+00:00"
            ),
        )

    graph = json.loads(sbom)["@graph"]
    pyyaml_pkg = next(
        e
        for e in graph
        if e.get("type") == "software_Package" and e.get("name") == "pyyaml"
    )
    assert pyyaml_pkg["spdxId"] == registered_id


def test_load_or_create_registry_fails(tmp_path: Path) -> None:
    """A present-but-unloadable registry raises -- never returns None."""
    registry_path = tmp_path / DEFAULT_ID_REGISTRY_FILENAME
    registry_path.write_text("invalid json")

    with pytest.raises(ValueError, match="not valid JSON for the ID registry"):
        _load_or_create_registry(registry_path, "proj")


def test_main_returns_1_when_parsed_args_have_no_func(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Defensive fallback: if a future parser change ever produced a
    Namespace with no ``func`` (the live parser's ``required=True``
    subparsers normally prevent this via SystemExit before main() is
    reached), main() returns 1 rather than crashing on the missing
    attribute."""

    # pylint: disable-next=too-few-public-methods
    class _FakeParser:
        def parse_args(self) -> argparse.Namespace:
            return argparse.Namespace()

    monkeypatch.setattr(__main__, "_build_parser", _FakeParser)
    assert __main__.main() == 1


def test_module_entrypoint_exits_with_main_return_code(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Running ``python -m pitloom`` (the ``if __name__ == "__main__":``
    guard) calls ``sys.exit(main())``.

    Uses ``runpy.run_path`` (not ``run_module``): by the time this test
    runs, ``pitloom.__main__`` is already in ``sys.modules`` (imported
    above for ``__main__.main()``), and ``run_module`` documents +
    raises a ``RuntimeWarning`` for exactly that "already imported"
    case; the test executes the file directly instead.
    """
    monkeypatch.setattr(sys, "argv", ["pitloom", "id", "generate", "--help"])
    with pytest.raises(SystemExit) as exc_info:
        runpy.run_path(__main__.__file__, run_name="__main__")
    assert exc_info.value.code == 0
