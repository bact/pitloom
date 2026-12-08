# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The typed claims of the Hugging Face Hub route, and today's entry of each.

A value of a Hub model or dataset comes from one of three sources, each
with its own label and kind: the Hub's API answer (:func:`api_claim`,
:func:`tag_claim`; ``registry``), the repository's card
(:func:`card_claim`; ``README.md``, ``card``) or one of its JSON files
(:func:`file_claim`; ``repository``). A card or a file is held by its
repository, named by its page URL (the claim's container); the API answer
has no container. A location is a JSON Pointer from the root of the answer,
of the card's front matter or of the file.

:func:`hub_entry` prints a claim as today's entry, which names every source
``Hugging Face Hub`` and says where in its own words (``model_info sha``,
``config.json (model_type)``); :func:`owner_entry` is the one entry with
a ``Method``; :func:`joint_entry` prints the one entry of
a table whose parts have their own claims.

See also: :mod:`pitloom.extract.remote._hub_part_claims` (the parts of
``extra_data`` and ``extra_lists``), :mod:`pitloom.core.legacy_entry` (the
printer) and :mod:`pitloom.extract.remote.huggingface_field` (the writers).
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Final

from pitloom.core import claim as cm
from pitloom.core.internal_error import InternalError
from pitloom.core.legacy_entry import LegacyForm, LegacySource, legacy_claim_entry
from pitloom.core.model_originators import REPOSITORY_OWNER_METHOD

__all__ = [
    "CARD_FILE",
    "CONFIG_FILE",
    "GENERATION_CONFIG_FILE",
    "HUB_API",
    "HUB_LABEL",
    "TARGET_LABEL",
    "TOKENIZER_CONFIG_FILE",
    "api_claim",
    "card_claim",
    "file_claim",
    "hub_entry",
    "joint_entry",
    "name_claim",
    "owner_entry",
    "tag_claim",
]

#: The one ``Source`` label of today's entries of this route.
HUB_LABEL: Final = "Hugging Face Hub"
#: The label of the Hub's API answer (``model_info()``, ``dataset_info()``).
HUB_API: Final = "Hugging Face Hub API"
#: The card of a repository.
CARD_FILE: Final = "README.md"
#: The JSON files of a model repository that are read.
CONFIG_FILE: Final = "config.json"
GENERATION_CONFIG_FILE: Final = "generation_config.json"
TOKENIZER_CONFIG_FILE: Final = "tokenizer_config.json"
#: The label of a model id that is the target as given, not the Hub's.
TARGET_LABEL: Final = "target as given"

_OLD_SOURCE: Final = LegacySource(HUB_LABEL)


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


def tag_claim(field: str, pointer: str, *, note: str | None = None) -> cm.Claim:
    """The claim that *field* is the rest of a tag the Hub adds to its API
    answer (``doi:``, ``arxiv:``, ``dataset:``, ``base_model:<relation>:``),
    at *pointer*: another party's, ``detected`` (the Hub computed the tag),
    ``parsed``. *note*: the prefix selected, where *pointer* is the whole
    list."""
    return cm.Claim(
        field=field,
        source=cm.SourceRef(label=HUB_API, kind=cm.KIND_REGISTRY, location=pointer),
        asserter=cm.OTHER_PARTY,
        method=cm.PARSED,
        basis=cm.DETECTED,
        note=note,
    )


def card_claim(
    field: str,
    pointer: str | None,
    repository: str,
    *,
    parsed: bool = False,
    note: str | None = None,
) -> cm.Claim:
    """The claim that the card of *repository* (its page URL) states
    *field* at *pointer* of its front matter (``None``: the card's body,
    which has no address): the originator's, ``declared``, read, or
    ``parsed`` when *parsed* (a paragraph picked out of the body). *note*:
    what of the location was taken."""
    method: cm.MethodClass | None = None
    if parsed:
        method = cm.PARSED
    return cm.Claim(
        field=field,
        source=cm.SourceRef(
            label=CARD_FILE,
            kind=cm.KIND_CARD,
            location=pointer,
            container=repository,
        ),
        asserter=cm.ORIGINATOR,
        method=method,
        basis=cm.DECLARED,
        note=note,
    )


def file_claim(field: str, file: str, pointer: str, repository: str) -> cm.Claim:
    """The claim that the JSON *file* of *repository* (its page URL) states
    *field* at *pointer*: the originator's, ``declared``, read."""
    return cm.Claim(
        field=field,
        source=cm.SourceRef(
            label=file,
            kind=cm.KIND_REPOSITORY,
            location=pointer,
            container=repository,
        ),
        asserter=cm.ORIGINATOR,
        basis=cm.DECLARED,
    )


def name_claim(field: str, named_by_hub: bool) -> cm.Claim:
    """The claim of a model's id written as *field*: the Hub's own spelling
    (its API answer's ``id``; *named_by_hub*), else the target as the user
    gave it (the Hub did not answer, or answered with another id for a
    model it has moved)."""
    if named_by_hub:
        return api_claim(field, "#/id", cm.OTHER_PARTY)
    return cm.Claim(
        field=field,
        source=cm.SourceRef(label=TARGET_LABEL, kind=cm.KIND_CONFIG),
        asserter=cm.SBOM_AUTHOR,
        basis=cm.DECLARED,
    )


def hub_entry(claim: cm.Claim, field: str) -> str:
    """*claim* as today's entry: ``Source: Hugging Face Hub | Field:
    <field>``.

    Raises:
        pitloom.core.internal_error.InternalError: As
            :func:`pitloom.core.legacy_entry.legacy_claim_entry`.
    """
    return legacy_claim_entry(claim, LegacyForm(field=field, source=_OLD_SOURCE))


def owner_entry(field: str, where: str) -> str:
    """Today's entry of a repository's owner written as *field* (the Hub's
    own record of who owns the repository, ``#/author`` of its API answer):
    ``Source: Hugging Face Hub | Field: <where> | Method: repository_owner``,
    the claim checked against that word's legacy row.

    Raises:
        pitloom.core.internal_error.InternalError: As :func:`hub_entry`.
    """
    claim = api_claim(field, "#/author", cm.OTHER_PARTY)
    form = LegacyForm(method=REPOSITORY_OWNER_METHOD, field=where, source=_OLD_SOURCE)
    return legacy_claim_entry(claim, form)


def joint_entry(parts: Sequence[cm.Claim], field: str) -> str:
    """Today's one entry of a table whose *parts* (at least one) each have
    a claim: every part prints the same text, as today's entry names the
    one label and the joint *field*.

    Raises:
        pitloom.core.internal_error.InternalError: As :func:`hub_entry`,
            for any part; *parts* is empty (a table with no part has no
            entry, and a caller writes none).
    """
    entries = [hub_entry(part, field) for part in parts]
    if not entries:
        raise InternalError(f"joint_entry: no part given for {field!r}")
    return entries[0]
