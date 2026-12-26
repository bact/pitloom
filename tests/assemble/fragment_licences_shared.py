# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Pitloom's SBOM of a small project and fragments that conclude a licence for
its package, merged by ``loom merge``.

See also: tests/assemble/test_fragments_concluded.py (which conclusion stands)
and tests/assemble/test_fragments_licences_kept.py (no licence is lost).
"""

from __future__ import annotations

import json
import re
import tempfile
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble import generate_project_sbom
from tests._licence_older_form import in_older_form
from tests._license_graph import fragment_graph, license_elements, license_value
from tests._root_licence import Sources, graph_of_sbom, main_package, write_project
from tests._spdx3_validate import assert_spdx3_valid

from .embed_surfaces_shared import run_cli

NS = "https://example.org/frag"


def build_sbom(
    tmp: Path,
    licence: str = "MIT",
    more: str = "",
    *,
    older: bool = False,
    **kwargs: Any,
) -> Path:
    """Pitloom's SBOM of a project stating *licence*, its table with the
    lines *more*; *older*: in the form before a licence was a claim."""
    table = f'license = "{licence}"\n{more}'
    root = write_project(tmp / "p" / "demo", Sources(table))
    out = tmp / f"{licence}.spdx3.json"
    generate_project_sbom(root, output_path=out, offline=True, **kwargs)
    if older:
        in_older_form(out)
    return out


def concluding(tmp: Path, package: str, *licences: str, name: str = "f") -> Path:
    """A fragment that concludes each of *licences* for *package*."""
    elements: list[dict[str, Any]] = [
        {"type": "software_Package", "spdxId": package, "name": "demo"},
        {
            "type": "Annotation",
            "spdxId": f"{NS}-{name}#N",
            "subject": package,
            "annotationType": "review",
            "statement": "Checked by hand.",
        },
    ]
    for number, licence in enumerate(licences):
        ids = f"{NS}-{name}#L{number}", f"{NS}-{name}#R{number}"
        elements += [
            {
                "type": "simplelicensing_LicenseExpression",
                "spdxId": ids[0],
                "simplelicensing_licenseExpression": licence,
            },
            {
                "type": "Relationship",
                "spdxId": ids[1],
                "from": package,
                "to": [ids[0]],
                "relationshipType": "hasConcludedLicense",
            },
        ]
    path = tmp / f"{name}.spdx3.json"
    path.write_text(
        json.dumps(fragment_graph(elements, f"{NS}-{name}")), encoding="utf-8"
    )
    return path


def merge_files(tmp: Path, files: Sequence[Path]) -> list[dict[str, Any]]:
    """``loom merge`` of *files*, in this order (it reads by name)."""
    folder = Path(tempfile.mkdtemp(dir=tmp))
    for number, file in enumerate(files):
        (folder / f"{number}.json").write_bytes(file.read_bytes())
    out = tmp / "merged.spdx3.json"
    with pytest.MonkeyPatch.context() as patch:
        run_cli(["merge", str(folder), "-o", str(out)], patch)
    assert_spdx3_valid(out)
    return graph_of_sbom(out.read_text(encoding="utf-8"))


def package_of(sbom: Path) -> str:
    return main_package(graph_of_sbom(sbom.read_text(encoding="utf-8")))


def demo_of(graph: list[dict[str, Any]]) -> str:
    """The one package ``demo`` of *graph*."""
    (package,) = [
        e["spdxId"]
        for e in graph
        if e["type"] == "software_Package" and e.get("name") == "demo"
    ]
    return str(package)


def licence_values(graph: list[dict[str, Any]]) -> list[str]:
    return sorted(license_value(e) or "" for e in license_elements(graph))


def take_the_id_of(sbom: Path, kind: str, fragment: Path) -> None:
    """Give the conclusion of *fragment* the id of *sbom*'s of type *kind*."""
    package = package_of(sbom)
    (taken,) = (
        e["spdxId"]
        for e in graph_of_sbom(sbom.read_text(encoding="utf-8"))
        if e.get("relationshipType") == kind and e["from"] == package
    )
    text = fragment.read_text(encoding="utf-8")
    fragment.write_text(text.replace(f"{NS}-one#R0", taken), encoding="utf-8")


def as_detected(older: Path) -> None:
    """Have the entry of the conclusion of *older*, an SBOM in the form before
    a licence was a claim, say LicenseID found it in a file."""
    document = json.loads(older.read_text(encoding="utf-8"))
    entry = "Source: LICENSE | Method: licenseid_detection | Rule: single-text"
    for element in document["@graph"]:
        if element["type"] == "Annotation" and "license_concluded" in element.get(
            "statement", ""
        ):
            held = json.loads(element["statement"])
            del held["field"]["license_concluded"]
            held["legacy"] = {
                "license_concluded": {
                    "source": "LICENSE",
                    "method": "licenseid_detection",
                }
            }
            element["statement"] = json.dumps(held)
        if "license_concluded: " in element.get("comment", ""):
            element["comment"] = re.sub(
                r"license_concluded: [^;\n]*",
                f"license_concluded: {entry}",
                element["comment"],
            )
    older.write_text(json.dumps(document), encoding="utf-8")
