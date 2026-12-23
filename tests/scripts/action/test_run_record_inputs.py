# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""An input of the GitHub Action reaches the run record of the SBOM: the
command line the "Generate SBOM" step makes of its inputs is run, and the
record holds each one's word.

See also: tests/assemble/test_run_record_settings.py (the other surfaces)
and tests/scripts/action/test_generate_step_inputs.py (each input's flag).
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest

from tests.assemble._run_record import run_settings
from tests.assemble.embed_surfaces_shared import run_cli
from tests.scripts.action._generate_step_shared import _Result

# Imported so pytest discovers the shared "generate" fixture here.
# The alias keeps ruff from merging this re-export into the import above.
# pylint: disable-next=unused-import,useless-import-alias
from tests.scripts.action._generate_step_shared import (  # noqa: F401
    generate_fixture as generate_fixture,
)

_PYPROJECT = """\
[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[project]
name = "demo"
version = "1.0.0"
"""
_INPUTS = {
    "PL_OFFLINE": "true",
    "PL_USE_LOCKFILE": "false",
    "PL_EXTRACT_FILE_HEADER": "false",
    "PL_CONTENT_TYPE": "true",
    "PL_CONTENT_TYPE_DETECTOR": "extension",
    "PL_ENRICH": "true",
    "PL_SCAN_MODEL_USAGE": "true",
    "PL_MAX_SOURCE_METADATA_BYTES": "65536",
    "PL_ALLOW_BUILD": "true",
    "PL_NO_BUILD_ISOLATION": "true",
}
_WRITTEN = {
    "network_access": "off",
    "lock_file_use": "off",
    "file_header_read": "off",
    "content_type_detector": "extension",
    "local_enrichment": "on",
    "model_usage_scan": "on",
    "source_metadata_size": "65536 B",
    "project_build": "environment",
}


def test_the_actions_inputs_reach_the_run_record(
    generate: Callable[..., _Result], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = tmp_path / "p"
    (project / "demo").mkdir(parents=True)
    (project / "demo" / "__init__.py").write_text("", encoding="utf-8")
    (project / "pyproject.toml").write_text(_PYPROJECT, encoding="utf-8")
    out = tmp_path / "out.json"
    made = generate(PL_PROJECT_PATH=str(project), PL_OUTPUT=str(out), **_INPUTS)
    assert made.loom_args, made.output
    run_cli(made.loom_args, monkeypatch)
    settings = run_settings(out.read_text(encoding="utf-8"))
    assert _WRITTEN.items() <= settings.items()
