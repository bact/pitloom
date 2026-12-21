# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""``--provenance-scan`` on every surface: ``loom model``, ``loom project``
and the library (a model folder, a project), the SBOM each writes (the
kit's claims and edge, schema-valid, no temporary path, byte-identical
across runs whose kit output differs in its timings), and the routes that
cannot run it: a
``[tool.pitloom]`` key (the Hatchling build hook among them), a Hugging Face
model, a Git URL, a companion flag without the scan. The kit is a fake
(:mod:`tests._fake_kit`).

See also: :mod:`tests.enrich.provenance_kit.test_runner` (the runs) and
:mod:`tests.enrich.provenance_kit.test_enricher` (the claims).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import dataclasses
import functools
import json
import logging
import sys
from pathlib import Path
from typing import Any

import pytest

from pitloom import __main__, assemble
from pitloom.assemble import (
    _model_generator,
    generate,
    generate_model_sbom,
    generate_project_sbom,
)
from pitloom.cli.commands import model as model_command
from pitloom.cli.parser import _build_parser
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.config import PitloomConfig, read_pitloom_config
from pitloom.core.inert_options import GIT_MODEL
from pitloom.core.provenance_scan_options import ProvenanceScanOptions
from tests._author_routes import CREATED, hook_sbom, isolate
from tests._fake_kit import kit_record, write_fake_kit
from tests._provenance_kit import make_hf_folder
from tests._spdx3_validate import assert_spdx3_valid

pytestmark = pytest.mark.platform  # processes, paths, argv

_BASE = "distilbert/distilgpt2"
_CARD = f"---\nbase_model:\n- {_BASE}\n---\n# ft\n"
#: The edges of the fake's answers beside that card: the card's own base
#: model, and the other model the scan's weights match.
_DECLARED = ("descendantOf", _BASE, "")
_MATCHED = ("other", "gpt2", "weight match: sharesWeightsWith")
#: The claim of a compare that confirms the card's base model.
_AGREES = (
    "base_model_match: Source: model.safetensors | Kind: artifact-content | "
    "Asserter: sbom-tool | Method: matched | Tool: cisco-ai-provenance-kit 1.2.0 | "
    f"Basis: detected | Agrees: README.md | Value: {_BASE} | Note: "
)


@pytest.fixture(autouse=True)
def _isolated(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    pytest.importorskip("safetensors")
    isolate(tmp_path, monkeypatch)


def _folder(base: Path) -> Path:
    folder = make_hf_folder(base / "ft")
    (folder / "README.md").write_text(_CARD, encoding="utf-8")
    return folder


def _project(base: Path, extra: str = "") -> Path:
    project = base / "demo"
    (project / "demo").mkdir(parents=True)
    (project / "demo" / "__init__.py").write_bytes(b"")
    _folder(project / "demo")
    (project / "pyproject.toml").write_text(
        '[build-system]\nrequires = ["hatchling"]\nbuild-backend = "hatchling.build"\n'
        '[project]\nname = "demo"\nversion = "1.0.0"\n'
        f"[tool.pitloom]\nenrich = true\n{extra}"
        '[tool.hatch.build.targets.wheel]\npackages = ["demo"]\n',
        encoding="utf-8",
    )
    return project


def _edges(sbom: str) -> list[tuple[str, str, str]]:
    """Each lineage edge: its type, the model it points at, its comment."""
    graph: list[dict[str, Any]] = json.loads(sbom)["@graph"]
    names = {e["spdxId"]: e.get("name") for e in graph if "spdxId" in e}
    return sorted(
        (r["relationshipType"], str(names[r["to"][0]]), r.get("comment", ""))
        for r in graph
        if r["type"] == "Relationship" and "Relationship-lineage" in r["spdxId"]
    )


def _cli(mp: pytest.MonkeyPatch, base: Path, *args: str | Path) -> str:
    out = base / "out.json"
    mp.setattr(sys, "argv", ["loom", *map(str, args), "-o", str(out)])
    assert __main__.main() == 0
    return out.read_text(encoding="utf-8")


def _checked(sbom: str, base: Path) -> None:
    """Schema-valid, and no temporary or test path in it."""
    for spelling in (str(base), base.as_posix(), "pitloom-kit-"):
        assert spelling not in sbom
        assert json.dumps(spelling)[1:-1] not in sbom
    out = base / "check.json"
    out.write_text(sbom, encoding="utf-8")
    assert_spdx3_valid(out)


def test_loom_model_runs_the_kit_and_records_its_edge(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    kit = write_fake_kit(tmp_path / "kit")
    folder = _folder(tmp_path)
    sbom = _cli(
        monkeypatch,
        tmp_path,
        "model",
        folder,
        "--enrich",
        "--provenance-scan",
        "--provenance-kit-command",
        kit,
    )
    assert _edges(sbom) == [_DECLARED, _MATCHED]
    assert [r["argv"][0] for r in kit_record(tmp_path / "kit")] == ["scan", "compare"]
    assert _AGREES in sbom and "Technique: weight-comparison" in sbom
    _checked(sbom, tmp_path)


def test_the_library_runs_it_and_two_runs_give_the_same_bytes(tmp_path: Path) -> None:
    """The fake's compare stamps the time it ran; the SBOM does not move."""
    kit = write_fake_kit(tmp_path / "kit")
    folder = _folder(tmp_path)
    scan = ProvenanceScanOptions(command=kit)
    sboms = [
        generate_model_sbom(
            folder, enrich=True, provenance_scan=scan, creation_metadata=CREATED
        )
        for _ in range(2)
    ]
    stamps = {r["argv"][0]: r for r in kit_record(tmp_path / "kit")}
    assert len(kit_record(tmp_path / "kit")) == 4 and stamps
    assert sboms[0] == sboms[1]
    assert _edges(sboms[0]) == [_DECLARED, _MATCHED] and _AGREES in sboms[0]
    _checked(sboms[0], tmp_path)


@pytest.mark.parametrize("surface", ["cli", "library"])
def test_a_project_scan_offline_compares_a_cached_base(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    surface: str,
) -> None:
    """Offline mode does not stop a compare with a cached base model (it
    makes no network request): both runs offline, said by one ``INFO:``."""
    caplog.set_level(logging.INFO, logger="pitloom")
    kit = write_fake_kit(tmp_path / "kit")
    project = _project(tmp_path)
    if surface == "cli":
        sbom = _cli(
            monkeypatch,
            tmp_path,
            "project",
            project,
            "--offline",
            "--provenance-scan",
            "--provenance-kit-command",
            kit,
        )
    else:
        sbom = generate_project_sbom(
            project,
            offline=True,
            provenance_scan=ProvenanceScanOptions(command=kit),
            creation_metadata=CREATED,
        )
    runs = kit_record(tmp_path / "kit")
    assert [r["argv"][0] for r in runs] == ["scan", "compare"]
    assert all(r["env"]["HF_HUB_OFFLINE"] == "1" for r in runs)
    assert not [m for m in caplog.messages if "not compared with declared" in m]
    said = [
        r.getMessage()
        for r in caplog.records
        if getattr(r, "pitloom_code", None) == "provenance-scan-no-effect/offline"
    ]
    assert len(said) == 1 and _BASE in said[0]
    assert _edges(sbom) == [_DECLARED, _MATCHED] and _AGREES in sbom
    _checked(sbom, tmp_path)


def test_a_config_key_never_opts_in_nor_does_the_hook(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    kit = write_fake_kit(tmp_path / "bin")
    monkeypatch.setenv("PATH", str(kit.parent))
    project = _project(tmp_path, "provenance-scan = true\n")
    hooked = hook_sbom(project)
    cli = _cli(monkeypatch, tmp_path, "project", project, "--offline")
    assert kit_record(tmp_path / "bin") == []
    assert _edges(hooked) == _edges(cli) == [_DECLARED]
    unknown = [
        r
        for r in caplog.records
        if getattr(r, "pitloom_code", None) == "config-unknown-key"
    ]
    assert unknown and all("provenance-scan" in r.getMessage() for r in unknown)


def test_the_hook_runs_no_kit_whatever_its_configuration_holds(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """No key asks for a scan; were one to reach the hook's configuration,
    a build would still start no kit."""
    kit = write_fake_kit(tmp_path / "bin")
    monkeypatch.setenv("PATH", str(kit.parent))

    def _asking(*args: Any, **kwargs: Any) -> PitloomConfig:
        config = read_pitloom_config(*args, **kwargs)
        return dataclasses.replace(config, provenance_scan=ProvenanceScanOptions())

    # The name the hook's module calls.
    monkeypatch.setattr("pitloom.plugins.hatch.read_pitloom_config", _asking)
    hooked = hook_sbom(_project(tmp_path))
    assert _edges(hooked) == [_DECLARED]
    assert kit_record(tmp_path / "bin") == []


def test_a_hugging_face_model_says_the_scan_has_no_effect(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    kit = write_fake_kit(tmp_path / "bin")
    monkeypatch.setenv("PATH", str(kit.parent))

    def _read(*_args: object, **_kwargs: object) -> AiModelMetadata:
        return AiModelMetadata(name="gpt2", extra_data={"hf.model_id": "o/gpt2"})

    monkeypatch.setattr(_model_generator, "read_huggingface", _read)
    generate_model_sbom("o/gpt2", provenance_scan=True, creation_metadata=CREATED)
    assert kit_record(tmp_path / "bin") == []
    (said,) = [
        m for m in caplog.messages if "--provenance-scan" in m or "provenance_scan" in m
    ]
    assert "has no effect for a Hugging Face model" in said


def test_a_git_url_says_the_scan_has_no_effect(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """Library and CLI: the scan is settled before any fetch or read."""

    @functools.wraps(assemble.generate_git_sbom)  # its signature: what it takes
    def _fetched(*_args: object, **_kwargs: object) -> str:
        return "{}"

    monkeypatch.setattr(assemble, "generate_git_sbom", _fetched)
    generate("https://example.invalid/o/r.git", provenance_scan=True)
    args = _build_parser().parse_args(["model", "x", "--provenance-scan"])
    monkeypatch.setattr(model_command, "generate_model_sbom", lambda *_a, **_k: "{}")
    # pylint: disable-next=protected-access
    model_command._write_model_sbom(
        args, tmp_path / "m", tmp_path / "o.json", kind=GIT_MODEL, subject="https://h/r"
    )
    said = [m for m in caplog.messages if "has no effect for a Git URL target" in m]
    assert len(said) == 2


def test_a_companion_flag_without_the_scan_warns_once(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.WARNING)
    kit = write_fake_kit(tmp_path / "kit")
    folder = _folder(tmp_path)
    _cli(
        monkeypatch,
        tmp_path,
        "model",
        folder,
        "--provenance-kit-command",
        kit,
        "--provenance-scan-timeout",
        "9",
    )
    assert kit_record(tmp_path / "kit") == []
    said = [
        m for m in caplog.messages if "has no effect without --provenance-scan" in m
    ]
    assert [m.split(": ")[2].split(" ")[0] for m in said] == [
        "--provenance-kit-command",
        "--provenance-scan-timeout",
    ]


def test_no_kit_anywhere_stops_loom_model_and_writes_nothing(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setenv("PATH", str(tmp_path / "empty"))
    out = tmp_path / "out.json"
    argv = ["loom", "model", str(_folder(tmp_path)), "--provenance-scan"]
    monkeypatch.setattr(sys, "argv", [*argv, "-o", str(out)])
    assert __main__.main() == 1
    lines = [ln for ln in capsys.readouterr().err.splitlines() if ": " in ln]
    assert [ln for ln in lines if ln.startswith(("ERROR: ", "WARNING: "))] == [
        "ERROR: loom model: provenancekit is not on PATH; no provenance scan "
        "can run [provenance-kit-missing]"
    ]
    assert not out.exists()


@pytest.mark.parametrize(
    ("version", "said"),
    [
        ("1.2.0", None),
        (
            "1.2.0-custom_x",
            "provenancekit 1.2.0-custom_x is not a version Pitloom can compare; "
            "tested with ==1.2.*; support unconfirmed",
        ),
    ],
    ids=["tested", "not-pep-440"],
)
def test_a_version_read_is_on_each_claim(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, version: str, said: str | None
) -> None:
    """A version stated, compared or not, is recorded as stated; the
    warning names it so."""
    kit = write_fake_kit(tmp_path / "kit", version=version)
    sbom = generate_model_sbom(
        _folder(tmp_path),
        enrich=True,
        provenance_scan=ProvenanceScanOptions(command=kit),
        creation_metadata=CREATED,
    )
    assert sbom.count(f"Tool: cisco-ai-provenance-kit {version} |") >= 3
    warned = [
        r.getMessage()
        for r in caplog.records
        if getattr(r, "pitloom_code", None) == "provenance-kit-unsupported"
    ]
    assert warned == ([] if said is None else [said])


def test_a_named_batch_file_stops_loom_model_with_its_code(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    kit = tmp_path / "provenancekit.cmd"
    kit.write_bytes(b"@echo off\r\n")
    out = tmp_path / "out.json"
    argv = ["loom", "model", str(_folder(tmp_path)), "--provenance-scan"]
    argv += ["--provenance-kit-command", str(kit), "-o", str(out)]
    monkeypatch.setattr(sys, "argv", argv)
    assert __main__.main() == 1
    errors = [ln for ln in capsys.readouterr().err.splitlines() if "ERROR: " in ln]
    assert len(errors) == 1 and "not run as the provenance kit: " in errors[0]
    assert errors[0].endswith("[provenance-scan-unusable/kit-command]")
    assert not out.exists()
