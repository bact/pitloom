# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The typed claims of the Hugging Face Hub route, and the entry of each.

A value of a Hub model or dataset comes from one of three sources, each
with its own label and kind: the Hub's API answer (:func:`api_claim`,
:func:`tag_claim`; ``registry``), the repository's card
(:func:`card_claim`; ``README.md``, ``card``) or one of its JSON files
(:func:`file_claim`; ``repository``). A card or a file is held by its
repository, named by its page URL (the claim's container); the API answer
has no container. A location is a JSON Pointer from the root of the answer,
of the card's front matter or of the file.

A card or a file read at the default branch, because the Hub stated no
commit, says so (``Rule: default-branch``, :attr:`HubRepo.unpinned`); read
at the commit the Hub states, it says nothing of the revision: the
commit's own claim does.

:func:`hub_entry` writes a claim as its entry in the claim form;
:func:`todays_entry` writes an entry no claim of a registered word can
state yet in today's form.

See also: :mod:`pitloom.extract.remote._hub_part_claims` (the parts of
``extra_data`` and ``extra_lists``), :mod:`pitloom.core.legacy_entry` (the
printer) and :mod:`pitloom.extract.remote.huggingface_field` (the writers).
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Final, NamedTuple

from pitloom.core import claim as cm
from pitloom.core.invocation import TARGET_ARGUMENT, invocation_claim
from pitloom.core.legacy_entry import claim_entry
from pitloom.core.provenance import provenance_segment, provenance_source

__all__ = [
    "CARD_FILE",
    "CONFIG_FILE",
    "GENERATION_CONFIG_FILE",
    "HUB_API",
    "TOKENIZER_CONFIG_FILE",
    "HubRepo",
    "api_claim",
    "card_claim",
    "file_claim",
    "hub_entry",
    "name_claim",
    "name_entry",
    "owner_claim",
    "tag_claim",
    "todays_entry",
]

#: The one label of every Hub entry in today's form.
_TODAYS_LABEL: Final = "Hugging Face Hub"
#: The label of the Hub's API answer (``model_info()``, ``dataset_info()``).
HUB_API: Final = "Hugging Face Hub API"
#: The card of a repository.
CARD_FILE: Final = "README.md"
#: The JSON files of a model repository that are read.
CONFIG_FILE: Final = "config.json"
GENERATION_CONFIG_FILE: Final = "generation_config.json"
TOKENIZER_CONFIG_FILE: Final = "tokenizer_config.json"


class HubRepo(NamedTuple):
    """The repository a card or a file was read from."""

    #: Its page URL, the container of a claim of its card or files.
    url: str
    #: Whether its files were read at the default branch: the Hub stated
    #: no commit to read them at.
    unpinned: bool = False

    @property
    def rule(self) -> str | None:
        """The rule of a claim of a file read from it: ``default-branch``
        when *unpinned*, else none (the commit's own claim says it)."""
        if self.unpinned:
            return cm.RULE_DEFAULT_BRANCH
        return None


def api_claim(
    field: str,
    pointer: str,
    asserter: cm.Asserter,
    *,
    rule: str | None = None,
) -> cm.Claim:
    """The claim that the Hub's API answer states *field* at *pointer*:
    *asserter* (``originator`` for the commit, which the repository's owner
    made; ``other-party`` for the Hub's own record), ``declared``, read.
    *rule*: how the revision was selected (``default-branch``: no revision
    is ever asked for)."""
    return cm.Claim(
        field=field,
        source=cm.SourceRef(label=HUB_API, kind=cm.KIND_REGISTRY, location=pointer),
        asserter=asserter,
        basis=cm.DECLARED,
        rule=rule,
    )


def owner_claim(field: str) -> cm.Claim:
    """The claim of a repository's owner written as *field*: the Hub's own
    record of who owns the repository, ``#/author`` of its API answer."""
    return api_claim(field, "#/author", cm.OTHER_PARTY)


def tag_claim(field: str, pointer: str, *, note: str | None = None) -> cm.Claim:
    """The claim that *field* is the rest of a tag the Hub adds to its API
    answer (``doi:``, ``arxiv:``, ``dataset:``, ``base_model:<relation>:``),
    at *pointer*: another party's, ``detected`` (the Hub computed the tag),
    ``parsed`` by ``tag-prefix``. *note*: the prefix selected, where
    *pointer* is the whole list."""
    return cm.Claim(
        field=field,
        source=cm.SourceRef(label=HUB_API, kind=cm.KIND_REGISTRY, location=pointer),
        asserter=cm.OTHER_PARTY,
        method=cm.PARSED,
        technique=cm.TECHNIQUE_TAG_PREFIX,
        basis=cm.DETECTED,
        note=note,
    )


# One keyword per facet a card's claim may add.
# pylint: disable-next=too-many-arguments
def card_claim(
    field: str,
    pointer: str | tuple[str, ...] | None,
    repo: HubRepo,
    *,
    parsed: str | None = None,
    cut: bool = False,
    note: str | None = None,
) -> cm.Claim:
    """The claim that the card of *repo* states *field* at *pointer* of its
    front matter (several keys: one value from them; ``None``: the card's
    body, which has no address): the originator's, ``declared``, read, or
    ``parsed`` by the technique *parsed* (``first-paragraph``: a paragraph
    picked out of the body; ``url-path``: an id out of a page URL), *cut*
    when only its start is kept. *note*: what of the location was taken."""
    method: cm.MethodClass | None = None
    if parsed is not None:
        method = cm.PARSED
    change: cm.ChangeSteps | None = None
    if cut:
        change = cm.ChangeSteps(kinds=(cm.CHANGE_CUT,))
    return cm.Claim(
        field=field,
        source=cm.SourceRef(
            label=CARD_FILE,
            kind=cm.KIND_CARD,
            location=pointer,
            container=repo.url,
        ),
        asserter=cm.ORIGINATOR,
        method=method,
        technique=parsed,
        basis=cm.DECLARED,
        change=change,
        rule=repo.rule,
        note=note,
    )


def file_claim(field: str, file: str, pointer: str, repo: HubRepo) -> cm.Claim:
    """The claim that the JSON *file* of *repo* states *field* at
    *pointer*: the originator's, ``declared``, read."""
    return cm.Claim(
        field=field,
        source=cm.SourceRef(
            label=file,
            kind=cm.KIND_REPOSITORY,
            location=pointer,
            container=repo.url,
        ),
        asserter=cm.ORIGINATOR,
        basis=cm.DECLARED,
        rule=repo.rule,
    )


def hub_entry(claim: cm.Claim) -> cm.ClaimText:
    """*claim* as its entry in the claim form.

    Raises:
        pitloom.core.internal_error.InternalError: As
            :func:`pitloom.core.legacy_entry.claim_entry`.
    """
    return claim_entry(claim)


def todays_entry(where: str) -> str:
    """The entry in today's form of a value read from the Hub at *where*
    (``Source: Hugging Face Hub | Field: <where>``), for a value whose claim
    needs a word the claim model does not register yet."""
    return provenance_segment(provenance_source(_TODAYS_LABEL), "Field", where)


def name_claim(model_id: str, hub_info: Mapping[str, Any]) -> cm.Claim | None:
    """The claim of a model's name *model_id*: the Hub's own spelling when
    its API answer names the repository so (``#/id``); ``None`` for the
    target as the user gave it (the Hub did not answer, or answered with
    another id for a model it has moved)."""
    if hub_info.get("id") != model_id:
        return None
    return api_claim("name", "#/id", cm.OTHER_PARTY)


def name_entry(model_id: str, hub_info: Mapping[str, Any]) -> cm.ClaimText:
    """The entry of a model's name *model_id*: the claim of
    :func:`name_claim` when the Hub's answer states that id; else, the name
    being the id the user gave (the Hub did not answer, or answered for a
    model it has moved), the claim of that input
    (:func:`~pitloom.core.invocation.invocation_claim`, the command's
    ``target``)."""
    named = name_claim(model_id, hub_info)
    if named is None:
        named = invocation_claim("name", TARGET_ARGUMENT)
    return hub_entry(named)
