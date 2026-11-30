# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A scan asked for with no kit to run stops the run, on every surface that
can scan (``loom model``, ``project``, ``generate``, ``enrich``,
``embed-wheel --project-dir``, the library): one ``ERROR:``, exit 1, nothing
written, found before any model is read or build runs, once per batch. Where
the flag has no effect, no kit is looked for: the no-effect warning, exit 0.
A kit the system will not start stops it too. Every test pins ``PATH``.

See also: :mod:`tests.enrich.provenance_kit.test_kit_version_surfaces` (the
version warning on these surfaces) and
:mod:`tests.enrich.provenance_kit.test_kit_executable` (the lookup).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import functools
import sys
import zipfile
from collections.abc import Callable
from pathlib import Path

import pytest

from pitloom import __main__, assemble
from pitloom.assemble import (
    _generators,
    _model_enrich,
    _model_generator,
    enrich_model,
    generate,
    generate_model_sbom,
    generate_project_sbom,
)
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.config import PitloomConfig
from pitloom.core.provenance_scan_options import ProvenanceScanOptions
from pitloom.embed import EmbedFileCache
from pitloom.messages import CodedFileNotFoundError, CodedRuntimeError, code_of
from tests._author_routes import CREATED, isolate
from tests._model_fixtures import make_hf_folder
from tests._provenance_kit import kit_project as project
from tests._provenance_kit import kit_wheel, unstartable_kit
from tests.assemble.conftest import _make_sdist

pytestmark = pytest.mark.platform  # processes, paths, argv, PATH

_MISSING = "provenance-kit-missing"
#: The line, after the command's own frame (``loom model: ``).
_MISSING_LINE = f"provenancekit is not on PATH; no provenance scan can run [{_MISSING}]"


@pytest.fixture(autouse=True)
def _no_kit(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    pytest.importorskip("safetensors")
    isolate(tmp_path, monkeypatch)
    (tmp_path / "empty").mkdir()
    monkeypatch.setenv("PATH", str(tmp_path / "empty"))


def wheels(base: Path) -> list[Path]:
    return [kit_wheel(base / name) for name in ("a", "b")]


def _wheel_holds_an_sbom(wheel: Path) -> bool:
    with zipfile.ZipFile(wheel) as zf:
        return any("/sboms/" in name for name in zf.namelist())


def loom(
    mp: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], *args: str | Path
) -> tuple[int, list[str]]:
    """Exit status of ``loom *args*`` and its tagged stderr lines."""
    mp.setattr(sys, "argv", ["loom", *map(str, args)])
    status = __main__.main()
    err = capsys.readouterr().err.splitlines()
    return status, [ln for ln in err if ln.startswith(("ERROR: ", "WARNING: "))]


def _model_args(base: Path) -> tuple[str | Path, ...]:
    return ("model", make_hf_folder(base / "ft"))


def _enrich_args(base: Path) -> tuple[str | Path, ...]:
    return ("enrich", make_hf_folder(base / "ft") / "model.safetensors")


_CLI: dict[str, Callable[[Path], tuple[str | Path, ...]]] = {
    "model": _model_args,
    "project": lambda base: ("project", project(base), "--offline"),
    "generate": lambda base: ("generate", project(base), "--offline"),
    "project-no-model": lambda base: ("project", project(base, models=0)),
    "enrich": _enrich_args,
}


@pytest.mark.parametrize("route", _CLI)
def test_no_kit_stops_each_command_with_one_error_and_writes_nothing(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    route: str,
) -> None:
    out = tmp_path / "out.json"
    args = (*_CLI[route](tmp_path), "--provenance-scan", "-o", out)
    assert loom(monkeypatch, capsys, *args) == (
        1,
        [f"ERROR: loom {args[0]}: {_MISSING_LINE}"],
    )
    assert not out.exists()


def test_no_kit_stops_an_embed_batch_once_before_any_wheel(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    root = project(tmp_path)
    built = wheels(tmp_path)
    before = [w.read_bytes() for w in built]
    args: list[str | Path] = ["embed-wheel", *built, "--project-dir", root]
    status, lines = loom(monkeypatch, capsys, *args, "--provenance-scan")
    assert (status, [ln for ln in lines if ln.startswith("ERROR: ")]) == (
        1,
        [f"ERROR: loom embed-wheel: {_MISSING_LINE}"],
    )
    assert [w.read_bytes() for w in built] == before
    assert not any(_wheel_holds_an_sbom(w) for w in built)


def _forbidden(*_args: object, **_kwargs: object) -> object:
    raise AssertionError("read or built before the kit was looked for")


@pytest.mark.parametrize(
    ("module", "step", "call"),
    [
        (_model_generator, "read_local_model", "model"),
        (_model_enrich, "read_local_model", "enrich"),
        (_generators, "get_wheel_files", "project"),
        (_generators, "scan_project_for_ai_models", "project"),
    ],
    ids=["model-read", "enrich-read", "project-discovery-and-build", "project-scan"],
)
# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def test_the_library_raises_the_coded_error_before_any_read_or_build(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    module: object,
    step: str,
    call: str,
) -> None:
    monkeypatch.setattr(module, step, _forbidden)
    out = tmp_path / "out.json"
    runs: dict[str, Callable[[], str]] = {
        "model": lambda: generate_model_sbom(
            make_hf_folder(tmp_path / "ft"), provenance_scan=True, output_path=out
        ),
        "enrich": lambda: enrich_model(
            make_hf_folder(tmp_path / "ft") / "model.safetensors",
            provenance_scan=True,
            output_path=out,
        ),
        "project": lambda: generate_project_sbom(
            project(tmp_path), provenance_scan=True, output_path=out
        ),
    }
    with pytest.raises(CodedFileNotFoundError) as caught:
        runs[call]()
    assert code_of(caught.value) == _MISSING
    assert not out.exists()


def test_the_library_embed_looks_before_discovery_and_once_per_batch(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A library batch: each call raises, before discovery; nothing
    embedded."""
    monkeypatch.setattr(EmbedFileCache, "resolve", _forbidden)
    root = project(tmp_path)
    built = wheels(tmp_path)
    overrides = assemble.ConfigOverrides(provenance_scan=True)
    with EmbedFileCache() as cache:
        for wheel in built:
            with pytest.raises(CodedFileNotFoundError) as caught:
                assemble.embed_wheel_sbom(
                    wheel, project_dir=root, overrides=overrides, file_cache=cache
                )
            assert code_of(caught.value) == _MISSING
    assert not any(_wheel_holds_an_sbom(w) for w in built)


def _hub_model(*_args: object, **_kwargs: object) -> AiModelMetadata:
    return AiModelMetadata(name="gpt2", extra_data={"hf.model_id": "o/gpt2"})


def _hub_args(base: Path, mp: pytest.MonkeyPatch) -> tuple[str | Path, ...]:
    del base
    mp.setattr(_model_generator, "read_huggingface", _hub_model)
    return ("model", "o/gpt2")


def _wheel_args(base: Path, mp: pytest.MonkeyPatch) -> tuple[str | Path, ...]:
    del mp
    return ("wheel", kit_wheel(base))


def _embed_args(base: Path, mp: pytest.MonkeyPatch) -> tuple[str | Path, ...]:
    del mp
    return ("embed-wheel", kit_wheel(base))


_INERT: dict[str, Callable[[Path, pytest.MonkeyPatch], tuple[str | Path, ...]]] = {
    "hub-model": _hub_args,
    "wheel": _wheel_args,
    "embed-wheel-no-project": _embed_args,
}


@pytest.mark.parametrize("route", _INERT)
def test_where_the_scan_has_no_effect_a_missing_kit_is_no_error(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    route: str,
) -> None:
    args = _INERT[route](tmp_path, monkeypatch)
    out = () if route == "embed-wheel-no-project" else ("-o", tmp_path / "o.json")
    status, lines = loom(monkeypatch, capsys, *args, "--provenance-scan", *out)
    assert status == 0
    (said,) = [ln for ln in lines if "--provenance-scan" in ln]
    assert said.startswith("WARNING: ") and said.endswith("[option-no-effect]")
    assert not [ln for ln in lines if _MISSING in ln]


def _git_url(base: Path, mp: pytest.MonkeyPatch) -> str:
    del base

    @functools.wraps(assemble.generate_git_sbom)  # its signature: what it takes
    def _fetched(*_args: object, **_kwargs: object) -> str:
        return "{}"

    mp.setattr(assemble, "generate_git_sbom", _fetched)
    return generate("https://example.invalid/o/r.git", provenance_scan=True)


def _hub(base: Path, mp: pytest.MonkeyPatch) -> str:
    del base
    mp.setattr(_model_generator, "read_huggingface", _hub_model)
    return generate_model_sbom(
        "o/gpt2", provenance_scan=True, creation_metadata=CREATED
    )


def _sdist(base: Path, mp: pytest.MonkeyPatch) -> str:
    del mp
    metadata = b"Metadata-Version: 2.1\nName: demo\nVersion: 1.0.0\n"
    sdist = _make_sdist(base, members={"PKG-INFO": metadata})
    return generate(sdist, provenance_scan=True, creation_metadata=CREATED)


_INERT_LIBRARY: dict[str, Callable[[Path, pytest.MonkeyPatch], str]] = {
    "git-url": _git_url,
    "hub-model": _hub,
    "sdist": _sdist,
}


@pytest.mark.parametrize("route", _INERT_LIBRARY)
def test_where_the_library_scan_has_no_effect_no_kit_is_looked_for(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    route: str,
) -> None:
    assert _INERT_LIBRARY[route](tmp_path, monkeypatch)
    codes = [getattr(r, "pitloom_code", None) for r in caplog.records]
    said = [
        r.getMessage() for r in caplog.records if "provenance_scan" in r.getMessage()
    ]
    assert len(said) == 1 and "has no effect" in said[0]
    assert "option-no-effect" in codes and _MISSING not in codes


def test_a_kit_that_cannot_be_started_stops_loom_model(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    kit = unstartable_kit(tmp_path / "kit")
    out = tmp_path / "out.json"
    args = (*_model_args(tmp_path), "--provenance-scan")
    status, lines = loom(
        monkeypatch, capsys, *args, "--provenance-kit-command", kit, "-o", out
    )
    assert status == 1 and not out.exists()
    (error,) = [ln for ln in lines if ln.startswith("ERROR: ")]
    assert ": could not be started as the provenance kit: " in error
    assert error.endswith("[provenance-scan-unusable/start]")
    assert not [ln for ln in lines if "provenance-scan-unusable]" in ln]
    with pytest.raises(CodedRuntimeError) as caught:
        generate_model_sbom(
            tmp_path / "ft",
            provenance_scan=ProvenanceScanOptions(command=kit),
        )
    assert code_of(caught.value) == "provenance-scan-unusable/start"


_CONFIG_SCAN = PitloomConfig(provenance_scan=ProvenanceScanOptions())


def _hub_config(base: Path, mp: pytest.MonkeyPatch) -> str:
    del base
    mp.setattr(_model_generator, "read_huggingface", _hub_model)
    # Enrichment on (offline: no Hub read), so the enrichers run.
    return generate_model_sbom(
        "o/gpt2",
        pitloom_config=_CONFIG_SCAN,
        enrich=True,
        offline=True,
        creation_metadata=CREATED,
    )


def _sdist_config(base: Path, mp: pytest.MonkeyPatch) -> str:
    del mp
    metadata = b"Metadata-Version: 2.1\nName: demo\nVersion: 1.0.0\n"
    sdist = _make_sdist(base, members={"PKG-INFO": metadata})
    return generate_project_sbom(
        sdist, pitloom_config=_CONFIG_SCAN, creation_metadata=CREATED
    )


@pytest.mark.parametrize(
    "call", [_hub_config, _sdist_config], ids=["hub-model", "sdist"]
)
def test_a_library_config_s_scan_is_dropped_where_it_has_no_effect(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    call: Callable[[Path, pytest.MonkeyPatch], str],
) -> None:
    """The caller clears it (without_scan): no kit looked for, and not the
    guard's error for a scan asked for with no runner."""
    assert call(tmp_path, monkeypatch)
