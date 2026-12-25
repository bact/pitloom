# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What the SPDX 3.1 draft's relationship-end rules find in Pitloom's SBOMs.

The expected findings record what Pitloom writes, not a verdict: the model
is a draft. A changed list means Pitloom writes a relationship differently or
the vendored draft changed; record it, do not silence it.

Whether ``dependsOn``, ``hasOptionalDependency`` and ``hasInput`` are written
as ``Relationship`` or ``LifecycleScopedRelationship`` is read from the SBOM:
a class finding is expected exactly when one of them is plain.

See also: tests/_spdx31_relationship_ends.py,
tests/test_spdx31_relationship_ends_tool.py (the tool on hand-written SBOMs),
working-docs/implementation/validator-limits.md.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import zipfile
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pytest

from pitloom import loom
from pitloom.assemble import generate, generate_env_sbom
from pitloom.core.creation import CreationMetadata
from tests._spdx31_relationship_ends import (
    MODEL,
    relationship_end_findings,
    rule_count,
)

_FIXTURES = Path(__file__).parent / "fixtures"
_MODEL_FILE = _FIXTURES / "aimodels" / "safetensors" / "marian-tiny-random.safetensors"
_CREATED = CreationMetadata(
    creation_datetime=datetime(2026, 1, 1, tzinfo=timezone.utc).isoformat()
)
_MIT = "https://spdx.org/licenses/MIT"

_METADATA = (
    "Metadata-Version: 2.4\nName: demo\nVersion: 1.0\n"
    "License-Expression: MIT\nRequires-Dist: pl-absent-one\n"
)


def _wheel(tmp_path: Path, metadata: str) -> str:
    wheel = tmp_path / "demo-1.0-py3-none-any.whl"
    with zipfile.ZipFile(wheel, "w") as archive:
        archive.writestr("demo/__init__.py", "# SPDX-License-Identifier: MIT\n")
        archive.writestr("demo-1.0.dist-info/METADATA", metadata)
        archive.writestr(
            "demo-1.0.dist-info/WHEEL", "Wheel-Version: 1.0\nTag: py3-none-any\n"
        )
        archive.writestr("demo-1.0.dist-info/RECORD", "")
    return generate(wheel, offline=True, creation_metadata=_CREATED)


def _plain_wheel(tmp_path: Path, _: pytest.MonkeyPatch) -> str:
    return _wheel(tmp_path, _METADATA)


def _extra_wheel(tmp_path: Path, _: pytest.MonkeyPatch) -> str:
    return _wheel(
        tmp_path,
        _METADATA + "Provides-Extra: x\nRequires-Dist: pl-absent-two; extra == 'x'\n",
    )


def _project(tmp_path: Path, _: pytest.MonkeyPatch) -> str:
    (tmp_path / "pyproject.toml").write_text(
        '[project]\nname = "demo"\nversion = "1.0"\nlicense = "MIT"\n'
        'dependencies = ["pl-absent-one"]\n'
        '[project.optional-dependencies]\nx = ["pl-absent-two"]\n',
        encoding="utf-8",
    )
    return generate(tmp_path, offline=True, creation_metadata=_CREATED)


def _env(_: Path, monkeypatch: pytest.MonkeyPatch) -> str:
    one, two = (
        {"key": name, "package_name": name, "installed_version": "1.0"}
        for name in ("pl-absent-one", "pl-absent-two")
    )
    tree = [
        {"package": one, "dependencies": [two]},
        {"package": two, "dependencies": []},
    ]
    done = subprocess.CompletedProcess([], 0, json.dumps(tree).encode(), b"")
    monkeypatch.setattr(subprocess, "run", lambda *_a, **_k: done)
    return generate_env_sbom(creation_metadata=_CREATED, offline=True)


def _model_folder(tmp_path: Path, _: pytest.MonkeyPatch) -> str:
    """A model with a card, so there are relationships to check: a model
    file alone has none."""
    shutil.copy(_MODEL_FILE, tmp_path / "model.safetensors")
    (tmp_path / "config.json").write_text('{"model_type": "marian"}', encoding="utf-8")
    (tmp_path / "README.md").write_text(
        "---\nlicense: mit\nbase_model: org/base\n"
        "base_model_relation: finetune\ndatasets:\n- org/data\n---\n",
        encoding="utf-8",
    )
    return generate(tmp_path, enrich=True, offline=True, creation_metadata=_CREATED)


def _loom_run(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> str:
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(
        "pitloom._loom_active_run._get_caller_script_path", lambda: "train.py"
    )
    (tmp_path / "train.py").write_bytes(b"run()\n")
    output = tmp_path / "run.spdx3.json"
    with loom.run(output) as run:
        loom.add_dataset("first", croissant=_FIXTURES / "croissant" / "full.json")
        run.add_input_dataset("raw.txt")
        run.add_output_dataset("clean.txt")
    return output.read_text(encoding="utf-8")


_SBOMS: dict[str, Callable[[Path, pytest.MonkeyPatch], str]] = {
    "wheel": _plain_wheel,
    "wheel-extra": _extra_wheel,
    "project": _project,
    "env": _env,
    "model-folder": _model_folder,
    "loom-run": _loom_run,
}

_PUBLISHED_BY = (
    "When relationship is publishedBy, from must be a Vulnerability"
    " | Relationship from DatasetPackage to Agent"
)
# Name, the relationship types it must have, and its findings that do not
# depend on the class Pitloom gives a relationship.
_EXPECTED: dict[str, tuple[tuple[str, ...], tuple[str, ...]]] = {
    "wheel": (("dependsOn",), ()),
    "wheel-extra": (("dependsOn", "hasOptionalDependency"), ()),
    "project": (("dependsOn", "hasOptionalDependency"), ()),
    "env": (("dependsOn",), ()),
    "model-folder": (("trainedOn", "hasDeclaredLicense"), ()),
    "loom-run": (("hasInput", "publishedBy"), (_PUBLISHED_BY,)),
}


def _expected_of_class(graph: list[dict[str, Any]]) -> set[str]:
    """The findings that follow from the class of the relationships."""
    lines = set()
    for element in graph:
        kind, cls = element.get("relationshipType"), element["type"]
        if kind in ("dependsOn", "hasOptionalDependency") and cls == "Relationship":
            lines.add(
                f"When relationship is {kind}, class must be "
                "LifecycleScopedRelationship | Relationship from Package to Package"
            )
        elif kind == "hasInput":  # refused for its from, whatever its class
            lines.add(
                "When relationship is hasInput, from must be a Build, "
                f"DefinedProcess, or Action | {cls} from DatasetPackage "
                "to DatasetPackage"
            )
    return lines


def test_the_draft_has_the_rules_this_tool_was_written_for() -> None:
    digest = hashlib.sha256(MODEL.read_bytes()).hexdigest()
    sums = (MODEL.parent / "SHA256SUMS").read_text(encoding="utf-8")
    assert sums.split()[0] == digest
    readme = (MODEL.parent.parent / "README.md").read_text(encoding="utf-8")
    assert f"```text\n{digest}\n```" in readme
    assert rule_count() == 71


@pytest.mark.parametrize("name", _SBOMS)
def test_findings_of_an_sbom_pitloom_writes(
    name: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    sbom = _SBOMS[name](tmp_path, monkeypatch)
    graph = json.loads(sbom)["@graph"]
    present, fixed = _EXPECTED[name]
    kinds = [e.get("relationshipType") for e in graph]
    assert set(present) <= set(kinds)  # else a rule had nothing to check
    # Like findings are one line, so another departure shows in the count only.
    departures = kinds.count("publishedBy"), kinds.count("hasInput")
    assert departures == ((1, 1) if name == "loom-run" else (0, 0))
    expected = sorted(_expected_of_class(graph) | set(fixed))
    assert relationship_end_findings(sbom) == expected
