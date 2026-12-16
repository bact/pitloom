# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The target kinds the option reach tests run each SBOM subcommand on, and
the files they read: one of each, built once per run.

See also: :mod:`tests.cli.test_cli_option_reach` (every option x target
cell) and :mod:`tests.cli.test_cli_option_once` (a few commands end to end).
"""

from __future__ import annotations

import shutil
from pathlib import Path

from pitloom.id_registry import IdRegistry
from tests.assemble.conftest import _make_sdist
from tests.assemble.embed_surfaces_shared import demo_project, demo_wheel
from tests.cli.shared import SAFETENSORS_FIXTURE

HF_URL = "https://huggingface.co/acme/demo-model"
MARKER = "reach-marker"
#: Placeholders for a value built per run (:func:`target_paths`).
CONFIG = "<config>"
REGISTRY = "<registry>"

#: Target id -> (subcommand, argv after the subcommand name). ``{name}``
#: fields are filled per run by :func:`target_paths`.
TARGETS: dict[str, tuple[str, tuple[str, ...]]] = {
    "generate:wheel": ("generate", ("{wheel}", "-o", "{out}")),
    "generate:env": ("generate", ("env", "-o", "{out}")),
    "generate:model_file": ("generate", ("{model}", "-o", "{out}")),
    "generate:hf": ("generate", (HF_URL, "-o", "{out}")),
    "generate:project": ("generate", ("{project}", "-o", "{out}")),
    "generate:sdist": ("generate", ("{sdist}", "-o", "{out}")),
    "project:project": ("project", ("{project}",)),
    "project:sdist": ("project", ("{sdist}",)),
    "wheel": ("wheel", ("{wheel}",)),
    "env": ("env", ()),
    "model:model_file": ("model", ("{model}",)),
    "model:hf": ("model", (HF_URL,)),
    "enrich": ("enrich", ("{model}",)),
    "embed-wheel:sbom": ("embed-wheel", ("{wheel}", "--sbom", "{sbom}")),
    "embed-wheel:project": ("embed-wheel", ("{wheel}", "--project-dir", "{project}")),
    "embed-wheel:standalone": ("embed-wheel", ("{wheel}",)),
}


def target_paths(tmp: Path) -> dict[str, str]:
    """Build every target file once; return the ``{name}`` fields."""
    model = tmp / "model.safetensors"
    shutil.copyfile(SAFETENSORS_FIXTURE, model)
    sbom = tmp / "external.spdx3.json"
    sbom.write_text('{"@context": "x", "@graph": []}', encoding="utf-8")
    config = tmp / "reach-config.toml"
    config.write_text(f'[tool.pitloom]\nsbom-basename = "{MARKER}"\n', "utf-8")
    # A declared registry must load (a missing/broken one is an ERROR,
    # not a silent no-op) -- a real, empty, valid registry is enough for
    # this module's own purpose of checking the flag/kwarg reaches the
    # library, not that anything in it is looked up.
    registry_path = tmp / "reach-ids.json"
    IdRegistry.new("reach", path=registry_path).save()
    return {
        "wheel": str(demo_wheel(tmp)),
        "model": str(model),
        "project": str(demo_project(tmp)),
        "sdist": str(_make_sdist(tmp)),
        "sbom": str(sbom),
        "out": str(tmp / "out.spdx3.json"),
        CONFIG: str(config),
        REGISTRY: str(tmp / "reach-ids.json"),
    }


def fill(arg: str, paths: dict[str, str]) -> str:
    """*arg* with its ``<placeholder>`` or ``{name}`` fields filled."""
    return paths[arg] if arg.startswith("<") else arg.format(**paths)
