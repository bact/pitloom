# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The settings that shape an SBOM, in its run record: every route writes
the ones it ran with, one configuration gives one record on each surface,
two runs that differ in one setting have two records, and a merge keeps
both, its own record holding none of them.

See also: tests/core/test_run_route.py (each setting's word, and the drift
guard) and tests/scripts/action/test_run_record_inputs.py (the Action).
"""

from __future__ import annotations

import json
import zipfile
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from pitloom.assemble import (
    _generators_env,
    _generators_git,
    generate_env_sbom,
    generate_git_sbom,
    generate_merged_sbom,
    generate_model_sbom,
    generate_project_sbom,
    generate_pypi_sbom,
    generate_wheel_sbom,
)
from pitloom.cli.commands import _remote
from pitloom.core.ai_metadata import AiModelFormat
from pitloom.core.build_options import BuildOptions
from pitloom.core.config import PitloomConfig
from pitloom.core.output_settings import OUTPUT_SETTING_NAMES
from pitloom.core.project import ProjectMetadata
from pitloom.core.provenance_scan_options import ProvenanceScanOptions
from pitloom.core.run_settings import RUN_SETTING_NAMES
from pitloom.embed import ConfigOverrides, embed_wheel_sbom
from pitloom.extract import _file_headers
from pitloom.extract.remote.git import GitCheckout
from tests._fake_kit import install_fake_launch, write_fake_kit
from tests._model_fixtures import fixture_path
from tests.assemble._pypi_dists import URL as PYPI_URL
from tests.assemble._pypi_dists import fake_pypi, publish_demo
from tests.assemble._run_record import run_records, run_settings, without_run_record
from tests.assemble.conftest import _make_dummy_wheel, _make_sdist
from tests.assemble.embed_surfaces_shared import run_cli
from tests.extract.conftest import make_hook
from tests.extract.remote.hf_patches._hf_patches_base import _patch_hf_calls

pytestmark = pytest.mark.platform  # projects, archives and wheels on disk

_GIT_URL = "https://git.example.org/o/r"
_PYPROJECT = """\
[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[project]
name = "demo"
version = "1.0.0"
"""
_CAP = 50_000_000
#: What no route's defaults are.
_CONFIG: dict[str, Any] = {
    "provenance_detail": "full",
    "provenance_format": "comment",
    "provenance_preserve_source_metadata": "never",
    "max_download_bytes": _CAP,
    "use_lockfile": False,
}
_WRITTEN = {
    "provenance_detail": "full",
    "provenance_format": "comment",
    "source_metadata": "never",
    "download_size": f"{_CAP} B",
    "lock_file_use": "off",
}


def _output(sbom: str) -> dict[str, str]:
    """The settings of *sbom*'s one run record that shape the output."""
    settings = run_settings(sbom)
    return {k: v for k, v in settings.items() if k in OUTPUT_SETTING_NAMES}


def _project(folder: Path, toml: str = "", *, model: bool = False) -> Path:
    package = folder / "demo"
    package.mkdir(parents=True)
    (package / "__init__.py").write_text("x = 1\n", encoding="utf-8")
    if model:
        source = fixture_path(AiModelFormat.SAFETENSORS)
        (package / "m.safetensors").write_bytes(source.read_bytes())
    (folder / "pyproject.toml").write_text(_PYPROJECT + toml, encoding="utf-8")
    return folder


def _embedded(wheel: Path) -> str:
    with zipfile.ZipFile(wheel) as archive:
        (name,) = [n for n in archive.namelist() if "/sboms/" in n]
        return archive.read(name).decode("utf-8")


def _hooked(project: Path) -> str:
    """The SBOM the Hatchling hook stages for *project*."""
    hook = make_hook(str(project), {})
    data: dict[str, Any] = {}
    hook.initialize("standard", data)
    sbom = Path(data["sbom_files"][0]).read_text(encoding="utf-8")
    hook.finalize("standard", data, "")
    return sbom


@pytest.fixture(name="clone")
def _clone(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> dict[str, Path]:
    """Stand in for the Git fetch: it yields the folder set in it."""
    seen = {"folder": tmp_path}

    @contextmanager
    def fetch(url: str, **_options: object) -> Iterator[GitCheckout]:
        yield GitCheckout(
            folder=str(seen["folder"]),
            repo_url=url,
            ref="main",
            commit="c",
            subdir="",
            whole_repository=True,
        )

    monkeypatch.setattr(_generators_git, "fetch_git_project", fetch)
    monkeypatch.setattr(_remote, "fetch_git_project", fetch)
    return seen


def _env(tmp: Path, monkeypatch: pytest.MonkeyPatch, config: PitloomConfig) -> str:
    del tmp
    found: tuple[ProjectMetadata, list[Any]] = (ProjectMetadata(name="env"), [])
    monkeypatch.setattr(_generators_env, "read_environment", lambda: found)
    return generate_env_sbom(pitloom_config=config)


def _embed(tmp: Path, config: PitloomConfig, project: Path | None) -> str:
    wheel = _make_dummy_wheel(tmp / "dist", "demo", "1.0.0")
    embed_wheel_sbom(wheel, project_dir=project, pitloom_config=config)
    return _embedded(wheel)


def _hub(_tmp: Path, _mp: pytest.MonkeyPatch, config: PitloomConfig) -> str:
    with _patch_hf_calls():
        return generate_model_sbom("o/m", pitloom_config=config)


#: Each local route of the library that writes a run record.
_ROUTES: dict[str, Callable[[Path, pytest.MonkeyPatch, PitloomConfig], str]] = {
    "project": lambda tmp, _mp, cfg: generate_project_sbom(
        _project(tmp / "p"), pitloom_config=cfg
    ),
    "sdist": lambda tmp, _mp, cfg: generate_project_sbom(
        _make_sdist(tmp), pitloom_config=cfg
    ),
    "wheel": lambda tmp, _mp, cfg: generate_wheel_sbom(
        _make_dummy_wheel(tmp / "dist", "demo", "1.0.0"), pitloom_config=cfg
    ),
    "env": _env,
    "model-file": lambda _tmp, _mp, cfg: generate_model_sbom(
        fixture_path(AiModelFormat.SAFETENSORS), pitloom_config=cfg
    ),
    "hub": _hub,
    "embed": lambda tmp, _mp, cfg: _embed(tmp, cfg, None),
    "embed-project": lambda tmp, _mp, cfg: _embed(tmp, cfg, _project(tmp / "p")),
}


@pytest.mark.parametrize("route", _ROUTES)
def test_each_route_writes_what_it_ran_with(
    route: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    settings = _output(_ROUTES[route](tmp_path, monkeypatch, PitloomConfig(**_CONFIG)))
    assert _WRITTEN.items() <= settings.items()
    assert set(settings) == set(OUTPUT_SETTING_NAMES) - {"provenance_scan_timeout"}


def test_the_hub_route_writes_the_cap_it_fetched_under() -> None:
    with _patch_hf_calls():
        sbom = generate_model_sbom("o/m", max_download_bytes=_CAP)
    assert _output(sbom)["download_size"] == f"{_CAP} B"


@pytest.mark.parametrize("target", ["project", "model"])
@pytest.mark.parametrize("surface", ["argument", "config", "flag"])
def test_a_git_url_writes_the_cap_it_was_fetched_under(
    target: str,
    surface: str,
    clone: dict[str, Path],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The fetch consumes the option, and the SBOM is of the clone."""
    if target == "project":
        clone["folder"] = _project(tmp_path / "clone")
    else:
        clone["folder"] = tmp_path / "clone"
        clone["folder"].mkdir()
        source = fixture_path(AiModelFormat.SAFETENSORS)
        (clone["folder"] / source.name).write_bytes(source.read_bytes())
    if surface == "argument":
        sbom = generate_git_sbom(_GIT_URL, max_download_bytes=_CAP)
    elif surface == "config":
        config = PitloomConfig(max_download_bytes=_CAP)
        sbom = generate_git_sbom(_GIT_URL, pitloom_config=config)
    else:
        out = tmp_path / "out.json"
        flags = ["--max-download-bytes", str(_CAP), "-o", str(out)]
        run_cli([target, _GIT_URL, *flags], monkeypatch)
        sbom = out.read_text(encoding="utf-8")
    settings = run_settings(sbom)
    assert settings["download_size"] == f"{_CAP} B"
    assert settings["model_reader"] == "safe-only"


@pytest.mark.loopback
@pytest.mark.parametrize("kind", ["wheel", "sdist"])
def test_a_pypi_url_writes_what_it_ran_with(
    kind: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    routed = fake_pypi(monkeypatch, tmp_path)
    fake, _temp = next(routed)
    try:
        publish_demo(fake)
        given: dict[str, Any] = {**_CONFIG, "max_download_bytes": 7}
        config = PitloomConfig(**given)
        sbom = generate_pypi_sbom(
            PYPI_URL, kind=kind, max_download_bytes=_CAP, pitloom_config=config
        )
    finally:
        routed.close()  # type: ignore[attr-defined]
    assert _WRITTEN.items() <= _output(sbom).items()


# -- One configuration on each surface --------------------------------------

_KEYS = """
[tool.pitloom]
offline = true
use-lockfile = false
extract-file-header = false
enrich = true
scan-model-usage = true
describe-relationship = true
id-registry = "reg.json"

[tool.pitloom.content-type]
enabled = true
detector = "extension"

[tool.pitloom.provenance]
max-source-metadata-bytes = 65536
"""
_FLAGS = (
    "--offline --no-extract-file-header --enrich --scan-model-usage "
    "--describe-relationship --content-type --content-type-detector extension "
    "--max-source-metadata-bytes 65536"
).split()
_ARGUMENTS: dict[str, Any] = {
    "offline": True,
    "extract_file_header": False,
    "enrich": True,
    "scan_model_usage": True,
    "describe_relationship": True,
    "content_type": True,
    "content_type_detector": "extension",
    "max_source_metadata_bytes": 65536,
}
_GIVEN = {
    "content_type_detector": "extension",
    "download_size": "536870912 B",
    "file_header_read": "off",
    "id_registry": "on",
    "local_enrichment": "on",
    "lock_file_use": "off",
    "model_usage_scan": "on",
    "network_access": "off",
    "project_build": "off",
    "provenance_detail": "minimal",
    "provenance_format": "both",
    "provenance_scan": "off",
    "relationship_description": "on",
    "source_metadata": "auto",
    "source_metadata_size": "65536 B",
}


def _surface(name: str, tmp: Path, monkeypatch: pytest.MonkeyPatch) -> str:
    project = _project(tmp / "secret p", _KEYS if name in _KEYED else "")
    registry = project / "reg.json"
    index = ["id", "generate", str(project), "--project-dir", str(project)]
    run_cli([*index, "-o", str(registry)], monkeypatch)
    out = tmp / "out.json"
    if name == "flag":
        extra = ["--no-use-lockfile", "--id-registry", str(registry)]
        run_cli(["project", str(project), *_FLAGS, *extra, "-o", str(out)], monkeypatch)
        return out.read_text(encoding="utf-8")
    if name == "key":
        run_cli(["project", str(project), "-o", str(out)], monkeypatch)
        return out.read_text(encoding="utf-8")
    if name == "library":
        return generate_project_sbom(
            project, **_ARGUMENTS, use_lockfile=False, id_registry=registry
        )
    if name == "hook":
        return _hooked(project)
    wheel = _make_dummy_wheel(tmp / "dist", "demo", "1.0.0")
    embed_wheel_sbom(wheel, project_dir=project)
    return _embedded(wheel)


_KEYED = ("key", "hook", "embed")


@pytest.mark.parametrize("surface", ["flag", "key", "library", "hook", "embed"])
def test_one_configuration_gives_one_record_on_each_surface(
    surface: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The hook and an embedded SBOM write no relationship description:
    their record says so, whatever the key says."""
    sbom = _surface(surface, tmp_path, monkeypatch)
    expected = dict(_GIVEN)
    if surface in ("hook", "embed"):
        expected["relationship_description"] = "off"
    assert _output(sbom) == expected
    (record,) = run_records(sbom)
    assert "secret" not in json.dumps(record["setting"])


def _detector(mime_type: str) -> SimpleNamespace:
    found = SimpleNamespace(label="found", mime_type=mime_type)
    return SimpleNamespace(identify_bytes=lambda _data: SimpleNamespace(output=found))


def test_the_detector_asked_for_is_written_not_the_one_that_ran(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Two machines, one with ``magika`` and one without: one record."""
    project = _project(tmp_path / "p")
    sboms = []
    for magika in (
        _detector("text/x-magika"),
        ModuleNotFoundError("no magika", name="magika"),
    ):
        monkeypatch.setattr(_file_headers, "_get_magika", lambda found=magika: found)
        sboms.append(
            generate_project_sbom(project, content_type=True, pitloom_config=_fixed())
        )
    one, two = sboms[0], sboms[1]
    assert "text/x-magika" in one and "text/x-magika" not in two
    assert run_records(one) == run_records(two)
    assert _output(one)["content_type_detector"] == "auto"


# -- One setting, two runs --------------------------------------------------

_PRESERVE = "provenance_preserve_source_metadata"
#: A setting that acts on a project with a model file, by its keyword.
_ONE_SETTING: dict[str, dict[str, Any]] = {
    "provenance_detail": {"config": {"provenance_detail": "full"}},
    "provenance_format": {"config": {"provenance_format": "comment"}},
    "source_metadata": {"config": {_PRESERVE: "never"}},
    "source_metadata_size": {"max_source_metadata_bytes": 64},
    "content_type_detector": {"content_type": True},
    "relationship_description": {"describe_relationship": True},
}
#: A setting this project gives nothing to act on: the record alone differs.
_ONE_SETTING_IDLE: dict[str, dict[str, Any]] = {
    "network_access": {"offline": True},
    "lock_file_use": {"use_lockfile": False},
    "file_header_read": {"extract_file_header": False},
    "local_enrichment": {"enrich": True},
    "model_usage_scan": {"scan_model_usage": True},
    "download_size": {"config": {"max_download_bytes": 7}},
    "project_build": {"build_options": BuildOptions(allow=True)},
}


@pytest.mark.parametrize("name", [*_ONE_SETTING, *_ONE_SETTING_IDLE])
def test_two_runs_that_differ_in_one_setting_have_two_records(
    name: str, tmp_path: Path
) -> None:
    given = dict({**_ONE_SETTING, **_ONE_SETTING_IDLE}[name])
    config = given.pop("config", {})
    project = _project(tmp_path / "p", model=True)
    base: dict[str, Any] = {_PRESERVE: "always"}  # else none is kept here
    plain = generate_project_sbom(project, pitloom_config=_fixed(**base))
    changed = _fixed(**{**base, **config})
    other = generate_project_sbom(project, pitloom_config=changed, **given)
    differ = {k for k, v in _output(plain).items() if _output(other)[k] != v}
    assert differ == {name}
    same = without_run_record(plain) == without_run_record(other)
    assert same == (name in _ONE_SETTING_IDLE)


def _fixed(**settings: Any) -> PitloomConfig:
    return PitloomConfig(creation_datetime="2026-01-01T00:00:00Z", **settings)


def test_a_provenance_scan_writes_its_time_limit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    install_fake_launch(monkeypatch)
    kit = write_fake_kit(tmp_path / "hunter2 kit")
    scan = ProvenanceScanOptions(command=kit, timeout=41)
    project = _project(tmp_path / "p", model=True)
    sbom = generate_project_sbom(project, offline=True, provenance_scan=scan)
    settings = _output(sbom)
    assert settings["provenance_scan"] == "on"
    assert settings["provenance_scan_timeout"] == "41 s"
    assert "hunter2" not in json.dumps(settings)


# -- Merges -----------------------------------------------------------------


def _fragments(folder: Path, *sboms: str) -> Path:
    folder.mkdir()
    for number, sbom in enumerate(sboms):
        (folder / f"{number}.json").write_text(sbom, encoding="utf-8")
    return folder


def _runs(folder: Path) -> tuple[str, str]:
    """A wheel's SBOM at each level of detail."""
    wheel = _make_dummy_wheel(folder / "dist", "demo", "1.0.0")
    full = PitloomConfig(provenance_detail="full")
    return generate_wheel_sbom(wheel), generate_wheel_sbom(wheel, pitloom_config=full)


def test_a_merge_keeps_both_values_and_states_none_of_its_own(tmp_path: Path) -> None:
    merged = generate_merged_sbom(_fragments(tmp_path / "f", *_runs(tmp_path)))
    settings = [record["setting"] for record in run_records(merged)]
    details = [s["provenance_detail"] for s in settings if "provenance_detail" in s]
    assert sorted(details) == ["full", "minimal"]
    (own,) = [s for s in settings if "provenance_detail" not in s]
    assert not set(own) & set(OUTPUT_SETTING_NAMES)
    assert set(own) <= set(RUN_SETTING_NAMES)


def test_a_merged_sbom_merges_again_without_a_warning(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """The first merge's own record reaches nothing, by design; its
    fragments' records reach every hashed file."""
    merged = generate_merged_sbom(_fragments(tmp_path / "f", *_runs(tmp_path)))
    assert {} in [record["scope"] for record in run_records(merged)]
    caplog.clear()
    again = generate_merged_sbom(_fragments(tmp_path / "g", merged))
    assert "run record" not in caplog.text
    assert len(run_records(again)) == len(run_records(merged))


def test_a_fragment_none_of_whose_records_reaches_its_files_is_said(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Two records, each of an empty scope: each is named."""
    merged = json.loads(
        generate_merged_sbom(_fragments(tmp_path / "f", *_runs(tmp_path)))
    )
    records = 0
    for element in merged["@graph"]:
        if '"kind":"run"' in element.get("statement", ""):
            statement = json.loads(element["statement"])
            statement["scope"] = {}
            element["statement"] = json.dumps(statement, sort_keys=True)
            records += 1
    caplog.clear()
    generate_merged_sbom(_fragments(tmp_path / "g", json.dumps(merged)))
    assert records == 3
    assert caplog.text.count("run record reaches none of its fragment's") == records


def test_an_override_of_an_embed_reaches_its_record(tmp_path: Path) -> None:
    wheel = _make_dummy_wheel(tmp_path / "dist", "demo", "1.0.0")
    embed_wheel_sbom(
        wheel,
        project_dir=_project(tmp_path / "p"),
        overrides=ConfigOverrides(
            offline=True, build_options=BuildOptions(allow=True, no_isolation=True)
        ),
    )
    settings = _output(_embedded(wheel))
    assert settings["network_access"] == "off"
    assert settings["project_build"] == "environment"
