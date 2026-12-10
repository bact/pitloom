# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A name taken from the disk is NFC before it reaches a document's
namespace or an id: one file gives the same ids whether its name is
stored composed or decomposed. Each route is run twice, once for each
form of the name, and the two results compared.

See also: tests/assemble/test_file_element_names.py (an element's name),
tests/extract/test_model_listed.py (``Source`` and ``Listed``).
"""

from __future__ import annotations

import json
import os
import re
import shutil
import unicodedata
from pathlib import Path

import pytest

from pitloom import generate, loom
from pitloom.core.document import archive_identity
from pitloom.extract.dataset.card import read_dataset_card
from pitloom.id_registry import IdRegistry

pytestmark = pytest.mark.platform

_MODEL = (
    Path(__file__).parent.parent
    / "fixtures"
    / "aimodels"
    / "safetensors"
    / "marian-tiny-random.safetensors"
)
_NFC = "caf\u00e9"
_NFD = unicodedata.normalize("NFD", _NFC)
_FORMS = (_NFC, _NFD)
_UUID = re.compile(r"[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}")


def _kept(directory: Path, name: str) -> None:
    """Skip unless *directory* lists *name* in that very form."""
    if name not in os.listdir(directory):
        pytest.skip("the file system does not keep this form of the name")


def _ids_and_names(graph: list[dict[str, object]]) -> list[tuple[str, str]]:
    """Each element's id (a run's random UUID masked) and name, sorted."""
    return sorted(
        (_UUID.sub("U", str(element.get("spdxId"))), str(element.get("name")))
        for element in graph
    )


def test_a_model_named_by_its_file_stem(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SOURCE_DATE_EPOCH", "1700000000")
    found: list[list[tuple[str, str]]] = []
    for stem in _FORMS:
        work = tmp_path / f"m{len(found)}"
        work.mkdir()
        shutil.copy(_MODEL, work / f"{stem}.safetensors")
        _kept(work, f"{stem}.safetensors")
        graph = json.loads(generate(work / f"{stem}.safetensors"))["@graph"]
        found.append(sorted((str(e.get("spdxId")), str(e.get("name"))) for e in graph))
    assert _NFC != _NFD and found[0] == found[1]  # the UUID too: nothing masked
    model = [pair for pair in found[1] if "#AIPackage-" in pair[0]]
    assert [name for _, name in model] == [_NFC]
    assert all(_NFD not in ident for ident, _ in found[1])
    assert any(f"/{_NFC}-" in ident for ident, _ in found[1])


def test_a_dataset_named_by_its_card_s_directory(tmp_path: Path) -> None:
    names: list[str] = []
    for stem in _FORMS:
        work = tmp_path / f"c{len(names)}"
        (work / stem).mkdir(parents=True)
        _kept(work, stem)
        (work / stem / "README.md").write_bytes(b"---\nlicense: mit\n---\n# D\n")
        card = read_dataset_card(work / stem)
        assert card is not None
        names.append(card.name)
    assert names == [_NFC, _NFC]


def test_a_loom_run_naming_a_dataset_directory_and_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """No ID registry: the dataset's package, the file's own element and
    the entries about them are named, and their ids made, from the path."""
    found: list[list[tuple[str, str]]] = []
    for stem in _FORMS:
        work = tmp_path / f"r{len(found)}"
        (work / f"d{stem}").mkdir(parents=True)
        _kept(work, f"d{stem}")
        (work / f"d{stem}" / "a.csv").write_bytes(b"a\n1\n")
        (work / f"{stem}.csv").write_bytes(b"a\n2\n")
        monkeypatch.chdir(work)
        with loom.Run("run.spdx3.json"):
            loom.set_model("m")
            loom.add_dataset(f"d{stem}")
            loom.add_dataset(f"{stem}.csv")
            loom.add_dataset(f"not-a-path-{stem}")  # the caller's own name: data
        graph = json.loads((work / "run.spdx3.json").read_bytes())["@graph"]
        found.append(_ids_and_names(graph))
    own = [pair for pair in found[1] if "not-a-path-" in pair[1]]
    assert [name for _, name in own] == [f"not-a-path-{_NFD}"]
    rest = [
        [pair for pair in pairs if "not-a-path-" not in "".join(pair)]
        for pairs in found
    ]
    assert rest[0] == rest[1]
    names = {name for _, name in rest[1]}
    assert {f"d{_NFC}", f"{_NFC}.csv"} <= names
    assert not any(_NFD in ident or _NFD in name for ident, name in rest[1])


def test_an_archive_s_file_name_seeds_one_id_in_both_forms(tmp_path: Path) -> None:
    seeds: list[str | None] = []
    for stem in _FORMS:
        work = tmp_path / f"a{len(seeds)}"
        work.mkdir()
        (work / f"{stem}-1.0-py3-none-any.whl").write_bytes(b"")
        _kept(work, f"{stem}-1.0-py3-none-any.whl")
        identity = archive_identity(False, work / f"{stem}-1.0-py3-none-any.whl")
        seeds.append(identity["identity_seed"])
    assert seeds == [f"{_NFC}-1.0-py3-none-any.whl"] * 2
    assert archive_identity(True, "x.whl")["identity_seed"] is None


def test_a_new_registry_s_namespace_is_of_the_nfc_name(tmp_path: Path) -> None:
    spaces = [
        _UUID.sub("U", IdRegistry.new(stem, path=tmp_path / f"{index}.toml").namespace)
        for index, stem in enumerate(_FORMS)
    ]
    assert spaces[0] == spaces[1] and _NFC in spaces[0]
