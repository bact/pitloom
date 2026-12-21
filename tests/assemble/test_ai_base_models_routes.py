# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""One statement set of base models, the same SBOM lineage on every route:
a GGUF header, a local card (``loom model --enrich``), an enrichment
fragment (``loom model``, ``loom enrich``, ``loom merge``), a Hugging Face
card (mocked), a library caller's ``AiModelMetadata`` and the Model
Provenance Kit's declared texts. Each compares the base model packages
(name, locators, version), the ``descendantOf`` edges and their comments,
the coded lines and the spelling lines' text, against one expectation; a
route that differs does so by a documented rule, named in its case.

See also: :mod:`tests.assemble.test_ai_base_models_several` (the drawing)
and :mod:`tests.enrich.test_readme_base_models` (what a card adds).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
import logging
import re
import struct
import sys
from collections import Counter
from pathlib import Path
from typing import Any, NamedTuple

import pytest

from pitloom import __main__
from pitloom.assemble import generate_model_sbom
from pitloom.assemble.spdx3._document_model import build_model
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.base_model_display import statement_key
from pitloom.enrich.provenance_kit._kit_bases import declared_statements
from pitloom.enrich.readme import ReadmeEnricher
from pitloom.extract.ai_model.gguf import read_gguf
from pitloom.extract.remote.huggingface import read_huggingface
from tests._author_routes import CREATED, isolate
from tests.extract.ai_model.gguf_builders import UINT32, gguf_file, kv
from tests.extract.ai_model.gguf_builders import text_kv as _text
from tests.extract.remote.hf_patches._hf_patches_base import _patch_hf_calls

pytestmark = pytest.mark.platform  # files written, read and merged

_OWN = "acme/model"
_HUB = "https://huggingface.co"
_OWN_BASE = "model-field-invalid/own-base"
_SPELLING = "model-field-conflict/base-model-spelling"
_DOT = "model-field-invalid/base-dot-segment"
_FRAGMENT = "field-not-recordable/fragment-base-model"
_CAP = "over-cap"
_CODES = (_OWN_BASE, _SPELLING, _DOT, _FRAGMENT)

#: A base model package: its name, locators and version.
Stub = tuple[str, tuple[str, ...], str | None]


class Case(NamedTuple):
    """A statement set: the GGUF header's entries and the card's list; the
    packages, the coded lines and the spelling lines (each with no file
    named) every route gives; and where the fragment or the library route
    differs, what it gives instead."""

    entries: list[dict[str, str]]
    card: list[str] | None
    stubs: list[Stub]
    codes: dict[str, int]
    spelt: tuple[str, ...] = ()
    frag: tuple[list[Stub], dict[str, int], tuple[str, ...]] | None = None
    lib: tuple[list[Stub], dict[str, int], tuple[str, ...]] | None = None


def _hub(name: str) -> tuple[str, ...]:
    return (f"{_HUB}/{name}",)


_HUNDRED = [f"org/m{i}" for i in range(101)]
_ONE = "spelt another way; one package and one descendantOf kept"
_MISTRAL = f"{_HUB}/mistralai/Mistral-7B-v0.1"
_MISTRAL_SHARED = (
    "base model Mistral names each of Mistral (version v0.1), Mistral "
    "(version v0.2); no package of its own"
)

CASES: dict[str, Case] = {
    # A Hub URL in the header, its id in another case and a new id in the card.
    "url-and-id": Case(
        [{"repo_url": f"{_HUB}/Org/A"}],
        ["Org/A", "org/b"],
        [("Org/A", _hub("Org/A"), None), ("org/b", _hub("org/b"), None)],
        {_SPELLING: 1},
        (f"base model {_HUB}/Org/A is Org/A {_ONE}",),
    ),
    # A display name of an organization and a card's text spelt alike: two
    # models (the display name meets the text only with no organization).
    "display-of-an-organization": Case(
        [{"name": "Plain", "organization": "X"}],
        ["Plain"],
        [("Plain", (), None), ("Plain", _hub("Plain"), None)],
        {},
    ),
    # The display name gguf-py writes for the card's id: one package, named
    # by the id, with its Hub link; a fragment cannot rename the base
    # document's package, and says so.
    "display-and-its-id": Case(
        [{"name": "Gpt2"}],
        ["gpt2"],
        [("gpt2", _hub("gpt2"), None)],
        {_SPELLING: 1},
        (f"base model Gpt2 is gpt2 {_ONE}",),
        frag=(
            [("Gpt2", (), None)],
            {_SPELLING: 1, _FRAGMENT: 1},
            (f"base model gpt2 is Gpt2 {_ONE}",),
        ),
    ),
    # gguf-py's name for the id spelt GPT2, which the Hub takes as gpt2: one
    # package (J-M1).
    "display-of-the-id-in-another-case": Case(
        [{"name": "GPT2"}],
        ["gpt2"],
        [("gpt2", _hub("gpt2"), None)],
        {_SPELLING: 1},
        (f"base model GPT2 is gpt2 {_ONE}",),
        frag=(
            [("GPT2", (), None)],
            {_SPELLING: 1, _FRAGMENT: 1},
            (f"base model gpt2 is GPT2 {_ONE}",),
        ),
    ),
    # A card listing one id in two letter cases, and the two entries gguf-py
    # writes from them: one package.
    "organization-in-two-cases": Case(
        [
            {"name": "Phi 2", "organization": "Microsoft"},
            {"name": "PHI 2", "organization": "MICROSOFT"},
        ],
        ["microsoft/phi-2", "MICROSOFT/PHI-2"],
        [("MICROSOFT/PHI-2", _hub("MICROSOFT/PHI-2"), None)],
        {_SPELLING: 3},
        (
            f"base model PHI 2 is MICROSOFT/PHI-2 {_ONE}",
            f"base model Phi 2 is MICROSOFT/PHI-2 {_ONE}",
            f"base model microsoft/phi-2 is MICROSOFT/PHI-2 {_ONE}",
        ),
        frag=(
            [("PHI 2", (), None)],
            {_SPELLING: 3, _FRAGMENT: 1},
            (
                f"base model MICROSOFT/PHI-2 is PHI 2 {_ONE}",
                f"base model Phi 2 is PHI 2 {_ONE}",
                f"base model microsoft/phi-2 is PHI 2 {_ONE}",
            ),
        ),
    ),
    # A display name spelt as a card's id, not as gguf-py writes it: two
    # models.
    "display-spelt-as-the-id": Case(
        [{"name": "gpt2"}],
        ["gpt2"],
        [("gpt2", (), None), ("gpt2", _hub("gpt2"), None)],
        {},
    ),
    # A display name of no organization gguf-py writes for a one-part id:
    # one package; a fragment cannot add its Hub link, and says so.
    "display-and-its-one-part-id": Case(
        [{"name": "Plain"}],
        ["Plain"],
        [("Plain", _hub("Plain"), None)],
        {},
        frag=([("Plain", (), None)], {_FRAGMENT: 1}, ()),
    ),
    # Two releases: two packages; the card's name names both, adds none,
    # its locator kept on each (R-07).
    "two-versions-and-a-card": Case(
        [
            {"name": "Mistral", "version": "v0.1"},
            {"name": "Mistral", "version": "v0.2"},
        ],
        ["Mistral"],
        [("Mistral", _hub("Mistral"), "v0.1"), ("Mistral", _hub("Mistral"), "v0.2")],
        {_SPELLING: 1},
        (_MISTRAL_SHARED,),
        # A fragment cannot add the link to the base document's packages.
        frag=(
            [("Mistral", (), "v0.1"), ("Mistral", (), "v0.2")],
            {_SPELLING: 1, _FRAGMENT: 1},
            (_MISTRAL_SHARED,),
        ),
    ),
    # Hand-written display entries (R-07): a stated locator kept on both
    # releases its entry names.
    "two-versions-and-a-located-entry": Case(
        [
            {"name": "Mistral", "version": "v0.1"},
            {"name": "Mistral", "version": "v0.2"},
            {"name": "Mistral", "url": _MISTRAL},
        ],
        None,
        [("Mistral", (_MISTRAL,), "v0.1"), ("Mistral", (_MISTRAL,), "v0.2")],
        {_SPELLING: 1},
        (_MISTRAL_SHARED,),
    ),
    # An entry of no page naming two pages joins the first by sort order,
    # said.
    "entry-of-no-page-and-two-pages": Case(
        [
            {"name": "Llama", "url": f"{_HUB}/b/llama"},
            {"name": "Llama", "url": f"{_HUB}/a/llama"},
            {"name": "Llama"},
        ],
        None,
        [("Llama", _hub("a/llama"), None), ("Llama", _hub("b/llama"), None)],
        {_SPELLING: 1},
        (
            f"base model Llama names each of Llama at {_HUB}/a/llama, Llama at "
            f"{_HUB}/b/llama; joined to Llama at {_HUB}/a/llama, the first by "
            "sort order",
        ),
    ),
    # A display name spelt as a Hub id, no card: two packages; no display
    # name is read back into an id (R-07, R-04).
    "display-spelt-as-an-id-entry": Case(
        [{"name": "gpt2"}, {"repo_url": f"{_HUB}/gpt2"}],
        None,
        [("gpt2", (), None), ("gpt2", _hub("gpt2"), None)],
        {},
    ),
    "two-versions-of-a-url": Case(
        [
            {"repo_url": f"{_HUB}/org/a", "version": "1"},
            {"repo_url": f"{_HUB}/org/a", "version": "2"},
        ],
        None,
        [("org/a", _hub("org/a"), "1"), ("org/a", _hub("org/a"), "2")],
        {},
    ),
    # A version and an organization left out are unknown: one package.
    "detail-left-out": Case(
        [
            {"repo_url": _MISTRAL, "version": "v0.1", "organization": "Mistralai"},
            {"repo_url": f"{_MISTRAL}/"},
        ],
        None,
        [("mistralai/Mistral-7B-v0.1", (_MISTRAL,), "v0.1")],
        {_SPELLING: 1},
        (f"base model {_MISTRAL}/ is {_MISTRAL} {_ONE}",),
    ),
    "two-organizations": Case(
        [
            {"name": "Llama", "organization": "A"},
            {"name": "Llama", "organization": "B"},
        ],
        None,
        [("Llama", (), None), ("Llama", (), None)],
        {},
    ),
    # gguf-py's repo_url of a card's local path names no Hub model.
    "repo-url-of-a-path": Case(
        [{"repo_url": f"{_HUB}//data/models/my-model"}],
        None,
        [(f"{_HUB}//data/models/my-model", (), None)],
        {},
    ),
    # A card's local path and the entry gguf-py writes from it: one
    # package, named by the entry (R-03).
    "local-path-and-its-entry": Case(
        [{"name": "M"}],
        ["./m"],
        [("M", (), None)],
        {_SPELLING: 1},
        (f"base model ./m is M {_ONE}",),
    ),
    "absolute-path-and-its-entry": Case(
        [{"name": "Data/M", "organization": "", "repo_url": f"{_HUB}//data/m"}],
        ["/data/m"],
        [("Data/M", (), None)],
        {_SPELLING: 1},
        (f"base model /data/m is Data/M {_ONE}",),
    ),
    # Two paths gguf-py writes one entry from: neither joins it, said.
    "two-paths-of-one-entry": Case(
        [{"name": "M"}],
        ["./m", "../m"],
        [("../m", (), None), ("./m", (), None), ("M", (), None)],
        {_SPELLING: 2},
        (
            "base model ../m is a local path; gguf-py writes its GGUF entry "
            "from ./m too, so a base model of its own",
            "base model ./m is a local path; gguf-py writes its GGUF entry "
            "from ../m too, so a base model of its own",
        ),
    ),
    # A path whose entry is not the one gguf-py writes from it.
    "path-and-another-entry": Case(
        [{"name": "m"}],
        ["./m"],
        [("./m", (), None), ("m", (), None)],
        {_SPELLING: 1},
        (
            "base model ./m is a local path; no GGUF entry is the one gguf-py "
            "writes from it, so a base model of its own",
        ),
    ),
    "own-name": Case(
        [],
        [_OWN, "org/b"],
        [("org/b", _hub("org/b"), None)],
        {_OWN_BASE: 1},
    ),
    "spellings": Case(
        [],
        [f"{_HUB}/org/a", "org/a", "ORG/A"],
        [("org/a", _hub("org/a"), None)],
        {_SPELLING: 2},
        (
            f"base model ORG/A is org/a {_ONE}",
            f"base model {_HUB}/org/a is org/a {_ONE}",
        ),
    ),
    "dot-segment": Case(
        [],
        [f"{_HUB}/org/../x"],
        [(f"{_HUB}/org/../x", (), None)],
        {_DOT: 1},
    ),
    # Every reader keeps 100; a library caller's own list is not cut.
    "over-the-cap": Case(
        [],
        _HUNDRED,
        [(name, _hub(name), None) for name in _HUNDRED[:100]],
        {_CAP: 1},
        lib=([(name, _hub(name), None) for name in _HUNDRED], {}, ()),
    ),
}


def _gguf(folder: Path, entries: list[dict[str, str]]) -> None:
    pairs = [_text("general.name", _OWN), _text("general.architecture", "llama")]
    if entries:
        count = struct.pack("<I", len(entries))
        pairs.append(kv(b"general.base_model.count", UINT32, count))
    pairs += [
        _text(f"general.base_model.{i}.{key}", value)
        for i, entry in enumerate(entries)
        for key, value in entry.items()
    ]
    (folder / "m.gguf").write_bytes(gguf_file(0, len(pairs), b"".join(pairs)))


def _loom(monkeypatch: pytest.MonkeyPatch, *argv: str) -> None:
    monkeypatch.setattr(sys, "argv", ["loom", *argv])
    assert __main__.main() == 0


class _Route(NamedTuple):
    stubs: list[Stub]
    edges: list[tuple[str, str | None]]
    codes: dict[str, int]
    spelt: list[str]


def _spelt(record: logging.LogRecord) -> str:
    """The text of a spelling line with no model file and no source file
    named (each route names its own)."""
    text = record.getMessage().split(": ", maxsplit=1)[1]
    return re.sub(r" \(from [^()]*\)", "", text)


def _code(record: logging.LogRecord) -> str | None:
    """The code of *record* this module compares (an ``over-cap`` line by
    its family), else ``None``."""
    code = str(getattr(record, "pitloom_code", ""))
    if code.split("/", maxsplit=1)[0] == _CAP:
        return _CAP
    return code if code in _CODES else None


def _route(text: str, caplog: pytest.LogCaptureFixture) -> _Route:
    """The base model packages and edges of the SBOM *text*, sorted, and
    the coded lines said since the last call."""
    graph: list[dict[str, Any]] = json.loads(text)["@graph"]
    names = {e["spdxId"]: e.get("name") for e in graph if "spdxId" in e}
    stubs = sorted(
        (
            str(e["name"]),
            tuple(loc for r in e.get("externalRef", []) for loc in r["locator"]),
            e.get("software_packageVersion"),
        )
        for e in graph
        if e.get("type") == "ai_AIPackage" and e.get("name") != _OWN
    )
    edges = sorted(
        (str(names[target]), e.get("comment"))
        for e in graph
        if e.get("relationshipType") == "descendantOf"
        for target in e["to"]
    )
    codes = Counter(code for r in caplog.records if (code := _code(r)) is not None)
    spelt = sorted(_spelt(r) for r in caplog.records if _code(r) == _SPELLING)
    caplog.clear()
    return _Route(stubs, edges, dict(codes), spelt)


def _expected(
    stubs: list[Stub], codes: dict[str, int], spelt: tuple[str, ...] = ()
) -> _Route:
    edges: list[tuple[str, str | None]] = sorted((s[0], None) for s in stubs)
    return _Route(sorted(stubs), edges, codes, sorted(spelt))


def _declared(meta: AiModelMetadata, want: _Route) -> None:
    """The kit declares one statement per package, the one its name is
    drawn from."""
    named = sorted(statement_key(*s)[0] for s in declared_statements(meta))
    assert named == [name for name, _ in want.edges]


def _library(case: Case, folder: Path) -> AiModelMetadata:
    """A library caller's model of *case*: the card's list as given, else
    the GGUF file's and the card's as ``--enrich`` reads them."""
    if not case.entries:
        return AiModelMetadata(name=_OWN, base_models=list(case.card or []))
    meta = read_gguf(folder / "m.gguf")
    ReadmeEnricher().enrich(meta, model_dir=folder)
    return AiModelMetadata(
        name=_OWN,
        base_models=list(meta.base_models or []),
        base_model_details=dict(meta.base_model_details),
    )


@pytest.mark.parametrize("name", sorted(CASES))
def test_every_route_draws_one_statement_set_alike(
    name: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    case = CASES[name]
    want = _expected(case.stubs, case.codes, case.spelt)
    isolate(tmp_path, monkeypatch)
    _gguf(tmp_path, case.entries)
    if case.card is not None:
        front = "".join(f"  - {json.dumps(base)}\n" for base in case.card)
        (tmp_path / "README.md").write_text(f"---\nbase_model:\n{front}---\n", "utf-8")
    (tmp_path / "fr").mkdir()
    caplog.set_level(logging.INFO, logger="pitloom")
    caplog.clear()

    _loom(monkeypatch, "model", "m.gguf", "--enrich", "-o", "full.json")
    assert _route((tmp_path / "full.json").read_text("utf-8"), caplog) == want
    read = read_gguf(tmp_path / "m.gguf")
    ReadmeEnricher().enrich(read, model_dir=tmp_path)
    _declared(read, want)
    caplog.clear()

    _loom(monkeypatch, "model", "m.gguf", "-o", "fr/base.json")
    _loom(monkeypatch, "enrich", "m.gguf", "-o", "fr/frag.json")
    _loom(monkeypatch, "merge", "fr", "-o", "merged.json")
    merged = _route((tmp_path / "merged.json").read_text("utf-8"), caplog)
    assert merged == (want if case.frag is None else _expected(*case.frag))

    lib = _library(case, tmp_path)
    caplog.clear()
    lib_want = want if case.lib is None else _expected(*case.lib)
    assert _route(build_model(lib, CREATED).to_json(), caplog) == lib_want
    _declared(lib, lib_want)

    if case.entries or case.card is None:
        return  # the Hub states a card's list alone
    with _patch_hf_calls(card_data={"base_model": case.card}):
        hub = _route(generate_model_sbom(_OWN, creation_metadata=CREATED), caplog)
        _declared(read_huggingface(_OWN), want)
    assert hub == want
