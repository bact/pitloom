# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The licences of a model: those that it states itself (its file's metadata,
or its card), and those of the licence files of its folder or, for a Hugging
Face Hub model, of its repository.

- One licence stated, or none: the rules of a project's licence
  (:func:`~pitloom.extract._license_root.read_root_licences`).
- Several stated, by a list that does not say how they combine or by a card
  that differs from the model file: each is declared and none concluded. So is
  the licence of a file that agrees with none of them, said in one
  ``WARNING:``.

See also: :mod:`pitloom.extract._model_licence_files` (which files are read),
:mod:`pitloom.assemble.spdx3._ai_licence` (the elements of these licences).
"""

from __future__ import annotations

from dataclasses import replace
from typing import Final

from pitloom.assemble.spdx3._license_package_claims import (
    licence_claim_value,
    stated_licences,
)
from pitloom.core import claim as cm
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.claim_entry import claims_entry
from pitloom.core.invocation import called_by_script
from pitloom.core.licence_claims import licence_claims
from pitloom.core.project import ProjectMetadata
from pitloom.core.stated_licence import LicenceFilesRead
from pitloom.extract._license_conclude import DEFAULT_CONVENTION, Convention
from pitloom.extract._license_root import (
    DECLARED_KEY,
    RootLicence,
    RootLicences,
    read_root_licences,
)
from pitloom.extract._license_root_file_conflict import say_differing_file
from pitloom.extract._license_root_files import (
    NOTHING_HELD,
    outcome_of,
    say_files,
    say_passed_over,
)
from pitloom.extract._license_root_outcomes import licence_outcomes
from pitloom.extract._license_root_read import RootRead, read_alone
from pitloom.extract._model_licence_conflict import (
    differing_licences,
    model_licence_record,
    names_no_licence_value,
    stated_read,
)

__all__ = ["model_licences", "own_licences"]

#: The part of ``extra_data`` that holds a card's ``other``, as written.
LICENSE_RAW_KEY: Final = "hf.license_raw"


def _further(model: AiModelMetadata) -> tuple[str, ...]:
    """The licences the source of the *model*'s own lists after the first."""
    return model.further_licenses.texts if model.further_licenses else ()


def _own_claims(model: AiModelMetadata) -> list[tuple[str, cm.Claim]]:
    """The licences the source of the *model*'s own licence states, each with
    the claim of that source."""
    if not model.license:
        return []
    given = model.provenance.get(cm.LICENSE_FIELD, "")
    claim = licence_claims(given, cm.LICENSE_FIELD)[0]
    return [(text, claim) for text in (model.license, *_further(model))]


def own_licences(model: AiModelMetadata) -> RootLicences:
    """The licences *model* states itself, with those of a card that differs:
    each declared, none concluded, and the conflict record of the two."""
    stated = stated_licences(
        model.provenance,
        model.license,
        model.further_licenses,
        model.beside_licences,
    )
    return RootLicences(stated, record=model_licence_record(model, _own_claims(model)))


def _placeholder(model: AiModelMetadata) -> tuple[str, cm.Claim] | None:
    """What the source of the *model*'s own licence states that names no
    licence (``other``), with its claim: its one licence, or the value that a
    Hub card's reader keeps as a property alone."""
    if (model.license or "").strip():
        text, claim = _own_claims(model)[0]
        return (text, claim) if names_no_licence_value(text) else None
    raw = model.extra_data.get(LICENSE_RAW_KEY)
    entry = model.provenance.get(f"extra_data.{LICENSE_RAW_KEY}", "")
    if not (raw and entry):
        return None
    claim = licence_claims(entry, cm.LICENSE_FIELD)[0]
    return raw, replace(claim, field=cm.LICENSE_FIELD)


def _from_one(
    model: AiModelMetadata, files: LicenceFilesRead, convention: Convention
) -> RootLicences:
    """The licences of a *model* that states one licence at most, and of its
    *files*, by the rules of a project's. A placeholder (``other``) gives way
    to what the files declare, and is said and recorded as passed over."""
    value = model.license if (model.license or "").strip() else None
    placeholder = _placeholder(model) if files.stated else None
    if placeholder is None:
        return _by_the_rules(model, value, files, convention)
    found = _by_the_rules(model, None, files, convention)
    if not found.declared:
        return _by_the_rules(model, value, files, convention)
    passed = [stated_read(*placeholder)]
    instead = licence_claim_value(found.declared[0].value) or ""
    say_passed_over(passed, instead, model.resolve_name()[0])
    outcomes = licence_outcomes(passed, (), NOTHING_HELD, None)
    return found._replace(outcomes=(*outcomes, *found.outcomes))


def _by_the_rules(
    model: AiModelMetadata,
    value: str | None,
    files: LicenceFilesRead,
    convention: Convention,
) -> RootLicences:
    """:func:`~pitloom.extract._license_root.read_root_licences` of *model*,
    which states the licence *value*, and of its *files*."""
    entry = {}
    if value is not None:
        given = model.provenance.get(cm.LICENSE_FIELD, "")
        claims = licence_claims(given, cm.LICENSE_FIELD)
        entry = {DECLARED_KEY: given or claims_entry(held=claims)}
    return read_root_licences(
        ProjectMetadata(
            name=model.resolve_name()[0],
            license_name=value,
            stated_licences=files.stated,
            provenance=entry,
            licence_files_tried=files.tried,
        ),
        convention,
    )


def _beside_several(model: AiModelMetadata, files: LicenceFilesRead) -> RootLicences:
    """The licences of a *model* that states several, and those of its
    *files* that agree with none of them."""
    own = own_licences(model)
    reads = [r for one in files.stated if (r := read_alone(one, beside_stated=True))]
    texts = [one.value for one in own.declared]
    stated = [r for r in reads if r.declares]
    differing = differing_licences(texts, [r.licence.value for r in stated])
    apart: dict[str, RootRead] = {}
    for read in stated:
        if read.licence.value in differing:
            apart.setdefault(read.licence.value, read)
    claims = _own_claims(model)
    mine = [stated_read(text, claim) for text, claim in claims]
    held = outcome_of(texts, None, mine)
    say_files(reads, held)
    if apart:
        found = list(apart.values())
        name = model.resolve_name()[0]
        say_differing_file([*mine, *found], (), name, (), lambda _: True)
        own = own._replace(
            declared=(*own.declared, *(read.licence for read in found)),
            record=model_licence_record(model, claims, found),
        )
    return own._replace(outcomes=licence_outcomes((), reads, held, files.tried))


def _of_revision(found: RootLicences, files: LicenceFilesRead) -> RootLicences:
    """*found*, the claim of each licence declared by one of *files* with the
    rule that chose the revision they are of, if one did."""
    if files.rule is None:
        return found
    sources = {one.source for one in files.stated}

    def marked(one: RootLicence) -> RootLicence:
        claims = licence_claims(one.entry, cm.LICENSE_FIELD)
        if claims[0].source not in sources:
            return one
        claim = replace(claims[0], rule=files.rule)
        return one._replace(entry=claims_entry(claim, *claims[1:]))

    return found._replace(declared=tuple(map(marked, found.declared)))


def model_licences(
    model: AiModelMetadata, convention: Convention = DEFAULT_CONVENTION
) -> RootLicences:
    """The licences of *model*: each declared, and the one concluded, by
    *convention* (``license-variant``) where its variant is not stated."""
    files = model.licence_files or LicenceFilesRead()
    entry = model.provenance.get(cm.LICENSE_FIELD, "")
    if model.license and not (entry.strip() or called_by_script()):
        # no source and no script to name: declared with no claim
        texts = (model.license, *_further(model))
        return RootLicences(tuple(RootLicence(text, "") for text in texts))
    if model.further_licenses or model.beside_licences:
        return _of_revision(_beside_several(model, files), files)
    return _of_revision(_from_one(model, files, convention), files)
