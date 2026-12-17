# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A model directory is one model however it is named: ``.``, its name or
its absolute path give one SBOM, a Git URL whose repository root is the
model names it by the repository (never the temporary clone), its
version control directory is no file of it, and finding the model
directories of a list is one pass over it.

See also: tests/extract/model_directory/test_model_directory_surfaces.py
(every surface lists a directory as one model) and
tests/extract/model_directory/test_model_directory_walk.py (its files on
disk).
"""

from __future__ import annotations

import json
import logging
import os
import shutil
import sys
import tempfile
from collections.abc import Iterator
from pathlib import Path

import pytest

from pitloom.assemble import generate_git_sbom, generate_model_sbom
from pitloom.core.ai_metadata import AiModelFormat
from pitloom.core.clone_mark import reading_remote_clone
from pitloom.core.project import ProjectFile
from pitloom.extract import _model_directory
from pitloom.extract._beside import shown_from_parent
from pitloom.extract._model_directory_disk import (
    ROOT_DIRECTORY_NAME,
    model_directory_name,
    parent_folder,
)
from pitloom.extract.remote import git_url
from pitloom.extract.scanner_project import project_directories
from pitloom.logging_config import CODE_ATTR
from tests._git_http_server import git
from tests._loom_child import run_loom
from tests._model_fixtures import (
    copy_directory_fixture,
    directory_fixture,
)
from tests._path_leak import assert_no_path
from tests.extract.model_grouping._grouping_fixtures import make_hf_folder

_F = AiModelFormat
_HF_CONFIG = b'{"model_type": "bert"}\n'
_OUTSIDE_CARD = "---\nlicense: mit\nbase_model: org/outside\n---\n# outside\n"


def _names(text: str) -> tuple[list[str], list[str]]:
    """The names of the ``ai_AIPackage`` and ``software_File`` elements."""
    graph = json.loads(text)["@graph"]
    packages = [e["name"] for e in graph if e.get("type") == "ai_AIPackage"]
    files = sorted(e["name"] for e in graph if e.get("type") == "software_File")
    return packages, files


@pytest.mark.platform
def test_the_same_directory_spelt_three_ways_is_one_sbom(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """``.``, its name and its absolute path: the same bytes, its own name,
    file names from its name (never ``/config.json``), the facts of the
    ``config.json`` beside it (a file of the model, by its own name) and
    none of the one inside it."""
    monkeypatch.setenv("SOURCE_DATE_EPOCH", "1700000000")
    directory = copy_directory_fixture(_F.TF_SAVEDMODEL, tmp_path / "f")
    (directory.parent / "config.json").write_bytes(_HF_CONFIG)
    (directory / "config.json").write_bytes(b'{"model_type": "inside"}\n')
    monkeypatch.chdir(directory)
    dot = generate_model_sbom(Path("."))
    monkeypatch.chdir(directory.parent)
    by_name = generate_model_sbom(Path(directory.name))
    absolute = generate_model_sbom(directory)
    assert dot == by_name == absolute
    packages, files = _names(dot)
    assert packages == [directory.name]
    assert files[0] == "config.json" and len(files) > 1
    assert all(f.startswith(f"{directory.name}/") for f in files[1:])
    assert '"bert"' in dot and '"inside"' not in dot
    assert_no_path(tmp_path, dot)


@pytest.mark.platform
def test_loom_model_dot_and_by_name_write_the_same_bytes(tmp_path: Path) -> None:
    """The command line: ``loom model .`` and ``loom model DIR``."""
    directory = copy_directory_fixture(_F.COREML_PACKAGE, tmp_path / "f")
    env_args = ["--creation-datetime", "2026-01-01T00:00:00Z"]
    one, two = tmp_path / "1.json", tmp_path / "2.json"
    done = run_loom(["model", ".", "-o", str(one), *env_args], directory)
    assert done.returncode == 0, done.stderr
    done = run_loom(
        ["model", directory.name, "-o", str(two), *env_args], directory.parent
    )
    assert done.returncode == 0, done.stderr
    assert one.read_bytes() == two.read_bytes()
    assert _names(one.read_text(encoding="utf-8"))[0] == ["tiny"]


@pytest.mark.platform
def test_a_version_control_directory_is_no_file_of_the_model(tmp_path: Path) -> None:
    directory = copy_directory_fixture(_F.TF_SAVEDMODEL, tmp_path)
    for vcs in (".git", ".hg", ".svn"):
        (directory / vcs).mkdir()
        (directory / vcs / "HEAD").write_bytes(b"ref: refs/heads/main\n")
    _, files = _names(generate_model_sbom(directory))
    assert files and not [f for f in files if "/." in f]


@pytest.fixture(name="local_git")
def _local_git(monkeypatch: pytest.MonkeyPatch) -> None:
    """Allow ``file:`` URLs, and isolate ``git`` from the user's config."""
    monkeypatch.setattr(git_url, "ALLOWED_SCHEMES", frozenset({"file"}))
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    monkeypatch.setenv("GIT_CONFIG_SYSTEM", os.devnull)
    monkeypatch.setenv("SOURCE_DATE_EPOCH", "1700000000")


@pytest.mark.skipif(shutil.which("git") is None, reason="needs git")
@pytest.mark.skipif(sys.platform == "win32", reason="file:// URLs of POSIX paths")
@pytest.mark.usefixtures("local_git")
@pytest.mark.parametrize(
    ("tail", "name"),
    [
        ("", "gitrepo"),
        ("/.git", ROOT_DIRECTORY_NAME),
        ("/variables/..", ROOT_DIRECTORY_NAME),
    ],
    ids=["named", "dot-git", "parent"],
)
def test_a_git_urls_root_that_is_the_model_is_named_by_its_repository(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    tail: str,
    name: str,
) -> None:
    """A repository whose root is a SavedModel: named by the repository (a
    URL that names none: by one fixed name), the same bytes from two clones
    in two temporary directories, no temporary name anywhere, no ``.git``
    file, and nothing beside the clone root (out of the repository) read
    or named: not the model file, its ``config.json`` and the model card
    there, which would make the directory "another serialisation"."""
    root = tmp_path / "gitrepo"
    shutil.copytree(directory_fixture(_F.TF_SAVEDMODEL), root)
    (root / "README.md").write_text("---\nlicense: mit\n---\n# card\n", "utf-8")
    (root / "config.json").write_bytes(_HF_CONFIG)
    git(root, "init", "-q")
    git(root, "checkout", "-q", "-b", "main")
    git(root, "add", ".")
    git(root, "commit", "-q", "-m", "one")
    texts = []
    for place in ("first", "second"):
        scratch = tmp_path / place
        make_hf_folder(scratch)  # beside the clone: a model and its config
        (scratch / "README.md").write_text(_OUTSIDE_CARD, "utf-8")
        monkeypatch.setattr(tempfile, "tempdir", str(scratch))
        with caplog.at_level(logging.INFO, logger="pitloom"):
            texts.append(generate_git_sbom(f"file://{root}{tail}", sbom_kind="model"))
    said = [r.getMessage() for r in caplog.records]
    assert [line for line in said if "reader-missing" in line or "no reader" in line]
    assert not [line for line in said if "safetensors" in line or "outside" in line]
    assert "serialization-ambiguous" not in {
        getattr(r, CODE_ATTR, None) for r in caplog.records
    }
    assert texts[0] == texts[1]
    packages, files = _names(texts[0])
    assert packages == [name]
    assert f"{name}/saved_model.pb" in files and f"{name}/config.json" in files
    assert not [f for f in files if "/.git" in f]
    assert "pitloom-git-" not in texts[0]
    assert "outside" not in texts[0] and "safetensors" not in texts[0]


@pytest.mark.platform
def test_a_clone_roots_parent_is_no_folder_beside_it(tmp_path: Path) -> None:
    """The parent of a Git URL's clone root is out of the repository: no
    folder whose files are beside the model. A directory inside the clone
    has its parent, and so has the same root outside a clone."""
    root = tmp_path / "clone"
    inner = root / "sub" / "m.mlpackage"
    inner.mkdir(parents=True)
    with reading_remote_clone(str(root), url="https://git.example/o/r.git"):
        assert parent_folder(root) is None
        assert parent_folder(inner) == inner.parent
    assert parent_folder(root) == tmp_path


# pylint: disable-next=too-few-public-methods
class _Counted:
    """An iterable of paths that counts the times it is iterated."""

    def __init__(self, paths: list[str]) -> None:
        self.paths = paths
        self.passes = 0

    def __iter__(self) -> Iterator[str]:
        self.passes += 1
        return iter(self.paths)


@pytest.mark.parametrize("bundles", [10, 2000])
def test_the_paths_under_each_directory_are_gathered_in_one_pass(bundles: int) -> None:
    """Whatever the number of model directories, the list is walked once
    (never once per directory: an untrusted wheel of many ``.mlpackage``
    members cannot make the scan quadratic), and outermost/under_any look
    up ancestors only."""
    paths = [f"demo/m{i}.mlpackage/Manifest.json" for i in range(bundles)]
    paths += [f"demo/m{i}.mlpackage/Data/w.bin" for i in range(bundles)]
    prefixes = _model_directory.directory_paths(paths)
    counted = _Counted(paths)
    found = _model_directory.members_by_directory(counted, prefixes)
    assert counted.passes == 1
    assert len(found) == bundles
    assert all(len(members) == 2 for members in found.values())
    nested = [*prefixes, *(f"{p}/inner.mlpackage" for p in prefixes)]
    assert _model_directory.outermost(nested) == prefixes
    inside = frozenset(prefixes)
    assert _model_directory.under_any("demo/m1.mlpackage/x/y", inside)
    assert not _model_directory.under_any("demo/m1.mlpackage", inside)


@pytest.mark.platform
@pytest.mark.parametrize("named", [".", "tiny.mlpackage", "tiny.mlpackage/"])
def test_the_model_beside_a_directory_named_from_inside_is_its_parents(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    named: str,
) -> None:
    """``cd x.mlpackage && loom model .`` beside ``model.safetensors`` and a
    Hugging Face config: the line names the file beside the directory by its
    path from where the user is (``../model.safetensors``)."""
    directory = copy_directory_fixture(_F.COREML_PACKAGE, tmp_path / "f")
    make_hf_folder(directory.parent)
    monkeypatch.chdir(directory if named == "." else directory.parent)
    with caplog.at_level(logging.INFO, logger="pitloom"):
        generate_model_sbom(Path(named), output_path=tmp_path / "out.json")
    beside = (
        os.path.join(os.pardir, "model.safetensors")
        if named == "."
        else ("model.safetensors")
    )
    assert [
        r.getMessage()
        for r in caplog.records
        if getattr(r, CODE_ATTR, None) == "serialization-ambiguous"
    ] == [
        f"FILE={named.rstrip('/') or named}: another serialisation of this "
        f"model, {beside}, is its "
        "directory's model; listed as its own model, as named"
    ]


@pytest.mark.platform
def test_shown_from_parent_cuts_and_climbs() -> None:
    here = Path(tempfile.gettempdir()) / "x"
    assert shown_from_parent(".", here) == os.path.join(os.pardir, "x")
    assert shown_from_parent("a/x/", here) == "a/x"
    assert shown_from_parent("a/x", here) == "a/x"
    assert shown_from_parent("..", here) == os.path.join(os.pardir, os.pardir, "x")
    assert shown_from_parent("/", here) == "/"


@pytest.mark.platform
def test_a_root_directory_has_a_name_and_no_parent() -> None:
    """A model directory at a file system's or drive's root: a fixed name,
    never an empty one, and no folder beside it whose files describe it."""
    root = Path(Path(tempfile.gettempdir()).anchor)
    assert model_directory_name(root) == ROOT_DIRECTORY_NAME
    assert len(ROOT_DIRECTORY_NAME) > 0
    assert parent_folder(root) is None
    assert model_directory_name(Path(tempfile.gettempdir()) / "m") == "m"


@pytest.mark.platform
def test_a_bundle_renamed_by_a_force_include_is_recognised_by_its_name(
    tmp_path: Path,
) -> None:
    """A force-include mapping ``assets/m`` to ``pkg/m.mlpackage``: the
    bundle is asked its marker by its name in the distribution."""
    source = directory_fixture(_F.COREML_PACKAGE)
    shutil.copytree(source, tmp_path / "assets" / "m")
    files = [
        ProjectFile(f"assets/m/{rel}", f"pkg/m.mlpackage/{rel}")
        for rel in sorted(
            p.relative_to(source).as_posix() for p in source.rglob("*") if p.is_file()
        )
    ]
    directories = project_directories(tmp_path, files)
    assert len(directories) == 1
    found = directories[0]
    assert (found.distribution_path, found.physical_path) == (
        "pkg/m.mlpackage",
        "assets/m",
    )
    assert found.model_format is _F.COREML_PACKAGE
