# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The fold of a model's base models does not depend on the order they
are stated in: every permutation of a statement set draws the same
packages (names, locators, versions, originators, comments), the same
edges and the same lines, and the Model Provenance Kit counts and names
them alike.

See also: :mod:`tests.assemble.test_ai_base_models_several` (the fold's
cases) and :mod:`pitloom.core.base_model_display` (the rule).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import itertools
import logging
from typing import TYPE_CHECKING

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.base_model_display import BaseDetail
from pitloom.enrich.provenance_kit._kit_bases import declared_bases

from ._base_lineage import lineage, stub_packages

if TYPE_CHECKING:
    from pitloom.core.base_model_display import Statement

_LLAMA_2 = "https://huggingface.co/meta-llama/Llama-2-7b"
_META = "https://huggingface.co/meta/llama"
_HUB = "https://huggingface.co"
_ORG_B = ("org/b", ("https://huggingface.co/org/b",), "None")
_GPT2_PACKAGE = ("gpt2", ("https://huggingface.co/gpt2",), "None")
_GPT2: Statement = ("Gpt2", BaseDetail(True))

#: Statement sets, each folded in every order: the review's repros (a
#: detail-less bridge between two releases, card letter cases beside a
#: display name, a display name's url naming another model) and the
#: ordinary cases.
_SETS: dict[str, list[Statement]] = {
    "bridge": [
        ("Llama", BaseDetail(True, "v1", "Meta")),
        ("meta/llama", None),
        ("Llama", BaseDetail(True, "v2", "Meta")),
    ],
    "letter-cases": [_GPT2, ("gpt2", None), ("GPT2", None)],
    "card-cases": [("GPT2", None), ("Gpt2", None), _GPT2],
    "display-url": [
        ("Llama", BaseDetail(True, url=_LLAMA_2)),
        ("Llama", None),
        ("meta-llama/Llama-2-7b", None),
    ],
    "display-url-org": [
        ("Llama", BaseDetail(True, None, None, _META)),
        ("Llama", BaseDetail(True, None, "Meta", _META)),
        ("Llama", None),
    ],
    "partial-detail": [
        ("Llama", BaseDetail(True, "v1", "Meta")),
        ("Llama", BaseDetail(True, None, "Meta", _META)),
        ("gpt2", None),
    ],
    "two-pages": [
        ("Llama", BaseDetail(True, "v1", "Meta")),
        ("Llama", BaseDetail(True, None, "Meta", _META)),
        ("Llama", BaseDetail(True, None, "Meta", _LLAMA_2)),
    ],
    "case-only": [("Org/A", None), ("org/a", None)],
    "url-and-id": [
        ("https://huggingface.co/org/a", None),
        ("org/a", None),
        ("ORG/A", None),
        ("org/b", None),
    ],
    "releases-and-card": [
        ("Gpt2", BaseDetail(True, "v1")),
        ("Gpt2", BaseDetail(True, "v2")),
        ("gpt2", None),
        ("Gpt2", None),
    ],
    "credential-values": [
        ("https://e.org/m?token=a", None),
        ("https://e.org/m?token=b", None),
        ("https://e.org/m?model_key=c", None),
    ],
    "repeats": [("gpt2", None), ("gpt2", None), _GPT2, _GPT2, ("GPT2", None)],
    "unlinked": [
        ("https://huggingface.co//data/m", BaseDetail(False, repo=True)),
        ("Local", BaseDetail(True, repo=True)),
        ("org/x/../y", None),
        ("my model", None),
    ],
    # A statement of no page beside two pages (a tie, R-07); and one whose
    # own page names two releases (said as shared, no tie).
    "tie": [
        ("Llama", BaseDetail(True, url=f"{_HUB}/b/llama")),
        ("Llama", BaseDetail(True)),
        ("Llama", BaseDetail(True, url=f"{_HUB}/a/llama")),
    ],
    "tie-own-shared": [
        ("Llama", BaseDetail(True)),
        *(("Llama", BaseDetail(True, url=f"{_HUB}/{o}/llama")) for o in "abc"),
        *(("Llama", BaseDetail(True, v, url=f"{_HUB}/a/llama")) for v in ("v1", "v2")),
    ],
    # A shared locator no release takes, said with the one taken.
    "unkept": [
        ("Llama", BaseDetail(True, "v1", "Meta")),
        ("Llama", BaseDetail(True, None, "Meta", "https://e.org/other/llama")),
        ("meta/llama", None),
        ("Llama", BaseDetail(True, "v2", "Meta")),
    ],
    # Two local paths gguf-py writes one entry from: each said (R-03).
    "paths": [("./llama", None), ("Llama", BaseDetail(True)), ("../llama", None)],
    # One path in two spellings gguf-py writes two entries from (it does
    # not strip the text): one statement, whatever their order.
    "padded-path": [
        ("./Llama", BaseDetail(True)),
        ("./llama", None),
        (" ./llama", None),
    ],
    "padded-paths": [
        ("./llama ", None),
        ("Llama", BaseDetail(True)),
        ("./llama", None),
        ("~user/llama", None),
    ],
    # Two shared locators no release takes, said in an order of their own.
    "unkept-locators": [
        ("Llama", BaseDetail(True, "v1")),
        ("Llama", BaseDetail(True, "v2")),
        ("Llama", BaseDetail(True, url=f"{_HUB}/a/llama")),
        ("Llama", BaseDetail(True, url="https://e.org/b/llama")),
        ("Llama", BaseDetail(True, url="https://e.org/c/llama")),
    ],
}


def _drawn(statements: list[Statement]) -> tuple[object, ...]:
    """What the model drawing *statements* records, in an order of its
    own: packages, edges, the lines said (in order) and the kit's names."""
    model = AiModelMetadata(
        name="m",
        base_models=[text for text, _ in statements],
        base_model_details={
            i: detail for i, (_, detail) in enumerate(statements) if detail
        },
    )
    found, exporter = lineage(model)
    packages = sorted(
        (
            str(p.name),
            tuple(
                str(loc)
                for ref in p.externalRef
                if isinstance(ref, spdx3.ExternalRef)
                for loc in ref.locator
            ),
            str(p.software_packageVersion),
            len(p.originatedBy),
            str(p.comment),
        )
        for p in stub_packages(exporter)
    )
    return packages, sorted(map(str, found)), sorted(declared_bases(model))


@pytest.mark.parametrize("name", list(_SETS))
def test_every_order_of_a_statement_set_draws_alike(
    caplog: pytest.LogCaptureFixture, name: str
) -> None:
    caplog.set_level(logging.INFO, logger="pitloom")
    statements = _SETS[name]
    seen = set()
    for order in itertools.permutations(statements):
        caplog.clear()
        drawn = _drawn(list(order))
        lines = [r.getMessage() for r in caplog.records]
        seen.add(repr((drawn, lines)))
    assert len(seen) == 1, f"{name}: {len(seen)} outcomes"


@pytest.mark.parametrize(
    ("name", "packages"),
    [
        # The bridge names both releases: its locator kept on each (R-07).
        ("bridge", [("Llama", (f"{_HUB}/meta/llama",), v) for v in ("v1", "v2")]),
        ("letter-cases", [("GPT2", (f"{_HUB}/GPT2",), "None")]),
        ("card-cases", [("GPT2", (f"{_HUB}/GPT2",), "None")]),
        (
            "display-url",
            [
                ("Llama", (f"{_HUB}/Llama",), "None"),
                ("meta-llama/Llama-2-7b", (_LLAMA_2,), "None"),
            ],
        ),
        (
            "display-url-org",
            [("Llama", (f"{_HUB}/Llama",), "None"), ("Llama", (_META,), "None")],
        ),
        ("partial-detail", [("Llama", (_META,), "v1"), _GPT2_PACKAGE]),
        (
            "two-pages",
            [("Llama", (), "v1"), ("Llama", (_LLAMA_2,), "None")]
            + [("Llama", (_META,), "None")],
        ),
        ("url-and-id", [("org/a", (f"{_HUB}/org/a",), "None"), _ORG_B]),
        ("releases-and-card", [("Gpt2", (f"{_HUB}/Gpt2",), v) for v in ("v1", "v2")]),
    ],
)
def test_a_fold_keeps_releases_and_pages_apart(
    name: str, packages: list[tuple[str, tuple[str, ...], str]]
) -> None:
    """A detail-less statement never bridges two releases; one stating
    less joins the one stating more it names, unless two of another page
    would; a display name's url naming another model keeps it apart from a
    Hub id it is spelt as; letter cases of one id are one package, named
    by the least spelling; a stated URL is the locator kept, on each
    release a statement naming several names (owner ruling R-07)."""
    drawn = _drawn(_SETS[name])[0]
    assert isinstance(drawn, list)
    assert [p[:3] for p in drawn] == packages
