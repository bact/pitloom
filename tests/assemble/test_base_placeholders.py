# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0
"""A stated base model that names none -- ``UNKNOWN``, ``N/A``, ``none`` --
gives no package and no edge on every route that states one: a GGUF
header, a local card, a Hub card, a Hub tag, a library caller, an
enrichment fragment (owner ruling of 2026-12-23).

See also: :mod:`tests.core.test_base_model_words` (the words) and
:mod:`tests.assemble.test_caller_stated_facts` (a library caller).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
import logging
import struct
import zipfile
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble import enrich_model, generate_model_sbom
from pitloom.assemble.spdx3.document import build_model
from pitloom.core import claim as cm
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.claim.entry import entry_claims
from pitloom.extract.remote.huggingface import read_huggingface
from pitloom.extract.scanner_wheel import scan_wheel_for_ai_models
from tests._author_routes import CREATED
from tests.extract.ai_model.gguf_builders import UINT32, gguf_file, kv, text_kv
from tests.extract.remote.hf_patches._hf_patches_base import _patch_hf_calls

pytestmark = pytest.mark.platform  # files written and read

_CODE = "model-field-invalid/base-placeholder"
_HF = "https://huggingface.co"


def _drawn(text: str) -> list[str]:
    """The target of each ``descendantOf`` of the SBOM *text*; it has no
    other package than its model."""
    graph: list[dict[str, Any]] = json.loads(text)["@graph"]
    names = {e["spdxId"]: e.get("name") for e in graph if "spdxId" in e}
    edges = [e for e in graph if e.get("relationshipType") == "descendantOf"]
    drawn = sorted(str(names[t]) for e in edges for t in e["to"])
    packages = [e["name"] for e in graph if e.get("type") == "ai_AIPackage"]
    assert sorted(set(packages) - {"m", "model", "acme/model"}) == drawn
    return drawn


def _lines(caplog: pytest.LogCaptureFixture) -> list[str]:
    found = [r for r in caplog.records if getattr(r, "pitloom_code", "") == _CODE]
    assert all(r.levelno == logging.INFO for r in found)
    return [r.getMessage() for r in found]


def _model(folder: Path, entries: list[dict[str, str]], card: str = "") -> Path:
    """``m.gguf`` stating the base models *entries*, beside a card."""
    pairs = [kv(b"general.base_model.count", UINT32, struct.pack("<I", len(entries)))]
    pairs += [
        text_kv(f"general.base_model.{i}.{key}", value)
        for i, entry in enumerate(entries)
        for key, value in entry.items()
    ]
    path = folder / "m.gguf"
    path.write_bytes(
        gguf_file(0, len(pairs) if entries else 0, b"".join(pairs) if entries else b"")
    )
    if card:
        (folder / "README.md").write_text(f"---\n{card}---\n", encoding="utf-8")
    return path


@pytest.mark.parametrize(
    ("entries", "drawn", "states_none", "said"),
    [
        ([{"name": "UNKNOWN"}], [], False, 1),
        ([{"repo_url": f"{_HF}/N/A"}], [], False, 1),
        ([{"name": "None"}], [], True, 1),
        ([{"name": "none"}, {"repo_url": f"{_HF}/org/x"}], ["org/x"], False, 1),
        ([{"repo_url": f"{_HF}/org/none"}], ["org/none"], False, 0),
    ],
    ids=["unknown", "written-n-a", "none", "none-and-one", "real"],
)
# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def test_a_gguf_header(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    entries: list[dict[str, str]],
    drawn: list[str],
    states_none: bool,
    said: int,
) -> None:
    pytest.importorskip("gguf")
    model = _model(tmp_path, entries)
    with caplog.at_level(logging.INFO, logger="pitloom"):
        text = generate_model_sbom(model, creation_metadata=CREATED)
    assert _drawn(text) == drawn
    assert len(_lines(caplog)) == said
    assert ("Source: m.gguf" in text and "base_model" in text) >= states_none


def test_each_model_of_a_wheel_is_named(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Two models read from a wheel under one temporary name each have
    their line, by their path in it."""
    pytest.importorskip("gguf")
    model = _model(tmp_path, [{"name": "UNKNOWN"}])
    wheel = tmp_path / "p-1-py3-none-any.whl"
    with zipfile.ZipFile(wheel, "w") as archive:
        for name in ("p/a/m.gguf", "p/b/m.gguf"):
            archive.write(model, name)
    with caplog.at_level(logging.INFO, logger="pitloom"):
        found = scan_wheel_for_ai_models(
            wheel,
            scan_usage=False,
            usage_hint=lambda: False,
            max_bytes=10**6,
            trust=True,
        )
    assert len(found) == 2
    assert [line.partition(":")[0] for line in _lines(caplog)] == [
        "FILE=p/a/m.gguf",
        "FILE=p/b/m.gguf",
    ]


@pytest.mark.parametrize(
    ("card", "drawn"),
    [
        ("base_model: UNKNOWN\n", []),
        ("base_model: n/a\nbase_model_relation: finetune\n", []),
        ("base_model: none\n", []),
        ("base_model: [none, org/x]\n", ["org/x"]),
        ("base_model: [org/unknown]\n", ["org/unknown"]),
    ],
    ids=["unknown", "n-a-with-a-relation", "none", "none-and-one", "real"],
)
def test_a_local_card_and_its_fragment(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, card: str, drawn: list[str]
) -> None:
    pytest.importorskip("gguf")
    model = _model(tmp_path, [], card)
    said = drawn != ["org/unknown"]
    with caplog.at_level(logging.INFO, logger="pitloom"):
        text = generate_model_sbom(model, enrich=True, creation_metadata=CREATED)
        assert len(_lines(caplog)) == said
        out = tmp_path / "f.json"
        enrich_model(model, output_path=out, creation_metadata=CREATED)
    assert _drawn(text) == drawn
    assert _drawn(out.read_text(encoding="utf-8")) == drawn


def test_a_card_s_placeholder_leaves_the_file_s_base_model(tmp_path: Path) -> None:
    """The next source in the cascade stands; ``none`` differs from it."""
    pytest.importorskip("gguf")
    base = [{"repo_url": f"{_HF}/org/x"}]
    for word, conflicts in (("UNKNOWN", 0), ("none", 1)):
        model = _model(tmp_path, base, f"base_model: {word}\n")
        text = generate_model_sbom(model, enrich=True, creation_metadata=CREATED)
        assert _drawn(text) == ["org/x"]
        assert text.count("conflict/1") == conflicts, word


@pytest.mark.parametrize(
    ("value", "bases", "said"),
    [
        ("UNKNOWN", None, 1),
        ("none", [], 1),
        (["N/A", "org/x"], ["org/x"], 1),
        ("org/none", ["org/none"], 0),
    ],
)
def test_a_hub_card(
    caplog: pytest.LogCaptureFixture, value: object, bases: list[str] | None, said: int
) -> None:
    with (
        caplog.at_level(logging.INFO, logger="pitloom"),
        _patch_hf_calls(card_data={"base_model": value}),
    ):
        meta = read_huggingface("acme/model")
    assert meta.base_models == bases
    assert len(_lines(caplog)) == said
    sbom = build_model(meta, CREATED)
    assert _drawn(sbom.to_json()) == (bases or [])
    entry = meta.provenance.get("base_model")
    if bases is None:
        assert entry is None
    else:
        assert isinstance(entry, cm.ClaimText)
        assert len(entry_claims(entry) or ()) == 1


def test_a_hub_tag_of_a_placeholder_relates_nothing() -> None:
    tags = ["base_model:finetune:N/A", "base_model:quantized:org/x"]
    with _patch_hf_calls(card_data={"base_model": "org/x"}, hub_info={"tags": tags}):
        meta = read_huggingface("acme/model")
    assert meta.base_model_relations == {"org/x": "quantized"}


def test_a_library_caller(caplog: pytest.LogCaptureFixture) -> None:
    model = AiModelMetadata(name="m", base_models=["UNKNOWN", "org/unknown"])
    with caplog.at_level(logging.INFO, logger="pitloom"):
        sbom = build_model(model, CREATED)
    assert _drawn(sbom.to_json()) == ["org/unknown"]
    assert len(_lines(caplog)) == 1
