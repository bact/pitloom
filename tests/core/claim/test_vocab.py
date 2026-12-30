# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for the closed vocabularies of the claim model, in their two
modules: :mod:`pitloom.core.claim._vocab` and, for the outcome of a
source and the reasons, :mod:`pitloom.core.claim._vocab_outcome`.

See also: ``test_records.py``.
"""

from __future__ import annotations

import re
import typing

import pytest

import pitloom.core.claim as claim_pkg
from pitloom.core.claim import (
    _vocab,
    _vocab_outcome,
    kind_names,
    outcome_names,
    technique_names,
)
from pitloom.extract._license_conclude import (
    CONCLUSION_RULES as EXTRACT_CONCLUSION_RULES,
)

_KEBAB = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")

#: The licence words and the list split, final (owner, 2026-12-08 and
#: 2026-12-23).
_FINAL_WORDS = frozenset(
    {
        "several-texts",
        "partial-notice",
        "near-miss",
        "tie-unbroken",
        "no-match",
        "names-no-license",
        "not-comparable",
        "license-name",
        "split",
        "no-statement",
        "differs",
        "relation-unknown",
        "notice-not-agreed",
        "not-combined",
        "statement-blocks",
    }
)

#: The words of model provenance that are final (owner, 2026-12-17;
#: relation-implied 2026-12-20; the two comparisons 2026-12-21; the last
#: six 2026-12-23; no-reference 2026-12-30).
_FINAL_MODEL_WORDS = frozenset(
    {
        "companion-file",
        "weights-undecoded",
        "no-reader",
        "same-folder-grouping",
        "relation-implied",
        "weight-comparison",
        "architecture-comparison",
        "conventional-file-name",
        "inconclusive",
        "no-weight-signals",
        "no-reference",
        "reader-not-run",
        "tool-missing",
        "access-denied",
    }
)

#: Where each of these words lives: a vocabulary of
#: :data:`~pitloom.core.claim._vocab.VOCABULARIES`, or a registry slot that
#: is no closed vocabulary of this module.
_SLOTS: dict[str, frozenset[str]] = {
    "technique": frozenset(
        {
            _vocab.TECHNIQUE_LICENSE_NAME,
            _vocab.TECHNIQUE_LICENSE_TEXT,
            _vocab.TECHNIQUE_RELATION_IMPLIED,
            _vocab.TECHNIQUE_SAME_FOLDER_GROUPING,
            _vocab.TECHNIQUE_WEIGHT_COMPARISON,
            _vocab.TECHNIQUE_ARCHITECTURE_COMPARISON,
            _vocab.TECHNIQUE_CONVENTIONAL_FILE_NAME,
        }
    ),
    "field": frozenset({_vocab.LICENSE_FIELD}),
    "licence slot": frozenset(
        {_vocab.LICENSE_DECLARED_SLOT, _vocab.LICENSE_CONCLUDED_SLOT}
    ),
    "run record kind and schema": frozenset({_vocab.RUN_KIND, _vocab.RUN_SCHEMA}),
    "conflict record kind and schema": frozenset(
        {_vocab.CONFLICT_KIND, _vocab.CONFLICT_SCHEMA}
    ),
    "schema base": frozenset({_vocab.SCHEMA_BASE}),
}

#: Each vocabulary with its prefix of constant names and its Literal type
#: (``None`` where values are checked against the tuple, not typed).
_CONSTANTS: tuple[tuple[str, str, object], ...] = (
    ("asserter", "", _vocab.Asserter),
    ("basis", "", _vocab.Basis),
    ("method-class", "", _vocab.MethodClass),
    ("source-kind", "KIND_", _vocab.SourceKind),
    ("change-kind", "CHANGE_", _vocab.ChangeKind),
    ("value-strength", "STRENGTH_", _vocab.ValueStrength),
    ("candidate-status", "", _vocab.CandidateStatus),
    ("grade", "", _vocab.ConflictGrade),
    ("selection-rule", "RULE_", None),
    ("eligibility-rule", "ELIGIBILITY_", None),
    ("conclusion-rule", "CONCLUSION_", None),
    ("outcome", "OUTCOME_", _vocab_outcome.Outcome),
    ("reason", "REASON_", None),
    ("no-claim-reason", "NO_CLAIM_", None),
    ("no-conclusion-reason", "NO_CONCLUSION_", None),
    ("stand-in-technique", "", _vocab.StandInTechnique),
    ("basis-reserved", "", None),
)


#: The vocabulary names whose constants live in the second module.
_OUTCOME_MODULE = frozenset(
    {"outcome", "reason", "no-claim-reason", "no-conclusion-reason"}
)
_IMPORTED = frozenset({"Final", "Literal", "Mapping", "MappingProxyType"})


def _constant_name(prefix: str, value: str) -> str:
    return prefix + value.upper().replace("-", "_")


def _public(module: object) -> set[str]:
    """The names *module* defines or imports, less the typing helpers."""
    return {n for n in dir(module) if n[0].isupper()} - _IMPORTED


def test_the_two_modules_define_each_name_once() -> None:
    """A name of the second module seen in the first is the same object,
    imported for ``VOCABULARIES``, never a second
    definition; and the second module holds its four vocabularies whole."""
    shared = _public(_vocab) & _public(_vocab_outcome)
    assert {"REASONS", "OUTCOMES", "NO_CLAIM_REASONS"} <= shared
    for name in shared:
        assert getattr(_vocab, name) is getattr(_vocab_outcome, name)
    assert "Outcome" not in _public(_vocab)
    assert _vocab.VOCABULARIES["reason"] == (
        *_vocab_outcome.REASONS,
        _vocab_outcome.REASON_ENTRY_UNSUPPORTED,
    )
    assert _vocab.VOCABULARIES["outcome"] == _vocab_outcome.OUTCOMES


@pytest.mark.parametrize("name", sorted(_vocab.VOCABULARIES), ids=str)
def test_vocabulary_has_no_duplicate_and_is_kebab_case(name: str) -> None:
    values = _vocab.VOCABULARIES[name]
    assert values
    assert len(set(values)) == len(values)
    assert all(_KEBAB.fullmatch(v) for v in values), values


@pytest.mark.parametrize(
    ("name", "prefix", "literal"), _CONSTANTS, ids=[c[0] for c in _CONSTANTS]
)
def test_every_value_has_its_constant_and_literal(
    name: str, prefix: str, literal: object
) -> None:
    values = _vocab.VOCABULARIES[name]
    home = _vocab_outcome if name in _OUTCOME_MODULE else _vocab
    for value in values:
        assert getattr(home, _constant_name(prefix, value)) == value
    if literal is not None:
        assert typing.get_args(literal) == values


def test_every_vocabulary_has_a_constant_row() -> None:
    assert sorted(c[0] for c in _CONSTANTS) == sorted(_vocab.VOCABULARIES)


def test_every_string_constant_is_in_a_vocabulary_or_slot() -> None:
    known = {v for values in _vocab.VOCABULARIES.values() for v in values}
    known |= {v for slot in _SLOTS.values() for v in slot}
    strays = {
        name
        for module in (_vocab, _vocab_outcome)
        for name in dir(module)
        if name.isupper()
        if isinstance(getattr(module, name), str) and getattr(module, name) not in known
    }
    assert not strays
    assert "REASON_NO_READER" in dir(_vocab_outcome)  # the module is walked


def test_a_marker_of_the_claim_model_is_the_base_a_kind_and_a_version() -> None:
    assert _vocab.SCHEMA_BASE == "https://bact.github.io/pitloom/provenance/"
    assert _vocab.CONFLICT_SCHEMA == _vocab.SCHEMA_BASE + "conflict/1"
    assert claim_pkg.FIELDS_SCHEMA == _vocab.SCHEMA_BASE + "fields/1"


def test_no_word_is_provisional() -> None:
    """A release freezes every word it writes; a new one is listed here."""
    assert not _vocab.PROVISIONAL


def test_final_model_words_are_not_provisional() -> None:
    assert not _FINAL_MODEL_WORDS & _vocab.PROVISIONAL
    assert _vocab.KIND_COMPANION_FILE in _vocab.SOURCE_KINDS
    assert {"weights-undecoded", "no-reader"} <= set(_vocab.VOCABULARIES["reason"])
    assert _vocab.TECHNIQUE_SAME_FOLDER_GROUPING == "same-folder-grouping"


@pytest.mark.parametrize("value", sorted(_FINAL_WORDS | _FINAL_MODEL_WORDS), ids=str)
def test_final_word_has_exactly_one_home(value: str) -> None:
    homes = [n for n, values in _vocab.VOCABULARIES.items() if value in values]
    homes += [n for n, slot in _SLOTS.items() if value in slot]
    assert len(homes) == 1, homes


def test_license_name_change_is_an_existing_kind() -> None:
    assert _vocab.LICENSE_NAME_CHANGE == _vocab.CHANGE_RESPELLED
    assert _vocab.LICENSE_NAME_CHANGE not in _vocab.PROVISIONAL


def test_withheld_is_reserved_not_a_basis() -> None:
    assert _vocab.WITHHELD not in _vocab.BASES
    assert _vocab.WITHHELD not in typing.get_args(_vocab.Basis)


def test_conclusion_rules_match_the_licence_module() -> None:
    assert _vocab.CONCLUSION_RULES == EXTRACT_CONCLUSION_RULES


def test_no_conclusion_reasons_are_the_no_claim_reasons_then_its_own() -> None:
    assert _vocab_outcome.NO_CONCLUSION_REASONS == (
        _vocab_outcome.NO_CLAIM_REASONS + _vocab_outcome.NO_CONCLUSION_OWN
    )
    assert not set(_vocab_outcome.NO_CONCLUSION_OWN) & set(
        _vocab_outcome.NO_CLAIM_REASONS
    )


def test_package_reexports_every_vocab_name() -> None:
    assert claim_pkg.__all__ == sorted(claim_pkg.__all__)
    public = _public(_vocab) | _public(_vocab_outcome)
    assert {"KIND_MANIFEST", "REASON_NO_READER", "Outcome"} <= public
    # The package's own list is near the file size limit: the reader outcome
    # names and the words of model provenance are public through a
    # ``*_names`` module, and through one place only.
    elsewhere = {*outcome_names.__all__, *kind_names.__all__}
    elsewhere |= {n for n in technique_names.__all__ if hasattr(_vocab, n)}
    assert {
        "KIND_COMPANION_FILE",
        "TECHNIQUE_RELATION_IMPLIED",
        "REASON_NO_READER",
        "REASON_WEIGHTS_UNDECODED",
    } <= elsewhere
    assert not elsewhere & set(claim_pkg.__all__)
    assert public <= set(claim_pkg.__all__) | elsewhere
    for module in (outcome_names, kind_names, technique_names):
        for name in elsewhere & set(module.__all__):
            home = _vocab_outcome if hasattr(_vocab_outcome, name) else _vocab
            assert getattr(module, name) is getattr(home, name)
    for name in claim_pkg.__all__:
        assert hasattr(claim_pkg, name)
