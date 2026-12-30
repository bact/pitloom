# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Each reader of a licence field reads a list of two as its row of
:mod:`pitloom.core.licence_list` says: the table is what Pitloom does, not
what somebody remembers of it.

See also: tests/core/test_licence_list.py (the rows and the function).
"""

from __future__ import annotations

import json
import logging
from collections.abc import Callable
from pathlib import Path
from unittest.mock import create_autospec

import pytest

from pitloom.core.dataset_metadata import DatasetMetadata
from pitloom.core.licence_list import LIST_READINGS, ONE, READ, read_list
from pitloom.extract._file_headers import parse_file_header
from pitloom.extract._license_detect import license_candidates_from_members
from pitloom.extract._license_resolve import resolve_value
from pitloom.extract.dataset.card import read_dataset_card
from pitloom.extract.dataset.croissant import read_croissant
from pitloom.extract.project import read_project
from pitloom.extract.remote import huggingface_fetch
from pitloom.extract.remote._hub_claims import HubRepo
from pitloom.extract.remote._hub_files import HubFiles
from pitloom.extract.remote._hub_outcomes import FileOutcomes
from tests._installed_dependency import install, library_graph, package_id
from tests._root_licence import APACHE_TEXT, MIT_TEXT, ROUTES, Sources, said

pytestmark = [pytest.mark.platform, pytest.mark.usefixtures("licenseid_db_path")]

_TWO = ("Apache-2.0", "MIT")
_FILES = {"LICENSE": APACHE_TEXT, "COPYING": MIT_TEXT}
_BACKEND = '[build-system]\nrequires = ["{0}"]\nbuild-backend = "{1}"\n'


def _project(tmp_path: Path, **files: str) -> list[str]:
    """The licence a project directory of *files* states."""
    for name, text in files.items():
        (tmp_path / name.replace("_", ".")).write_bytes(text.encode())
    try:
        metadata = read_project(tmp_path)[0]
    except ValueError:  # the project table is refused as a whole
        return []
    return [metadata.license_name] if metadata.license_name else []


def _root_files(tmp_path: Path) -> list[str]:
    graph = ROUTES["directory"](tmp_path, Sources(files=_FILES))
    return said(graph).declared


def _dependency_files(tmp_path: Path) -> list[str]:
    files = {f"licenses/{name}": data for name, data in _FILES.items()}
    with pytest.MonkeyPatch.context() as patch:
        patch.syspath_prepend(str(install(tmp_path / "site", "", files)))
        graph = library_graph(tmp_path)
    return said(graph, package_id(graph)).declared


def _member(name: str, text: str) -> list[str]:
    found = license_candidates_from_members({name: text.encode()})
    return [candidate.value for candidate in found]


def _dataset(meta: DatasetMetadata | None) -> list[str]:
    assert meta is not None and meta.license is not None
    further = meta.further_licenses
    return [meta.license, *(further.texts if further else ())]


def _croissant(tmp_path: Path) -> list[str]:
    path = tmp_path / "croissant.json"
    context = {"@vocab": "https://schema.org/", "cr": "http://mlcommons.org/croissant/"}
    data = {"@context": context, "@type": "Dataset", "name": "d", "license": _TWO}
    path.write_bytes(json.dumps(data).encode())
    return _dataset(read_croissant(path))


def _dataset_card(tmp_path: Path) -> list[str]:
    (tmp_path / "README.md").write_bytes(
        b"---\nlicense:\n- Apache-2.0\n- MIT\n---\n# d\n"
    )
    return _dataset(read_dataset_card(tmp_path))


def _hub(tmp_path: Path, card: dict[str, object], files: list[str]) -> list[str]:
    """The licence of a Hub model whose card and licence files are these."""
    for name in files:
        (tmp_path / name).write_bytes(_FILES[name])
    hub = create_autospec(HubFiles, instance=True)
    hub.outcomes = FileOutcomes()
    hub.asks_hub = True
    hub.read.side_effect = lambda _model, name, **_kwargs: tmp_path / name
    data = {"card_data": card, "hub_info": {"license_files": files}}
    # pylint: disable-next=protected-access
    licence, further, _vague = huggingface_fetch._resolve_license(
        hub, data, "a/b", {}, HubRepo("https://huggingface.co/a/b")
    )
    return [licence, *(further.texts if further else ())] if licence else []


def _tags(_tmp: Path) -> list[str]:
    head = b"".join(b"# SPDX-License-Identifier: %s\n" % x.encode() for x in _TWO)
    header = parse_file_header(head)
    assert header is not None and header.spdx_license_identifier is not None
    return [header.spdx_license_identifier]


def _classifiers(tmp_path: Path) -> list[str]:
    names = ("ISC License (ISCL)", "MIT License")
    listed = json.dumps([f"License :: OSI Approved :: {name}" for name in names])
    sources = Sources(f"classifiers = {listed}\n")
    return said(ROUTES["directory"](tmp_path, sources)).declared


def _slash(_tmp: Path) -> list[str]:
    found = resolve_value("/".join(_TWO))
    return [found.expression] if found else []


_HATCH = _BACKEND.format("hatchling", "hatchling.build")
_CORE = _BACKEND.format("poetry-core", "poetry.core.masonry.api")
_TABLE = 'name = "d"\nversion = "1"\nlicense = '
_SETUP = 'from setuptools import setup\nsetup(name="d", license='

#: The row of a field that holds one value -> its reader, given the literal of
#: that value: TOML, Python and JSON write a text and a list alike.
_ONE_VALUE: dict[str, Callable[[Path, str], list[str]]] = {
    "project-license": lambda tmp, value: _project(
        tmp, pyproject_toml=f"{_HATCH}[project]\n{_TABLE}{value}\n"
    ),
    "poetry-license": lambda tmp, value: _project(
        tmp, pyproject_toml=f"{_CORE}[tool.poetry]\n{_TABLE}{value}\n"
    ),
    "setuptools-license": lambda tmp, value: _project(
        tmp, setup_py=f"{_SETUP}{value})\n"
    ),
    "codemeta-json": lambda _, value: _member(
        "codemeta.json", f'{{"license": {value}}}'
    ),
}

#: The row -> what its reader gives for a list of :data:`_TWO`.
_READERS: dict[str, Callable[[Path], list[str]]] = {
    "trove-classifiers": _classifiers,
    "licence-files": _root_files,
    "dependency-licence-files": _dependency_files,
    "huggingface-licence-files": lambda tmp: _hub(tmp, {}, list(_FILES)),
    "citation-cff": lambda _: _member(
        "CITATION.cff", "license:\n  - Apache-2.0\n  - MIT\n"
    ),
    "spdx-license-identifier": _tags,
    "huggingface-model-card": lambda tmp: _hub(tmp, {"license": [*_TWO]}, []),
    "huggingface-dataset-card": _dataset_card,
    "croissant": _croissant,
    "slash-in-one-value": _slash,
}
#: Rows whose field cannot hold a list: a header or key of one text.
_ONE_TEXT = {
    "coreml",
    "core-metadata-license-expression",
    "core-metadata-license",
    "gguf",
    "huggingface-dataset-license-name",
    "huggingface-model-license-name",
    "onnx",
    "pytorch-pt2",
    "safetensors",
    "safetensors-modelspec",
    "tflite",
}


def test_every_row_that_is_read_has_its_reader_here() -> None:
    read = {kind for kind, row in LIST_READINGS.items() if row.status == READ}
    assert read == {*_READERS, *_ONE_VALUE} | _ONE_TEXT
    assert all(LIST_READINGS[kind].applied == ONE for kind in {*_ONE_VALUE} | _ONE_TEXT)


@pytest.mark.parametrize("kind", _READERS)
def test_a_reader_reads_a_list_as_its_row_says(
    kind: str, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.ERROR):
        found = _READERS[kind](tmp_path)
    items = ("ISC", "MIT") if kind == "trove-classifiers" else _TWO
    listed = read_list(kind, items)
    assert found == ([listed.joined] if listed.joined else [*listed.statements])


@pytest.mark.parametrize("kind", _ONE_VALUE)
def test_a_field_of_one_value_takes_no_list(
    kind: str, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.ERROR):
        assert _ONE_VALUE[kind](tmp_path, '"MIT"') == ["MIT"]
        assert _ONE_VALUE[kind](tmp_path, json.dumps(_TWO)) == []
