# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""An option with no effect on a target is warned of, dropped and not in the
run record; one that acts is kept: ``offline`` on a local model with a
provenance scan, ``use_lockfile`` where it decides the reading.

See also: tests/assemble/test_run_record_settings.py (the settings each
route writes).
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import pytest

from pitloom._embed_generate import _BYTE_CAPS
from pitloom.assemble import (
    enrich_model,
    generate_model_sbom,
    generate_project_sbom,
)
from pitloom.core.ai_metadata import AiModelFormat
from pitloom.core.config import PitloomConfig
from pitloom.core.provenance_scan_options import ProvenanceScanOptions
from pitloom.embed import ConfigOverrides, EmbedFileCache, embed_wheel_sbom
from pitloom.enrich.provenance_kit._runner import KitRunner
from pitloom.extract.project import read_project
from pitloom.messages import CodedTypeError, CodedValueError
from tests._fake_kit import install_fake_launch, write_fake_kit
from tests._model_fixtures import fixture_path
from tests.assemble._run_record_targets import (
    embedded_sbom,
    output_settings,
    write_project,
)
from tests.assemble.conftest import _make_dummy_wheel, _make_sdist

pytestmark = pytest.mark.platform  # projects, archives and wheels on disk

#: The optional steps, each asked for by the configuration of every route.
_STEPS: dict[str, Any] = {
    "content_type_enabled": True,
    "describe_relationship": True,
    "enrich_local": True,
    "scan_model_usage": True,
}
_CONTRARY = PitloomConfig(creation_datetime="2026-01-01T00:00:00Z", **_STEPS)
#: The options a target cannot use, given against the configuration.
_DROPPED: dict[str, dict[str, Any]] = {
    "sdist": {
        "enrich": False,
        "extract_file_header": False,
        "scan_model_usage": False,
        "content_type": False,
        "use_lockfile": False,
        "trust_model_files": True,
        "max_download_bytes": 50_000_000,
    },
    "model": {"max_download_bytes": 50_000_000},
    "embed": {
        "enrich": False,
        "extract_file_header": False,
        "content_type": False,
        "pretty": True,
        "describe_relationship": True,
        "update_id_registry": True,
        "max_download_bytes": 50_000_000,
    },
    "embed-project": {
        "pretty": True,
        "describe_relationship": True,
        "update_id_registry": True,
        "max_model_extract_bytes": 7,
        "max_download_bytes": 50_000_000,
        "trust_model_files": True,
    },
}


def _dropping(route: str, tmp: Path, options: dict[str, Any]) -> str:
    """The SBOM of *route*'s target, made with *options* over a
    configuration that says the contrary."""
    if route == "sdist":
        return generate_project_sbom(
            _make_sdist(tmp), pitloom_config=_CONTRARY, **options
        )
    if route == "model":
        model = fixture_path(AiModelFormat.SAFETENSORS)
        return generate_model_sbom(model, pitloom_config=_CONTRARY, **options)
    wheel = _make_dummy_wheel(tmp / "dist", "demo", "1.0.0")
    project = write_project(tmp / "p") if route == "embed-project" else None
    embed_wheel_sbom(
        wheel,
        project_dir=project,
        pitloom_config=_CONTRARY,
        overrides=ConfigOverrides(**options),
    )
    return embedded_sbom(wheel)


@pytest.mark.parametrize("route", _DROPPED)
def test_an_option_with_no_effect_is_not_recorded(
    route: str, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """It is warned of and dropped: the SBOM is that of a run without it,
    the run record included."""
    options = _DROPPED[route]
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()
    without = _dropping(route, tmp_path / "a", {})
    caplog.clear()
    given = _dropping(route, tmp_path / "b", options)
    said = [r for r in caplog.records if r.levelno == logging.WARNING]
    assert len([r for r in said if "no effect" in r.getMessage()]) == len(options)
    assert json.loads(given) == json.loads(without)


def test_offline_on_a_local_model_is_recorded_and_changes_nothing_else(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """No network is asked for, and is what happened: the record says so."""
    without = _dropping("model", tmp_path, {})
    caplog.clear()
    given = _dropping("model", tmp_path, {"offline": True})
    assert "provenance scan, except in the run record (nothing else" in caplog.text
    assert output_settings(without)["network_access"] == "on"
    assert output_settings(given)["network_access"] == "off"
    on, off = (r"\"network_access\":\"on\"", r"\"network_access\":\"off\"")
    assert given.count(off) == 1
    assert json.loads(given.replace(off, on)) == json.loads(without)


@pytest.mark.parametrize("cap", ["max_download_bytes", "max_model_extract_bytes"])
def test_an_invalid_cap_an_embed_cannot_use_is_still_refused(
    cap: str, tmp_path: Path
) -> None:
    wheel = _make_dummy_wheel(tmp_path / "dist", "demo", "1.0.0")
    given: dict[str, Any] = {cap: 0}
    with pytest.raises(CodedValueError, match=cap):
        embed_wheel_sbom(
            wheel,
            project_dir=write_project(tmp_path / "p"),
            overrides=ConfigOverrides(**given),
        )


@pytest.mark.parametrize("bad", [[1], -1, 16**4000], ids=["list", "minus", "huge"])
@pytest.mark.parametrize("cap", [name for name, _ in _BYTE_CAPS])
def test_a_batch_refuses_an_invalid_cap_as_one_wheel_does(
    cap: str, bad: Any, tmp_path: Path
) -> None:
    """Checked before the batch's memo, which a list cannot be a key of."""
    wheel = _make_dummy_wheel(tmp_path / "dist", "demo", "1.0.0")
    overrides = ConfigOverrides(**{cap: bad})
    with (
        EmbedFileCache() as cache,
        pytest.raises((CodedTypeError, CodedValueError), match=f"^{cap}: must be"),
    ):
        embed_wheel_sbom(wheel, overrides=overrides, file_cache=cache)


@pytest.mark.parametrize("asked_by", ["argument", "config"])
def test_offline_acts_on_a_local_model_with_a_provenance_scan(
    asked_by: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """The kit may ask the Hub, whoever asks for the scan: ``offline`` is
    kept, recorded, and not said to have no effect."""
    install_fake_launch(monkeypatch)
    scan = ProvenanceScanOptions(command=write_fake_kit(tmp_path / "kit"))
    seen: list[bool] = []
    create = KitRunner.create

    def spy(options: ProvenanceScanOptions, *, offline: bool) -> KitRunner:
        seen.append(offline)
        return create(options, offline=offline)

    monkeypatch.setattr(KitRunner, "create", spy)
    argument = scan if asked_by == "argument" else None
    config = PitloomConfig(provenance_scan=None if argument else scan)
    model = tmp_path / "m" / "m.safetensors"
    model.parent.mkdir()
    model.write_bytes(fixture_path(AiModelFormat.SAFETENSORS).read_bytes())
    sbom = generate_model_sbom(
        model, offline=True, provenance_scan=argument, pitloom_config=config
    )
    enrich_model(model, offline=True, provenance_scan=argument, pitloom_config=config)
    assert seen == [True, True]
    assert output_settings(sbom)["network_access"] == "off"
    assert "no effect" not in caplog.text


@pytest.mark.parametrize("kind", ["project", "sdist"])
def test_the_lock_file_choice_recorded_is_the_one_that_decided(
    kind: str, tmp_path: Path
) -> None:
    """``use_lockfile`` over the configuration's; none for an sdist, nor
    with ready-made metadata, whose own reading decided."""
    target = (
        write_project(tmp_path / "p") if kind == "project" else _make_sdist(tmp_path)
    )
    metadata, config, _ = read_project(target)
    assert config.use_lockfile
    read = generate_project_sbom(target, use_lockfile=False)
    ready = generate_project_sbom(
        target, use_lockfile=False, project_metadata=metadata, pitloom_config=config
    )
    decided = "off" if kind == "project" else "on"
    assert output_settings(read)["lock_file_use"] == decided
    assert output_settings(ready)["lock_file_use"] == "on"
