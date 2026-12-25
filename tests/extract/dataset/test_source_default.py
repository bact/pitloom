# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""How the dataset readers name their file in provenance when the caller
gives no label: never by an absolute or OS-native path. A label given is
written as given.

As built, owner to confirm: a file given alone is named from the current
directory.

See also: tests/core/test_source_path.py (the rule itself).
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from pitloom.core.dataset_metadata import DatasetMetadata
from pitloom.core.provenance import parse_provenance_value
from pitloom.extract.dataset import croissant, read_croissant, read_dataset_card

pytestmark = pytest.mark.platform

_DOCUMENT = json.dumps({"name": "ds", "license": "MIT", "version": "1"}).encode()
_CARD = b"---\nlicense: mit\npretty_name: D\n---\n"


@pytest.fixture(name="project")
def project_fixture(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """The current directory ``proj`` with ``data/ds.json`` and a dataset
    directory ``data/corpus``; the same two beside it, in ``outside``."""
    for base in (tmp_path / "proj" / "data", tmp_path / "outside"):
        (base / "corpus").mkdir(parents=True)
        (base / "ds.json").write_bytes(_DOCUMENT)
        (base / "corpus" / "README.md").write_bytes(_CARD)
    monkeypatch.chdir(tmp_path / "proj")
    return tmp_path / "proj"


def _sources(meta: DatasetMetadata | None) -> set[str]:
    """The ``Source`` of every provenance entry of *meta*."""
    assert meta is not None and meta.provenance
    return {
        entry.split(" | ")[0].removeprefix("Source: ")
        for entry in meta.provenance.values()
    }


@pytest.mark.parametrize("as_text", [False, True], ids=["path", "str"])
def test_croissant_inside_is_relative_and_outside_is_the_name(
    project: Path, as_text: bool
) -> None:
    inside = project / "data" / "ds.json"
    outside = project.parent / "outside" / "ds.json"
    assert inside.is_absolute() and outside.is_absolute()
    assert _sources(read_croissant(str(inside) if as_text else inside)) == {
        "data/ds.json"
    }
    assert _sources(read_croissant(str(outside) if as_text else outside)) == {"ds.json"}
    typed = os.path.join("data", "ds.json")  # the host's separator
    assert _sources(read_croissant(typed)) == {"data/ds.json"}
    assert _sources(read_croissant(os.path.join("..", "outside", "ds.json"))) == {
        "ds.json"
    }


def test_croissant_label_is_written_as_given(project: Path) -> None:
    """The caller's own label is theirs: no path rule applies to it."""
    path = project / "data" / "ds.json"
    for label in (path.as_posix(), "my dataset"):
        assert _sources(read_croissant(path, label=label)) == {label}


def test_croissant_url_is_named_as_given() -> None:
    """A URL is no path on disk: its default label is the URL."""
    url = "https://example.org/data/ds.json"
    # pylint: disable-next=protected-access
    assert croissant._default_label(url) == url


def test_croissant_backslash_file_name_stays(project: Path) -> None:
    """On POSIX a backslash is a name character: it is neither split off
    nor turned into ``/``. The path is made first, then escaped: doubled
    in the one-line form, exact when read back (as the JSON holds it)."""
    path = Path(os.path.join(project, "data", "c\\d.json"))
    try:
        path.write_bytes(_DOCUMENT)
    except OSError:
        pytest.skip("no backslash in a file name on this file system")
    if "c\\d.json" not in os.listdir(project / "data"):
        pytest.skip("a backslash is a separator on this file system")
    entry = read_croissant(path).provenance["name"]
    assert entry == "Source: data/c\\\\d.json" + (
        " | Kind: card | Location: #/name | Asserter: originator | Basis: declared"
    )
    assert parse_provenance_value(entry)["source"] == "data/c\\d.json"


def test_card_inside_is_relative_and_outside_is_the_directory_name(
    project: Path,
) -> None:
    inside = project / "data" / "corpus"
    outside = project.parent / "outside" / "corpus"
    assert _sources(read_dataset_card(inside)) == {"data/corpus/README.md"}
    assert _sources(read_dataset_card(outside)) == {"corpus/README.md"}
    assert _sources(read_dataset_card(Path("data") / "corpus")) == {
        "data/corpus/README.md"
    }
    assert _sources(read_dataset_card(inside, label="x/y")) == {"x/y/README.md"}


def test_card_of_the_current_directory(
    project: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(project / "data" / "corpus")
    assert _sources(read_dataset_card(Path("."))) == {"README.md"}
