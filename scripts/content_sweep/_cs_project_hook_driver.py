# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The Hatchling hook route of the project-metadata sweep, by a library call.

Run as a script by ``_cs_run.py`` with the tree's ``src`` on
``PYTHONPATH``: it copies a Hatchling project into its current folder,
adds the provenance settings to the copy's ``pyproject.toml``, resolves
the project's metadata with Hatchling's own ``ProjectMetadata`` and
builds the SBOM the way the hook does
(``pitloom.plugins._hatch_document.build_document_model``, which calls
``pitloom.extract.project.hatchling.metadata_from_hatchling``), written as
``sbom.json``. No wheel is built.

Usage: ``_cs_project_hook_driver.py CORPUS_ROOT PROJECT FORMAT DETAIL EPOCH``.

See also: ``_cs_project_corpus.py`` (the cases), ``plugins/hatch.py``.
"""

from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path
from typing import Any

#: The exit status of a project that already sets the provenance table.
EXIT_CONFIGURED = 3


def _copy(source: Path, fmt: str, detail: str) -> Path | None:
    """Copy the project *source* here with the provenance settings added;
    its copy, ``None`` if it sets them itself."""
    project = Path.cwd() / source.name
    shutil.copytree(source, project)
    pyproject = project / "pyproject.toml"
    text = pyproject.read_bytes().decode("utf-8")
    if "[tool.pitloom.provenance]" in text:
        return None
    pyproject.write_bytes(
        (
            text.rstrip("\n")
            + f'\n\n[tool.pitloom.provenance]\nformat = "{fmt}"\n'
            + f'detail = "{detail}"\n'
        ).encode("utf-8")
    )
    return project


def main(argv: list[str]) -> int:
    """Copy the project, build its SBOM; return the exit status."""
    os.environ["SOURCE_DATE_EPOCH"] = argv[4]
    project = _copy(Path(argv[1]), argv[2], argv[3])
    if project is None:
        sys.stderr.write("ERROR: the project sets [tool.pitloom.provenance]\n")
        return EXIT_CONFIGURED
    pyproject = project / "pyproject.toml"
    # pylint: disable=import-outside-toplevel
    from hatchling.metadata.core import ProjectMetadata
    from hatchling.plugin.manager import PluginManager
    from spdx_python_model.bindings import v3_0_1 as spdx3

    from pitloom.assemble.spdx3.document import build
    from pitloom.core.config import read_pitloom_config
    from pitloom.logging_config import configure_logging
    from pitloom.plugins._hatch_document import build_document_model

    # pylint: enable=import-outside-toplevel
    configure_logging()
    config = read_pitloom_config(pyproject, source="pyproject.toml")
    metadata = ProjectMetadata(str(project), PluginManager())
    document, merkle_root, enriched = build_document_model(
        project, metadata, config, None
    )
    exporter = build(
        document,
        merkle_root=merkle_root,
        sbom_type=spdx3.software_SbomType.build,
        registry=None,
        enrichment_results_by_model=enriched,
        **config.assemble_options,
        **_run_settings(config),
    )
    text = exporter.to_json(pretty=True, credentials=config.credential_policy)
    Path("sbom.json").write_bytes(text.encode("utf-8"))
    return 0


def _run_settings(config: Any) -> dict[str, Any]:
    """The hook's ``run_settings`` argument; none for a tree whose
    ``assemble_options`` still holds it."""
    # pylint: disable=import-outside-toplevel
    from pitloom.core.inert_options import HOOK

    try:
        from pitloom.core.run_route import run_settings_of
    except ImportError:
        return {}
    # pylint: enable=import-outside-toplevel
    made = run_settings_of(config, HOOK, has_registry=False, build_options=None)
    return {"run_settings": made}


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
