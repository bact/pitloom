# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""No SBOM of the corpus names a made-up source: a default label written
where the source was not known, which no claim backs.

The corpus is the fixture projects and locks, a model of each format, a
``loom`` run, and what only a library caller can give: a licence, a
dataset and a lock with no recorded origin.

See also: tests/test_provenance_builders_lint.py (how an entry is built),
tests/core/test_loom_claims.py (the entries of a ``loom`` run).
"""

from __future__ import annotations

import json
import os
import re
import shutil
import threading
from collections.abc import Iterator
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest

from pitloom import loom
from pitloom._loom_dataset_meta import read_sources
from pitloom.assemble import generate_model_sbom, generate_project_sbom
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.dataset_metadata import DatasetMetadata, DatasetReference
from pitloom.core.document import DocumentModel
from pitloom.core.phantom_dependency import PhantomDependency
from pitloom.core.project import ProjectMetadata
from pitloom.core.provenance import ProvenanceConfig
from tests._assembling import build, build_model
from tests._author_routes import CREATED, isolate
from tests.provenance_helpers import provenance_texts

pytestmark = pytest.mark.platform  # it copies and reads projects

_FIXTURES = Path(__file__).resolve().parent / "fixtures"
_MODELS = _FIXTURES / "aimodels"
#: The fixtures that give no SBOM offline: no static name or version.
_NO_SBOM = {"sampleproject-hatchling-dynver", "requests-html-0.10.0"}
_PROJECTS = [
    path
    for pattern in ("projects/*", "real-world-locks/*/*")
    for path in sorted(_FIXTURES.glob(pattern))
    if path.is_dir() and path.name not in _NO_SBOM
]
_FULL = ProvenanceConfig(detail="full")

#: Every default label Pitloom ever wrote for a source it did not know. A
#: file of that name (``LICENSE``) is a real source, so is not one.
_MADE_UP = {
    "unknown",
    "Unknown source",
    "lock file",
    "Version resolved: Build-time environment (importlib.metadata)",
    "Phantom dependency bundled in distribution artifact",
}
#: The made-up texts written with no key, as a note or a whole entry.
_NOTES = {
    "Version resolved: Project lock file",
    "Version resolved: Build-time environment (importlib.metadata)",
    "Phantom dependency bundled in distribution artifact",
}
#: The ones left, each with where it is still written. Take a label out of
#: here, into the set above, with its last writer.
_LEFT = {
    "Version resolved: Project lock file": "assemble/spdx3/_dep_version_record.py",
    "AI model metadata": "assemble/spdx3/_document_model.py",
    "model file / Hugging Face Hub": "assemble/spdx3/ai.py",
    "Dataset metadata": "assemble/spdx3/dataset.py",
}


def _stated(value: Any) -> Iterator[str]:
    """Each ``source`` and ``note`` text at any depth of the record *value*."""
    if isinstance(value, list):
        for item in value:
            yield from _stated(item)
    elif isinstance(value, dict):
        for key, held in value.items():
            if key in {"source", "note"}:
                yield from [held] if isinstance(held, str) else map(str, held)
            yield from _stated(held)


def _made_up(sbom: str) -> set[str]:
    """The default labels of *sbom*: a source or a note in a record of any
    kind, the source or a note of a comment's entry (``key: Source: <label>``,
    parts at ``|``, ``;`` or a line end)."""
    labels = _MADE_UP | set(_LEFT)
    found = set()
    for element in json.loads(sbom)["@graph"]:
        record = json.loads(element.get("statement", "null"))
        texts = {text.removeprefix("Source: ") for text in _stated(record)}
        for part in re.split(r"[|;\n]", element.get("comment", "")):
            texts.add(part.rpartition("Source: ")[2].strip())
            texts |= {label for label in _NOTES if part.strip().endswith(label)}
        found |= texts & labels
    return found


def _model_files() -> Iterator[Path]:
    """The first model of each format folder; ``hostile`` is not one."""
    for folder in sorted(_MODELS.iterdir()):
        if folder.is_dir() and folder.name not in {"hostile", "details", "hf-folder"}:
            files = [
                path
                for path in sorted(folder.iterdir())
                if path.name[0] != "."
                and path.suffix not in {".md", ".py", ".json", ".bin"}
            ]
            yield from files[:1]


@pytest.mark.parametrize("project", _PROJECTS, ids=lambda p: str(p.name))
def test_no_project_names_a_made_up_source(
    project: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    isolate(tmp_path, monkeypatch)
    copy = tmp_path / project.name
    shutil.copytree(project, copy)
    sbom = generate_project_sbom(
        copy, creation_metadata=CREATED, offline=True, provenance=_FULL
    )
    assert provenance_texts(sbom)
    assert _made_up(sbom) == set()


@pytest.mark.parametrize("model", list(_model_files()), ids=lambda p: str(p.name))
def test_no_model_names_a_made_up_source(model: Path) -> None:
    sbom = generate_model_sbom(model, creation_metadata=CREATED, offline=True)
    assert provenance_texts(sbom)
    assert _made_up(sbom) == set()


@pytest.mark.parametrize("found", [True, False], ids=["caller", "no-caller"])
def test_no_loom_run_names_a_made_up_source(
    found: bool, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """With no caller found by the loom search, a dataset's licence names the
    script alone, and nothing else of the call has an entry."""
    monkeypatch.chdir(tmp_path)
    (tmp_path / "data.csv").write_bytes(b"a,b\n")

    def _record() -> None:
        with loom.run("run.json"):
            loom.set_model("m", hyperparameters={"lr": "1"})
            loom.add_dataset("data.csv", license_declared="MIT")

    if found:
        _record()
    else:
        with patch("pitloom._loom_caller.inspect.stack", return_value=[]):
            _record()
    sbom = (tmp_path / "run.json").read_text(encoding="utf-8")
    assert "MIT" in sbom
    assert ("function _record" in sbom) is found
    assert "Location: license_declared" in sbom
    assert _made_up(sbom) == set()


@pytest.mark.parametrize("hidden", [False, True], ids=["loom-named", "hidden"])
def test_a_declared_licence_with_no_loom_caller_names_the_script_or_nothing(
    hidden: bool, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The loom search takes a script named as a loom module for loom's own:
    the licence names it all the same, no function; an interpreter that hides
    its frames gives no entry. The licence is written either way."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr("pitloom._loom_caller.inspect.stack", lambda: [])
    if hidden:
        monkeypatch.setattr(
            "pitloom.core.invocation.inspect.currentframe", lambda: None
        )
    with loom.run(tmp_path / "f.json"):
        loom.add_dataset("d", license_declared="MIT")
    graph = json.loads((tmp_path / "f.json").read_text(encoding="utf-8"))["@graph"]
    (package,) = [e for e in graph if e["type"] == "dataset_DatasetPackage"]
    entry = f"license: Source: {Path(__file__).name} | Kind: caller | "
    entry += "Location: license_declared | Asserter: originator"
    if hidden:
        assert "license_declared" not in json.dumps(graph)
        assert _made_up((tmp_path / "f.json").read_text("utf-8")) <= set(_LEFT)
    else:
        assert entry in package["comment"]
    assert any(e.get("simplelicensing_licenseExpression") == "MIT" for e in graph)


def _of_a_caller(route: str) -> Any:
    """What a library caller gives with no origin recorded, assembled."""
    model = AiModelMetadata(name="m", license="MIT")
    if route == "model":
        return build_model(model, CREATED)
    if route == "dataset":
        data = DatasetReference("trainedOn", DatasetMetadata("d", license="MIT"))
        return build_model(AiModelMetadata(name="m", datasets=[data]), CREATED)
    project = ProjectMetadata(name="demo", version="1", dependencies=["idna"])
    if route == "lock":
        project.locked_dependencies = ["idna==3.6"]
        project.provenance["locked_dependencies"] = "my lock tool"
        model = AiModelMetadata(name="m")
    document = DocumentModel(
        project=project, ai_models=[model], creation_metadata=CREATED
    )
    if route == "library":
        library = PhantomDependency("libfoo", "demo.libs/libfoo.so", vendored=True)
        document.phantom_dependencies = [library]
    return build(document, offline=True)


@pytest.mark.parametrize(
    "route", ["model", "dataset", "project-model", "lock", "library"]
)
def test_what_a_caller_gives_with_no_origin_names_no_new_made_up_source(
    route: str,
) -> None:
    sbom = _of_a_caller(route).to_json()
    given = {"lock": '"3.6"', "library": '"libfoo"'}.get(route, '"MIT"')
    assert given in sbom
    assert _made_up(sbom) <= set(_LEFT)


def _record(**held: Any) -> dict[str, str]:
    return {"type": "Annotation", "statement": json.dumps(held)}


def _comment(entries: str) -> dict[str, str]:
    return {"comment": f"Notes.\nMetadata provenance: {entries}"}


@pytest.mark.parametrize(
    ("element", "label"),
    [
        (_record(legacy={"license": {"source": "unknown"}}), "unknown"),
        (_record(legacy={"version": {"note": ["lock file"]}}), "lock file"),
        (_record(field={"name": [{"source": "a"}, {"source": "unknown"}]}), "unknown"),
        (_record(candidates=[{"source": "Source: lock file"}]), "lock file"),
        (_record(field={"v": {"agrees": [{"source": "unknown"}]}}), "unknown"),
        (
            _comment("a: Source: unknown | B: c"),
            "unknown",
        ),
        (
            _comment("a: Source: b; c: Source: unknown"),
            "unknown",
        ),
        (
            _comment("version: Version resolved: Project lock file"),
            "Version resolved: Project lock file",
        ),
    ],
)
def test_a_made_up_source_is_seen_wherever_it_is_written(
    element: dict[str, str], label: str
) -> None:
    """The search itself."""
    assert _made_up(json.dumps({"@graph": [element]})) == {label}


_LIB = Path(os.__file__).parent


@pytest.mark.parametrize(
    ("file", "named"),
    [
        ("<frozen importlib._bootstrap>", None),
        (threading.__file__, None),
        ("<stdin>", "<stdin>"),
        (str(_LIB / "site-packages" / "p" / "loom.py"), "loom.py"),
        (str(_LIB / "dist-packages" / "loom.py"), "loom.py"),
    ],
    ids=["frozen", "lib", "stdin", "site", "dist"],
)
@pytest.mark.parametrize("known", [True, False], ids=["os-file", "no-os-file"])
def test_the_interpreters_own_code_is_no_script(
    file: str, named: str | None, known: bool, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("pitloom.core.invocation.find_caller_file", lambda *_: file)
    if not known:
        monkeypatch.delattr(os, "__file__")
        named = None if file.startswith("<frozen") else Path(file).name
    sources = read_sources("d", croissant=None, license_declared="MIT", caller=None)
    (stated,) = sources.declared
    assert stated.license == "MIT"
    entry = (
        f"Source: {named} | Kind: caller | Location: license_declared"
        " | Asserter: originator | Basis: declared"
    )
    assert stated.provenance == ({} if named is None else {"license": entry})
