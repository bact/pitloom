# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The notes of the rows of AI models and datasets in
``docs/licence-lists.md``: each whole, and a run of the reader that shows it.
No network: the Hub is patched.

See also: tests/assemble/test_licence_lists_notes.py (the table) and
tests/assemble/_licence_notes_projects.py (projects and packages).
"""

from __future__ import annotations

import json
import struct
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Final
from unittest.mock import patch

import pytest

from pitloom import loom
from pitloom.assemble import generate_model_sbom, generate_project_sbom
from tests._author_routes import CREATED
from tests._license_graph import license_targets
from tests._root_licence import APACHE_TEXT, MIT_TEXT, graph_of_sbom, said
from tests.assemble._licence_notes_projects import Case
from tests.extract.ai_model.gguf_builders import gguf_file, text_kv
from tests.extract.remote.hf_patches._hf_patches_base import patch_hub_fetch

_HUB: Final = "pitloom.extract.remote.huggingface_fetch"
_DATASETS: Final = "pitloom.extract.remote.huggingface_dataset"
_CARD: Final = b"---\nlicense: apache-2.0\n---\n# d\n"


def _licences(graph: list[dict[str, Any]], kind: str) -> list[str]:
    """What is declared of the one element of type *kind*."""
    (element,) = [e for e in graph if e["type"] == kind]
    return said(graph, element["spdxId"]).declared


@contextmanager
def _hub(
    card: dict[str, Any],
    files: dict[str, bytes],
    tmp: Path,
    commit: str | None = "a" * 40,
) -> Iterator[None]:
    """A Hub whose model ``acme/model`` has *card* and the *files*, and
    whose datasets each have the card :data:`_CARD`."""
    tmp.mkdir(parents=True, exist_ok=True)

    def serve(_repo: str, name: str, **kwargs: Any) -> Path | None:
        data = _CARD if kwargs["repo_type"] == "dataset" else files.get(name)
        if data is None:
            return None
        path = tmp / name
        path.write_bytes(data)
        return path

    info = {"author": "acme", "sha": commit, "license_files": list(files)}
    with (
        patch(f"{_HUB}._load_model_info", autospec=True, return_value=info),
        patch(f"{_HUB}._load_model_card", autospec=True, return_value=("", card)),
        patch(f"{_HUB}.load_hub_config", autospec=True, return_value=None),
        patch(f"{_DATASETS}._load_dataset_info", autospec=True, return_value={}),
        patch_hub_fetch(serve),
    ):
        yield


def _hub_graph(
    tmp: Path,
    card: dict[str, Any],
    files: dict[str, bytes] | None = None,
    commit: str | None = "a" * 40,
) -> list[dict[str, Any]]:
    with _hub(card, files or {}, tmp, commit):
        sbom = generate_model_sbom("acme/model", creation_metadata=CREATED)
    return graph_of_sbom(sbom)


def _safetensors(folder: Path, metadata: dict[str, str] | None = None) -> Path:
    """A model file of *metadata* in *folder*."""
    folder.mkdir(parents=True, exist_ok=True)
    header = json.dumps({"__metadata__": {"format": "pt", **(metadata or {})}})
    path = folder / "m.safetensors"
    path.write_bytes(struct.pack("<Q", len(header)) + header.encode())
    return path


def _local(model: Path, *, enrich: bool = False) -> list[str]:
    sbom = generate_model_sbom(model, creation_metadata=CREATED, enrich=enrich)
    return _licences(graph_of_sbom(sbom), "ai_AIPackage")


def _hub_files(tmp: Path) -> None:
    both = APACHE_TEXT + b"\n\n" + MIT_TEXT
    cases: list[tuple[dict[str, Any], dict[str, bytes], list[str]]] = [
        ({}, {"LICENSE": APACHE_TEXT, "COPYING": MIT_TEXT}, ["Apache-2.0"]),
        ({}, {"LICENSE": b"Ask us.\n", "COPYING": MIT_TEXT}, ["MIT"]),
        ({}, {"LICENSE": both, "COPYING": MIT_TEXT}, []),
        ({"license": "other"}, {"LICENSE": MIT_TEXT}, ["MIT"]),
        ({"license": "apache-2.0"}, {"LICENSE": MIT_TEXT}, ["Apache-2.0"]),
    ]
    for number, (card, files, declared) in enumerate(cases):
        graph = _hub_graph(tmp / str(number), card, files)
        assert _licences(graph, "ai_AIPackage") == declared, number
    model = _safetensors(tmp / "local")
    (model.parent / "LICENSE").write_bytes(MIT_TEXT)
    assert _local(model) == _local(model, enrich=True) == []


def _model_card(tmp: Path) -> None:
    graph = _hub_graph(tmp / "h", {"license": ["other", "mit", "unknown"]})
    assert _licences(graph, "ai_AIPackage") == ["MIT"]
    model = _safetensors(tmp / "m")
    (model.parent / "README.md").write_bytes(b"---\nlicense: apache-2.0\n---\n")
    assert _local(model) == []
    assert _local(model, enrich=True) == ["Apache-2.0"]
    _safetensors(tmp / "m", {"license": "MIT"})
    assert _local(model) == ["MIT"]
    assert sorted(_local(model, enrich=True)) == ["Apache-2.0", "MIT"]


def _model_license_name(tmp: Path) -> None:
    named = {"license_name": "Acme", "license_link": "LICENSE.md"}
    page = "https://www.apache.org/licenses/LICENSE-2.0"
    spdx = {"license_name": "apache-2.0", "license_link": page}
    other = {"license_name": "isc", "license_link": page}
    cases: list[tuple[object, dict[str, str], list[str]]] = [
        (["mit", "other"], named, ["MIT", "Acme (LICENSE.md)"]),
        (["mit", "other"], spdx, ["MIT", "Apache-2.0"]),
        (["mit", "other"], other, ["MIT", f"isc ({page})"]),
        (["mit", "unknown"], named, ["MIT"]),
        ("other", named, []),
    ]
    for number, (stated, keys, declared) in enumerate(cases):
        graph = _hub_graph(tmp / str(number), {"license": stated, **keys})
        assert sorted(_licences(graph, "ai_AIPackage")) == sorted(declared), number


def _run_loom(tmp: Path, **arguments: Any) -> list[dict[str, Any]]:
    """The graph of a ``loom`` run, in *tmp*, that adds the dataset
    ``data``."""
    output = tmp / "loom.spdx3.json"
    with pytest.MonkeyPatch.context() as context:
        context.chdir(tmp)
        context.setattr(
            "pitloom._loom_active_run._get_caller_script_path", lambda: "train.py"
        )
        with loom.run(output):
            loom.add_dataset("data", **arguments)
    return graph_of_sbom(output.read_text(encoding="utf-8"))


def _dataset_directory(tmp: Path) -> Path:
    """A project with the dataset directory ``data`` and its card."""
    (tmp / "data").mkdir(parents=True)
    (tmp / "data" / "README.md").write_bytes(_CARD)
    (tmp / "train.py").write_bytes(b"run()\n")
    return tmp


def _project_scan(root: Path) -> list[dict[str, Any]]:
    """What ``loom project`` gives for *root*."""
    (root / "pyproject.toml").write_bytes(b'[project]\nname = "d"\nversion = "1"\n')
    return graph_of_sbom(generate_project_sbom(root, offline=True))


def _dataset_card(tmp: Path) -> None:
    graph = _hub_graph(tmp / "h", {"datasets": ["acme/data"]})
    assert _licences(graph, "dataset_DatasetPackage") == ["Apache-2.0"]
    root = _dataset_directory(tmp / "p")
    graph = _run_loom(root)
    assert _licences(graph, "dataset_DatasetPackage") == ["Apache-2.0"]
    assert license_targets(_project_scan(root)) == []
    # A dataset a local model card lists has no card read.
    model = _safetensors(root)
    (root / "README.md").write_bytes(b"---\ndatasets:\n- data\n---\n")
    sbom = generate_model_sbom(model, creation_metadata=CREATED, enrich=True)
    assert _licences(graph_of_sbom(sbom), "dataset_DatasetPackage") == []


def _license_name(tmp: Path) -> None:
    cases: list[tuple[Any, list[str]]] = [
        ("other", ["my-terms"]),
        (["other", "mit"], ["MIT"]),
        ("mit", ["MIT"]),
    ]
    for number, (value, declared) in enumerate(cases):
        root = _dataset_directory(tmp / str(number))
        card = json.dumps({"license": value, "license_name": "my-terms"})
        (root / "data" / "README.md").write_bytes(f"---\n{card}\n---\n".encode())
        found = _licences(_run_loom(root), "dataset_DatasetPackage")
        assert found == declared, value


def _croissant(tmp: Path) -> None:
    root = _dataset_directory(tmp / "p")
    (root / "data" / "README.md").unlink()
    data = {
        "@context": {"@vocab": "https://schema.org/",
                     "cr": "http://mlcommons.org/croissant/"},
        "@type": "Dataset",
        "name": "data",
        "license": "MIT",
    }  # fmt: skip
    for path in (root / "croissant.json", root / "data" / "croissant.json"):
        path.write_bytes(json.dumps(data).encode())
    graph = _run_loom(root, croissant="croissant.json")
    assert _licences(graph, "dataset_DatasetPackage") == ["MIT"]
    assert _licences(_run_loom(root), "dataset_DatasetPackage") == []
    assert license_targets(_project_scan(root)) == []
    with pytest.raises(ValueError, match="croissant"):
        _run_loom(root, croissant="https://example.org/croissant.json")


def _gguf(tmp: Path) -> None:
    pytest.importorskip("gguf")
    cases = [
        ({"general.license": "MIT", "general.license.name": "Apache-2.0"}, "MIT"),
        ({"general.license.name": "Apache-2.0"}, "Apache-2.0"),
        ({"general.license": "other", "general.license.name": "my-terms"},
         "my-terms"),
    ]  # fmt: skip
    for number, (keys, declared) in enumerate(cases):
        path = tmp / f"{number}.gguf"
        pairs = {"general.architecture": "llama", **keys}
        body = b"".join(text_kv(key, value) for key, value in pairs.items())
        path.write_bytes(gguf_file(0, len(pairs), body))
        assert _local(path) == [declared], number


def _safetensors_key(tmp: Path) -> None:
    both = {"license": "MIT", "modelspec.license": "ISC"}
    assert _local(_safetensors(tmp / "both", both)) == ["ISC"]
    assert _local(_safetensors(tmp / "one", {"license": "MIT"})) == ["MIT"]


CASES: Final[dict[str, Case]] = {
    "huggingface-licence-files": (
        "read on the Hub, not in a local folder, when the model card names no "
        "licence; the first file, in this order, whose licence is recognised. A "
        "file that holds the texts of several licences ends the search with none",
        _hub_files,
    ),
    "huggingface-model-card": (
        "read on the Hub; in a local folder with `--enrich`, declared beside "
        "the licence of the model file where the two differ. An item that names none "
        "(`other`, `unknown`) is left out beside one that does, but for an `other` "
        "that `license_name` names",
        _model_card,
    ),
    "huggingface-model-license-name": (
        "read when the list of licences has an `other` beside a licence, in a card "
        "read as above: the name with the link (`Acme (LICENSE.md)`), or the name "
        "alone when it is an SPDX licence that the link does not contradict; an "
        "`other` alone stays as it is",
        _model_license_name,
    ),
    "huggingface-dataset-card": (
        "read for a dataset that a Hub model lists, and for a dataset directory "
        "that a `loom` library call such as `loom.add_dataset()` names; `loom "
        "project` reads no dataset card",
        _dataset_card,
    ),
    "huggingface-dataset-license-name": (
        "read when the licence is `other` alone, in a card read as above",
        _license_name,
    ),
    "croissant": (
        "read only when a `loom` library call passes `croissant=` with a local "
        "file; `loom project` reads no Croissant file",
        _croissant,
    ),
    "gguf": (
        "the name when the first field is absent or a placeholder such as `other`",
        _gguf,
    ),
    "safetensors": ("read when there is no `modelspec.license`", _safetensors_key),
}
