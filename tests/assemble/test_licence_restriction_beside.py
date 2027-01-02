# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A licence file that names a non-commercial licence beside another, or a GNU family
other than the one stated, leaves none concluded: on each route of a project, for a
dependency and for a model folder.

See also: tests/extract/test_license_further_terms.py (the reading).
"""

from __future__ import annotations

import importlib
import logging
from pathlib import Path

import pytest

from pitloom.assemble import generate_model_sbom
from tests._code_records import coded
from tests._installed_dependency import install, library_graph, package_id
from tests._root_licence import MIT_TEXT, ROUTES, Said, Sources, graph_of_sbom, said
from tests._wheel_models import safetensors_bytes

pytestmark = pytest.mark.platform  # files written and read

_OWN, _CONFLICT = "license-ambiguous/custom-text", "license-conflict/license-file"
_NC = "The documentation is licensed under {}.\n"


def _model(folder: Path, stated: str, text: bytes) -> Said:
    """What the SBOM of a model folder says, whose card states the licence."""
    (folder / "m.safetensors").write_bytes(safetensors_bytes(metadata={"k": "v"}))
    (folder / "README.md").write_bytes(f"---\nlicense: {stated}\n---\n".encode())
    (folder / "LICENSE").write_bytes(text)
    graph = graph_of_sbom(generate_model_sbom(folder, enrich=True))
    (package,) = (e["spdxId"] for e in graph if e["type"] == "ai_AIPackage")
    return said(graph, package)


def _dependency(folder: Path, stated: str, text: bytes) -> Said:
    headers = f"License-Expression: {stated}\n"
    install(folder / "site", headers, {"licenses/LICENSE": text})
    with pytest.MonkeyPatch.context() as patch:
        patch.syspath_prepend(str(folder / "site"))
        importlib.invalidate_caches()
        graph = library_graph(folder)
    return said(graph, package_id(graph))


@pytest.mark.parametrize("route", [*ROUTES, "dependency", "model"])
@pytest.mark.parametrize(
    ("stated", "text", "declared", "code"),
    [
        ("MIT", MIT_TEXT + _NC.format("CC-BY-NC-4.0").encode(), ["MIT"], _OWN),
        ("MIT", MIT_TEXT + _NC.format("CC BY-NC-SA 4.0").encode(), ["MIT"], _OWN),
        ("MIT", b"Code: MIT License. Weights: CC-BY-NC-4.0.\n", ["MIT"], _OWN),
        ("MIT", b"CC-BY-NC-4.0\n", ["CC-BY-NC-4.0", "MIT"], _CONFLICT),
        ("LGPL-3.0-only", b"GPL\n", ["GPL", "LGPL-3.0-only"], _CONFLICT),
        ("GPL-3.0-only", b"LGPL\n", ["GPL-3.0-only", "LGPL"], _CONFLICT),
    ],
    ids="text text-name notice id gpl-word lgpl-word".split(),
)
# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def test_none_is_concluded(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    route: str,
    stated: str,
    text: bytes,
    declared: list[str],
    code: str,
) -> None:
    with caplog.at_level(logging.INFO, logger="pitloom"):
        if route == "model":
            found = _model(tmp_path, stated, text)
        elif route == "dependency":
            found = _dependency(tmp_path, stated, text)
        else:
            lines = f'license = "{stated}"\n', f"License-Expression: {stated}\n"
            found = said(ROUTES[route](tmp_path, Sources(*lines, {"LICENSE": text})))
    assert (found.concluded, sorted(found.declared)) == ([], declared)
    warned = [r for r in caplog.records if r.levelno == logging.WARNING]
    if route != "dependency":  # one line counts the dependencies left open
        assert len(warned) == 1
        assert [c for c, _ in coded(caplog)].count(code) == 1
