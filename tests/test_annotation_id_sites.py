# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Every id of a Pitloom Annotation is ``Annotation-<kind>-<n>``
(:mod:`pitloom.core.annotation_id`), and the document id is made of typed
facts: the calls and the output that are not so yet.

:data:`_BARE` may only shrink. The ``xfail`` tests are strict: the change
that moves the ids makes them pass, and takes the mark off.

See also: tests/core/test_annotation_id.py (the builder).
"""

from __future__ import annotations

import ast
import json
import re
from collections import Counter
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble import generate_project_sbom
from pitloom.core.annotation_id import statement_kind
from pitloom.core.lock_origin import LockOrigin, lock_seed_facts
from pitloom.core.models import compute_doc_uuid
from pitloom.core.project import ProjectMetadata

pytestmark = pytest.mark.platform  # reads a project on disk

_SRC = Path(__file__).parents[1] / "src" / "pitloom"

#: The calls that mint an id of another form, per file, with the kind of
#: record each gives it.
_BARE = {
    "_loom_dataset.py": ["fields"],
    "assemble/spdx3/_ai_weight_match.py": ["conflict"],
    "assemble/spdx3/_document_conflicts.py": ["conflict"],
    "assemble/spdx3/_document_enrichment.py": ["enrichment"],
    "assemble/spdx3/_document_model.py": ["enrichment"],
    "assemble/spdx3/_license_conclusion.py": ["conflict"],
    "assemble/spdx3/_provenance_artifact_metadata.py": ["artifact-metadata"],
    "assemble/spdx3/_run_record.py": ["run"],
    "assemble/spdx3/ai.py": ["enrichment"],
    "assemble/spdx3/deps.py": ["conflict"],
    "assemble/spdx3/provenance.py": ["fields"],
}


def _mints_bare(node: ast.AST) -> bool:
    """Whether *node* calls ``generate_spdx_id`` for a bare ``Annotation``
    or ``RunRecord`` id."""
    if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Name):
        return False
    first = node.args[0] if node.args else None
    return node.func.id == "generate_spdx_id" and (
        (isinstance(first, ast.Constant) and first.value == "Annotation")
        or (isinstance(first, ast.Name) and first.id == "RUN_RECORD_PREFIX")
    )


def test_the_calls_that_mint_another_form_are_known() -> None:
    found = Counter(
        path.relative_to(_SRC).as_posix()
        for path in _SRC.rglob("*.py")
        for node in ast.walk(ast.parse(path.read_bytes()))
        if _mints_bare(node)
    )
    known = Counter({file: len(kinds) for file, kinds in _BARE.items()})
    assert not found - known


def _project(root: Path) -> Path:
    root.mkdir()
    files = {
        "pyproject.toml": '[project]\nname = "demo"\nversion = "1.0"\n'
        'dependencies = ["requests"]\n',
        "PKG-INFO": "Metadata-Version: 2.1\nName: demo\nVersion: 2.0\n",
        "requirements.txt": "requests==2.31.0\n",
        "demo.py": "x = 1\n",
    }
    for name, text in files.items():
        (root / name).write_bytes(text.encode())
    return root


@pytest.mark.xfail(strict=True, reason="the ids of the records have not moved yet")
def test_the_id_of_every_record_says_its_kind(tmp_path: Path) -> None:
    sbom = generate_project_sbom(_project(tmp_path / "demo"), offline=True)
    graph: list[dict[str, Any]] = json.loads(sbom)["@graph"]
    kinds = {
        e["spdxId"].partition("#")[2]: statement_kind(e["statement"])
        for e in graph
        if e["type"] == "Annotation"
    }
    assert {"fields", "run"} <= set(kinds.values())
    for spdx_id, kind in kinds.items():
        assert re.fullmatch(rf"Annotation-{kind}-\d+", spdx_id)


# -- the document id ----------------------------------------------------------


def _uuid(metadata: ProjectMetadata) -> str:
    return compute_doc_uuid(
        "demo",
        "1.0",
        ["requests"],
        locked_dependencies=metadata.locked_dependencies,
        locked_dependencies_seed=metadata.locked_dependencies_seed(),
    )


@pytest.mark.xfail(strict=True, reason="the document id still takes the text")
@pytest.mark.parametrize("origin", [None, LockOrigin("uv.lock", "resolved_lockfile")])
def test_a_provenance_text_set_by_hand_does_not_move_the_document_id(
    origin: LockOrigin | None,
) -> None:
    metadata = ProjectMetadata(name="demo", locked_dependencies=["idna==3.7"])
    if origin is not None:
        metadata.record_lock_origin(origin)
    before = _uuid(metadata)
    metadata.provenance["locked_dependencies"] = "Source: my lock"
    assert _uuid(metadata) == before


def _with(seed: str | None, *locked: str) -> str:
    return compute_doc_uuid(
        "demo",
        "1.0",
        ["requests"],
        locked_dependencies=list(locked),
        locked_dependencies_seed=seed,
    )


def test_the_facts_that_are_to_seed_the_document_id() -> None:
    """Every pair of (no lock, an empty lock, another lock file, a pin file,
    another resolved set) has two ids; what the lock replaced and what it
    could not use are no id input."""
    pylock, poetry, uv = (
        LockOrigin(name, "resolved_lockfile")
        for name in ("pylock.toml", "poetry.lock", "uv.lock")
    )
    pins = LockOrigin("requirements.txt", "pinned_requirements")
    assert lock_seed_facts(uv) == "lock-source\x00lock-file\x00uv.lock"
    assert lock_seed_facts(pins) == "lock-source\x00pin-file\x00requirements.txt"
    ids = [
        _with(None),
        _with(lock_seed_facts(pylock)),
        *(_with(lock_seed_facts(o), "idna==3.7") for o in (pylock, poetry, uv, pins)),
        _with(lock_seed_facts(uv), "idna==3.8"),
    ]
    assert len(set(ids)) == len(ids)
    other = uv._replace(supersedes="poetry.lock", unsupported=("a",))
    assert lock_seed_facts(other) == lock_seed_facts(uv)
