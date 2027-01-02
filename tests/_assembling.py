# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The three assemblers for a test that calls one with no run of its own.

Each takes a run's settings with no default, so that no route records a
value it did not run with; here they are those of a run on a project with
the built-in configuration, unless the test gives its own.

See also: :mod:`tests.assemble._run_record` (reading the record).
"""

from __future__ import annotations

import dataclasses
import functools

from pitloom.assemble.spdx3 import document
from pitloom.core.config import PitloomConfig
from pitloom.core.inert_options import MODEL_FILE, PROJECT
from pitloom.core.provenance_scan_options import ProvenanceScanOptions
from pitloom.core.run_route import run_settings_of
from pitloom.core.run_settings import MODEL_READERS_SAFE_ONLY, RunSettings

__all__ = [
    "ALL_SETTINGS_RUN",
    "DEFAULT_MODEL_RUN",
    "DEFAULT_RUN",
    "build",
    "build_deployed",
    "build_model",
]

#: The settings of a run on a project, every default in force.
DEFAULT_RUN: RunSettings = run_settings_of(
    PitloomConfig(), PROJECT, has_registry=False, build_options=None
)

#: The same of a run on an AI model file.
DEFAULT_MODEL_RUN: RunSettings = run_settings_of(
    PitloomConfig(), MODEL_FILE, has_registry=False, build_options=None
)

#: The settings of a run that writes every setting there is (no one route
#: does: a kit runs on a local model, the Hub is asked for another).
ALL_SETTINGS_RUN: RunSettings = dataclasses.replace(
    run_settings_of(
        PitloomConfig(provenance_scan=ProvenanceScanOptions()),
        PROJECT,
        has_registry=True,
        build_options=None,
    ),
    model_readers=MODEL_READERS_SAFE_ONLY,
    asks_hub=True,
)

build = functools.partial(document.build, run_settings=DEFAULT_RUN)
build_deployed = functools.partial(document.build_deployed, run_settings=DEFAULT_RUN)
build_model = functools.partial(document.build_model, run_settings=DEFAULT_MODEL_RUN)
