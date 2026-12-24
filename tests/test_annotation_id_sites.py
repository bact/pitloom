# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Every id of a Pitloom Annotation is ``Annotation-<kind>-<n>``
(:mod:`pitloom.core.annotation_id`), and the document id is made of typed
facts: the places and the output that are not so yet.

:data:`_BARE` only shrinks. The ``xfail`` tests are strict: the change
that moves the ids makes them pass, and takes the mark off.

See also: tests/core/test_annotation_id.py (the builder).
"""

from __future__ import annotations

import ast
import json
import re
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble import generate_project_sbom
from pitloom.core.annotation_id import RECORD_KINDS, statement_kind
from pitloom.core.lock_origin import LockOrigin, lock_seed_facts
from pitloom.core.models import compute_doc_uuid
from pitloom.core.project import ProjectMetadata

pytestmark = pytest.mark.platform  # reads a project on disk

_SRC = Path(__file__).parents[1] / "src" / "pitloom"

#: The places that mint an id of another form, per file, with the kind of
#: record each gives it (``None``: that of the record it renames).
_BARE: dict[str, list[str | None]] = {
    "_loom_dataset.py": ["fields"],
    "assemble/spdx3/_ai_weight_match.py": ["conflict"],
    "assemble/spdx3/_document_conflicts.py": ["conflict"],
    "assemble/spdx3/_document_enrichment.py": ["enrichment"],
    "assemble/spdx3/_document_model.py": ["enrichment"],
    "assemble/spdx3/_fragments_ids.py": [None],
    "assemble/spdx3/_license_conclusion.py": ["conflict"],
    "assemble/spdx3/_provenance_artifact_metadata.py": ["artifact-metadata"],
    "assemble/spdx3/_run_record.py": ["run"],
    "assemble/spdx3/_run_record_merge.py": ["run"],
    "assemble/spdx3/_run_record_write_out.py": ["fields"],
    "assemble/spdx3/ai.py": ["enrichment"],
    "assemble/spdx3/deps.py": ["conflict"],
    "assemble/spdx3/provenance.py": ["fields"],
}
#: The builder, and the registry's ids of other elements.
_EXEMPT = ("core/annotation_id.py", "id_registry/")
#: Text that is an id of a record, or the part of an f-string or a format
#: string before its number, with what follows the word.
_ID_TEXT = re.compile(
    r"(?:\S*#)?(?:Annotation|RunRecord|VerifiedUsing)(?:-([^\s#]*?)-?)?"
)
#: What holds a text that is compared or listed, not made an id of.
_NOT_MINTED = (ast.Compare, ast.Dict, ast.List, ast.Set, ast.Tuple)


def _is_bare(node: ast.AST | None) -> bool:
    """Whether *node* is the text of an id that names no kind."""
    if not isinstance(node, ast.Constant) or not isinstance(node.value, str):
        return False
    found = _ID_TEXT.fullmatch(node.value)
    return found is not None and (found[1] or None) not in RECORD_KINDS


def _name(node: ast.AST | None) -> str | None:
    """The last part of the name *node* is (``a.b``: ``b``)."""
    return getattr(node, "attr", getattr(node, "id", None))


def _bare_constants(trees: Iterable[ast.Module]) -> dict[str, ast.AST]:
    """The module constants of such a text, by name, each with the text."""
    found: dict[str, ast.AST] = {}
    for node in (one for tree in trees for one in tree.body):
        if isinstance(node, (ast.Assign, ast.AnnAssign)) and _is_bare(node.value):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            names = [t.id for t in targets if isinstance(t, ast.Name)]
            found |= {name: node.value for name in names if node.value}
    return found


def _skipped(tree: ast.Module) -> set[int]:
    """The nodes of *tree* that make no id: a text compared, listed, alone (a
    docstring) or in a type annotation."""
    found: set[int] = set()
    for node in ast.walk(tree):
        if isinstance(node, _NOT_MINTED):
            found |= {id(child) for child in ast.iter_child_nodes(node)}
        elif isinstance(node, ast.Expr):
            found.add(id(node.value))
        for field in ("annotation", "returns"):
            hint = getattr(node, field, None)
            found |= {id(n) for n in ast.walk(hint)} if hint is not None else set()
    return found


def _bare_lines(sources: Mapping[str, str | bytes]) -> dict[str, list[int]]:
    """The lines where each file of *sources* writes a bare id: by its text,
    by a constant of it, or from the name of the element's type."""
    trees = {file: ast.parse(text) for file, text in sources.items()}
    constants = _bare_constants(trees.values())
    texts = {id(node) for node in constants.values()}
    found: dict[str, list[int]] = {}
    for file, tree in trees.items():
        imported = [
            a for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) for a in n.names
        ]
        own = {*_bare_constants([tree])}
        own |= {a.asname or a.name for a in imported if a.name in constants}
        prefixes = {a.asname for a in imported if a.name == "type_id_prefix"}
        skipped = _skipped(tree) | texts
        for node in ast.walk(tree):
            loaded = isinstance(getattr(node, "ctx", None), ast.Load)
            names = own if isinstance(node, ast.Name) else constants
            of_type = isinstance(node, ast.Attribute) and node.attr == "__name__"
            if id(node) not in skipped and (
                _is_bare(node)
                or (loaded and _name(node) in names)
                or (of_type and _name(getattr(node, "value", None)) == "Annotation")
                or (
                    isinstance(node, ast.Call)
                    and _name(node.func) in {"type_id_prefix", *prefixes} - {None}
                )
            ):
                found.setdefault(file, []).append(getattr(node, "lineno", 0))
    return found


def test_the_places_that_mint_another_form_are_known() -> None:
    files = {p.relative_to(_SRC).as_posix(): p for p in _SRC.rglob("*.py")}
    found = _bare_lines(
        {
            file: path.read_bytes()
            for file, path in files.items()
            if not file.startswith(_EXEMPT)
        }
    )
    counts = {file: len(lines) for file, lines in found.items()}
    assert counts == {file: len(kinds) for file, kinds in _BARE.items()}, found


@pytest.mark.parametrize(
    ("text", "bare"),
    [
        ('generate_spdx_id("Annotation", n, u)', 1),
        ('models.generate_spdx_id(prefix="Annotation")', 1),
        ('mint_extra_id(d, "Annotation", held)', 1),
        ('f"Annotation-{n}"', 1),
        ('f"{d}#RunRecord-{n}"', 1),
        ('mint("Annotation-other")', 1),
        ('_P = "Annotation"\nmint(_P)\nmint(m._P)', 2),
        ('_P: Final = "VerifiedUsing"\nmint(_P)', 1),
        ("mint(type_id_prefix(name))", 1),
        ('f"{d}#Annotation-unification-{n}"', 0),
        ('"%s#Annotation-%d" % (d, n)', 1),
        ('"{}#Annotation-{}".format(d, n)', 1),
        ('f"{d}/#Annotation-{n}"', 1),
        ("mint(spdx3.Annotation.__name__)", 1),
        ("from a import type_id_prefix as p\nmint(p(name))", 1),
        ('mint("Annotation-conflict")', 0),
        ('f"{d}#Annotation-conflict-{n}"', 0),
        ('e["type"] == "Annotation"', 0),
        ('_TYPES = {"Annotation": 1}\n__all__ = ["Annotation"]', 0),
        ('def f(a: "Annotation") -> "Annotation":\n    """Annotation"""', 0),
        ('"""Annotation-based text"""', 0),
        ('mint("Annotation statements")', 0),
        ("spdx3.Annotation(subject=s)", 0),
    ],
)
def test_a_place_that_mints_another_form_is_found(text: str, bare: int) -> None:
    assert len(_bare_lines({"a.py": text}).get("a.py", [])) == bare


def test_a_constant_counts_where_it_is_imported_only() -> None:
    """Another module's constant of the same name is not it."""
    found = _bare_lines(
        {
            "a.py": '_P = "Annotation"',
            "b.py": "from a import _P as q\nmint(q)",
            "c.py": '_P = "File"\nmint(_P)',
        }
    )
    assert found == {"b.py": [2]}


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


@pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason="the ids of the records have not moved yet",
)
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


@pytest.mark.xfail(
    strict=True, raises=AssertionError, reason="the document id still takes the text"
)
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
