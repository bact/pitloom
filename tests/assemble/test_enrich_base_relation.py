# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A local model card's ``base_model_relation`` is stated of the base
models the card names, or, when it names none, of the model file's: for
one the model file names, ``--enrich`` writes it on the ``descendantOf``;
a ``loom enrich`` or ``enrich_model()`` fragment restates that
relationship with it. A base model only the card names is drawn in the
fragment, with the relation; one only the file names gets none when the
card names any.

See also: tests/assemble/test_enrich_base_relation_merged.py (the fragment
merged) and tests/core/test_dataset_roles.py.
"""

from __future__ import annotations

import json
import logging
import sys
from pathlib import Path

import pytest

from pitloom import __main__
from pitloom.assemble import enrich_model
from pitloom.assemble.spdx3.document import build_enrichment_fragment
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.enrich.readme import ReadmeEnricher
from tests._assembling import build_model
from tests._author_routes import CREATED
from tests.extract.ai_model.gguf_builders import STRING, UINT32, gguf_file, kv, string

pytestmark = pytest.mark.platform

_FT = "derivation: finetune"


def _model(
    tmp_path: Path,
    file_base: str | list[str] | None,
    card_base: str | None,
    relation: str = "base_model_relation: finetune\n",
) -> Path:
    """A GGUF file naming *file_base* (each at its Hub page) as its base
    models, or none, beside a card stating *relation* (a fine-tune) of
    *card_base*, or of none."""
    pytest.importorskip("gguf")
    pairs = []
    if file_base is not None:
        bases = [file_base] if isinstance(file_base, str) else file_base
        pairs = [
            kv(b"general.base_model.count", UINT32, len(bases).to_bytes(4, "little"))
        ] + [
            kv(
                f"general.base_model.{i}.repo_url".encode(),
                STRING,
                string(f"https://huggingface.co/{base}"),
            )
            for i, base in enumerate(bases)
        ]
    model = tmp_path / "m.gguf"
    model.write_bytes(gguf_file(0, len(pairs), b"".join(pairs)))
    stated = "" if card_base is None else f"base_model: {card_base}\n"
    (tmp_path / "README.md").write_text(
        f"---\n{stated}{relation}---\n", encoding="utf-8"
    )
    return model


def _related(out: Path) -> list[tuple[str, str | None]]:
    """The base model and comment of each ``descendantOf`` of the SBOM or
    fragment *out*."""
    graph = json.loads(out.read_text(encoding="utf-8"))["@graph"]
    names = {e["spdxId"]: e.get("name") for e in graph if "spdxId" in e}
    return [
        (names.get(e["to"][0], e["to"][0]), e.get("comment"))
        for e in graph
        if e.get("relationshipType") == "descendantOf"
    ]


def _run(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, *argv: str
) -> list[tuple[str, str | None]]:
    """Run ``loom *argv -o <file>``: its ``descendantOf`` edges, by base
    model. Nothing is said of what a fragment cannot carry."""
    out = Path(argv[1]).with_name("out.json")
    caplog.clear()
    monkeypatch.setattr(sys, "argv", ["loom", *argv, "-o", str(out)])
    with caplog.at_level(logging.INFO, logger="pitloom"):
        assert __main__.main() == 0
    codes = [getattr(r, "pitloom_code", None) or "" for r in caplog.records]
    assert not [code for code in codes if code.startswith("field-not-recordable/")]
    return sorted(_related(out), key=lambda edge: edge[0])


@pytest.mark.parametrize(
    ("file_base", "card_base", "enriched", "fragment"),
    [
        ("org/base", None, [("org/base", _FT)], [("org/base", _FT)]),
        (
            ["org/base", "org/other"],
            "org/base",
            [("org/base", _FT), ("org/other", None)],
            [("org/base", _FT)],
        ),
        (
            ["org/base", "org/other"],
            None,
            [("org/base", _FT), ("org/other", _FT)],
            [("org/base", _FT), ("org/other", _FT)],
        ),
        (None, None, [], []),
        ("org/base", "org/base", [("org/base", _FT)], [("org/base", _FT)]),
        (
            "org/base",
            "https://huggingface.co/org/base",
            [("org/base", _FT)],
            [("org/base", _FT)],
        ),
        (None, "org/base", [("org/base", _FT)], [("org/base", _FT)]),
        (
            "org/base",
            "org/other",
            [("org/base", None), ("org/other", _FT)],
            [("org/other", _FT)],
        ),
        ("m", None, [], []),
        ("m", "org/other", [("org/other", _FT)], [("org/other", _FT)]),
        ("org/base", "m", [("org/base", _FT)], [("org/base", _FT)]),
    ],
    ids=[
        "file-names-it",
        "card-names-one-of-two",
        "file-names-two",
        "none-names-one",
        "both-name-it",
        "both-in-the-same-spelling",
        "card-names-it",
        "each-one",
        "self",
        "self-and-card",
        "card-names-itself",
    ],
)
# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def test_a_fragment_restates_the_relationship_it_learned_of(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    file_base: str | list[str] | None,
    card_base: str | None,
    enriched: list[tuple[str, str | None]],
    fragment: list[tuple[str, str | None]],
) -> None:
    """The SBOM made with enrichment and a fragment write the card's
    relation on the same relationships; a base model only the file names
    has none when the card names one, so the fragment has nothing of it."""
    model = str(_model(tmp_path, file_base, card_base))
    assert _run(monkeypatch, caplog, "model", model, "--enrich") == enriched
    assert _run(monkeypatch, caplog, "enrich", model) == fragment


def test_no_relation_read_restates_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """A card stating no relation leaves the base's edge as it is."""
    model = str(_model(tmp_path, "org/base", None, relation="license: mit\n"))
    assert not _run(monkeypatch, caplog, "enrich", model)


def test_the_library_restates_it_too(tmp_path: Path) -> None:
    """``enrich_model()`` makes the same fragment."""
    model = _model(tmp_path, "org/base", "org/base")
    out = tmp_path / "fragment.json"
    enrich_model(model, output_path=out)
    assert _related(out) == [("org/base", _FT)]


def test_a_base_model_no_link_names_is_restated_alike(tmp_path: Path) -> None:
    """The fragment's package of a base model known by its name alone says
    what the base document's does, under an id of the fragment's."""
    _model(tmp_path, None, None)
    model = AiModelMetadata(name="m", base_models=["My Base 7B"])
    result = ReadmeEnricher().enrich(model, model_dir=tmp_path)
    stubs = []
    for text in (
        build_model(model, CREATED).to_json(),
        build_enrichment_fragment(model, [result], CREATED).to_json(),
    ):
        (stub,) = [
            e for e in json.loads(text)["@graph"] if e.get("name") == "My Base 7B"
        ]
        stubs.append(
            (stub.pop("spdxId").split("#")[0], stub["comment"], stub.get("externalRef"))
        )
    assert stubs[0][1:] == stubs[1][1:] and stubs[0][0] != stubs[1][0]
