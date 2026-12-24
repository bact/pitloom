# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Guard: no provenance of an SBOM names a path as this machine spells it.

Every route that runs offline without a build is given its input by an
absolute path, from a current directory that is not the input's: a project
with a ``src/`` layout, a model file, a loom run with a model, a dataset
directory and a Croissant file, and the dataset readers called directly. No
provenance statement may hold an absolute path (POSIX or Windows), a drive
letter, a UNC prefix, a ``..`` part, the temporary directory or the user's
home.

See also: tests/core/test_source_path.py (the rule),
tests/extract/dataset/test_source_default.py (the dataset readers).
"""

from __future__ import annotations

import json
import ntpath
import os
import re
import shutil
import tempfile
import unicodedata
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from pitloom import generate, loom
from pitloom.extract.dataset import read_croissant, read_dataset_card

pytestmark = pytest.mark.platform

_FIXTURES = Path(__file__).parent / "fixtures"
_MODEL = _FIXTURES / "aimodels" / "gguf" / "stories260K.gguf"
_CROISSANT = _FIXTURES / "croissant" / "full.json"
_DRIVE = re.compile(r"^[A-Za-z]:[\\/]")
_SEGMENT = re.compile(r"(?:^|\| )(?:Source|Container|File): ([^|]*?)(?= \||$)")
#: Keys of a claim that name where a value was read.
_PATH_KEYS = frozenset({"source", "container", "label"})


@pytest.fixture(name="work")
def work_fixture(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """``proj`` (a ``src/`` layout), ``outside`` (a model, a Croissant file,
    a dataset directory) and the current directory ``cwd``, all apart."""
    package = tmp_path / "proj" / "src" / "pk"
    package.mkdir(parents=True)
    (tmp_path / "proj" / "pyproject.toml").write_bytes(
        b'[build-system]\nrequires = ["hatchling"]\n'
        b'build-backend = "hatchling.build"\n'
        b'[project]\nname = "pk"\nversion = "1.0"\nlicense-files = ["LICENSE"]\n'
        b'readme = "README.md"\ndependencies = ["requests>=2"]\n'
    )
    (tmp_path / "proj" / "LICENSE").write_bytes(b"MIT License\n")
    (tmp_path / "proj" / "README.md").write_bytes(b"# pk\n")
    # Not the LICENSE file's MIT: that element is named by its first source.
    (package / "__init__.py").write_bytes(b"# SPDX-License-Identifier: ISC\n")
    (package / "a.py").write_bytes(b"x = 1\n")
    outside = tmp_path / "outside"
    (outside / "corpus").mkdir(parents=True)
    (outside / "corpus" / "README.md").write_bytes(
        b"---\nlicense: mit\npretty_name: D\ntags: [a]\n---\n"
    )
    (outside / "corpus" / "a.csv").write_bytes(b"1\n")
    shutil.copy(_MODEL, outside / "m.gguf")
    shutil.copy(_CROISSANT, outside / "ds.json")
    (tmp_path / "cwd").mkdir()
    monkeypatch.chdir(tmp_path / "cwd")
    return tmp_path


def _strings(value: Any, key: str = "") -> Iterator[tuple[str, str]]:
    """Every string in *value* with the key it is under."""
    if isinstance(value, str):
        yield key, value
    elif isinstance(value, dict):
        for name, item in value.items():
            yield from _strings(item, name)
    elif isinstance(value, list):
        for item in value:
            yield from _strings(item, key)


def _statements(sbom: str) -> Iterator[Any]:
    """Each annotation statement of *sbom*, parsed when it is JSON."""
    for element in json.loads(sbom)["@graph"]:
        statement = element.get("statement")
        if isinstance(statement, str):
            try:
                yield json.loads(statement)
            except ValueError:
                yield statement


def _is_machine_path(text: str) -> bool:
    """Whether *text* names a file as one machine does: absolute in either
    flavour, on a drive, on a share, or through a ``..``."""
    return bool(
        os.path.isabs(text)
        or ntpath.isabs(text)
        or _DRIVE.match(text)
        or text.startswith("\\\\")
        or ".." in re.split(r"[\\/]", text)
    )


def _breaches(statements: Iterator[Any], work: Path) -> list[str]:
    """The provenance strings that break the rule."""
    places = {work, Path(os.path.realpath(work)), Path.home()}
    places.add(Path(tempfile.gettempdir()))
    leaks = {str(p) for p in places} | {p.as_posix() for p in places}
    found = []
    for statement in statements:
        for key, text in _strings(statement):
            named = _SEGMENT.findall(text)
            if key in _PATH_KEYS and "://" not in text and not named:
                named = [text]
            if any(leak in text for leak in leaks) or any(
                _is_machine_path(name) for name in named if "://" not in name
            ):
                found.append(f"{key}: {text}")
    return found


def test_the_checker_sees_a_breach(work: Path) -> None:
    """The guard is not vacuous: each kind of machine path is caught."""
    bad = [
        {"source": str(work / "proj" / "a.py")},
        {"field": {"x": {"source": "C:\\Users\\me\\ds.json"}}},
        {"source": "\\\\server\\share\\m.gguf"},
        {"source": "../outside/a.py"},
        "Source: /home/me/ds.json | Field: name",
        {"legacy": {"x": "Source: a.py | Container: D:/work/x.whl"}},
    ]
    assert len(_breaches(iter(bad), work)) == len(bad)
    good = [
        {"source": "src/pk/a.py", "container": "https://example.org/a/b"},
        "Source: ds.json | Field: name",
        {"source": "pyproject.toml, setup.cfg"},
    ]
    assert not _breaches(iter(good), work)


def test_project_route(work: Path) -> None:
    sbom = generate(work / "proj", offline=True, extract_file_header=True)
    statements = list(_statements(sbom))
    assert any("src/pk/__init__.py" in json.dumps(s) for s in statements)
    assert not _breaches(iter(statements), work)
    assert str(work) not in sbom and work.as_posix() not in sbom


def test_model_route(work: Path) -> None:
    sbom = generate(work / "outside" / "m.gguf")
    statements = list(_statements(sbom))
    assert any("m.gguf" in json.dumps(s) for s in statements)
    assert not _breaches(iter(statements), work)
    assert str(work) not in sbom and work.as_posix() not in sbom


def test_loom_route(work: Path) -> None:
    outside = work / "outside"
    fragment = work / "cwd" / "run.spdx3.json"
    with loom.Run(str(fragment)):
        loom.set_model("m", path=str(outside / "m.gguf"))
        loom.add_dataset(
            "corpus", croissant=str(outside / "ds.json"), declared_license="MIT"
        )
    statements = list(_statements(fragment.read_text(encoding="utf-8")))
    assert any("ds.json" in json.dumps(s) for s in statements)
    assert not _breaches(iter(statements), work)


def test_dataset_readers(work: Path) -> None:
    outside = work / "outside"
    card = read_dataset_card(outside / "corpus")
    assert card is not None
    read = [read_croissant(outside / "ds.json").provenance, card.provenance]
    assert all(read)
    assert not _breaches(iter(read), work)


def _records(statements: list[Any]) -> list[dict[str, Any]]:
    """Every claim record of the ``fields`` *statements*."""
    found: list[dict[str, Any]] = []
    for statement in statements:
        if isinstance(statement, dict) and isinstance(statement.get("field"), dict):
            found += [r for r in statement["field"].values() if isinstance(r, dict)]
    return found


@pytest.mark.parametrize("route", ["project", "model"])
def test_a_listed_name_is_the_listed_form_of_its_source(work: Path, route: str) -> None:
    """Drift guard between the two names of a source: where a record has
    ``listed``, it differs from ``source`` and ``source`` is its NFC form;
    an ASCII-named input has none."""
    if route == "project":
        sbom = generate(work / "proj", offline=True, extract_file_header=True)
    else:
        sbom = generate(work / "outside" / "m.gguf")
    records = _records(list(_statements(sbom)))
    assert any("source" in record for record in records)
    for record in records:
        if "listed" in record:
            assert record["listed"] != record["source"]
            assert unicodedata.normalize("NFC", record["listed"]) == record["source"]
    assert not any("listed" in record for record in records)
    assert "Listed: " not in sbom
