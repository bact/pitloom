# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Where ``setup.py`` and ``setup.cfg`` state different real values: the
conflicts recorded on the :class:`~pitloom.core.project.ProjectMetadata`
built from them. A placeholder that gave way to the other file's value
is none
(:func:`~pitloom.extract.project._field_agreement.disagree`), nor is a
licence that names only a family the other file's is a licence of
(:func:`~pitloom.extract.project._licence_family.settle_family`).

See also: :mod:`pitloom.extract.project._setuptools_options` (the options
and the metadata), :mod:`pitloom.extract.project._field_agreement` (the
conflict rule), :mod:`pitloom.core.field_conflict` (what is held for a
conflict).
"""

from __future__ import annotations

import logging
from typing import NamedTuple

from pitloom.core.field_conflict import ConflictSide, source_order_conflict
from pitloom.core.field_origin import FieldOrigin
from pitloom.core.project import ProjectMetadata, provenance_key_for
from pitloom.extract._core_metadata import first_license, license_from_classifiers
from pitloom.extract.project._field_agreement import (
    add_conflict,
    conflict_text,
    disagree,
)
from pitloom.extract.project._licence_family import settle_family
from pitloom.extract.project._setuptools_options import (
    SetupOption,
    SetupOptions,
    option_claim_entry,
)
from pitloom.messages import emit
from pitloom.messages.metadata import (
    METADATA_CONFLICT,
    SETUP_CFG_KEPT_LINE,
    SETUP_PY_KEPT_LINE,
)

log = logging.getLogger(__name__)


class ConflictReport(NamedTuple):
    """Where a ``setup.py``/``setup.cfg`` disagreement is reported."""

    subject: str
    quiet: bool


def _record(
    metadata: ProjectMetadata,
    field_name: str,
    sides: tuple[ConflictSide, ConflictSide],
    py_wins: bool,
    report: ConflictReport,
) -> None:
    """Record the *sides* (``setup.py``'s first) as a conflict on
    *field_name*, the one kept first, with one ``WARNING:``. The two files
    are one statement: the order of the sources settles it."""
    py_side, cfg_side = sides
    kept, dropped = (py_side, cfg_side) if py_wins else (cfg_side, py_side)
    key = provenance_key_for(field_name)
    add_conflict(metadata, key, source_order_conflict(key, kept, dropped))
    if not report.quiet:
        emit(
            log,
            METADATA_CONFLICT,
            logging.WARNING,
            line=SETUP_PY_KEPT_LINE if py_wins else SETUP_CFG_KEPT_LINE,
            dir=report.subject,
            field=key,
            kept=conflict_text(kept.value),
            dropped=conflict_text(dropped.value),
        )


def own_licence(options: SetupOptions) -> tuple[str | None, SetupOption | None]:
    """``(licence, the option stating it)`` one file states on its own: its
    ``license``, else its ``License ::`` classifier, a placeholder giving
    way. Never warns, unlike the cascade the metadata is built with."""
    field, classifiers = options.get("license"), options.get("classifiers")
    candidates = [
        None if field is None else field.value,
        license_from_classifiers([] if classifiers is None else classifiers.value),
    ]
    index = first_license(candidates)
    if index is None:
        return None, None
    return candidates[index], field if index == 0 else classifiers


#: ProjectMetadata field -> option, checked for a real value overridden
#: (``python_requires`` is not: no element holds its value, so no conflict
#: is recorded for it; ruled 2026-12-08, Q8).
_OVERRIDE_CHECKED = (
    ("name", "name"),
    ("version", "version"),
)


def record_setuptools_conflicts(
    metadata: ProjectMetadata,
    cfg: SetupOptions,
    py: SetupOptions,
    report: ConflictReport,
    *,
    licence_from: FieldOrigin | None,
) -> None:
    """Record where the two files state different real values: the name
    and version ``setup.py`` overrides, and the licence each
    file states on its own (:func:`own_licence`), whichever file's is kept
    (a ``license`` field beats a classifier): ``setup.py``'s when
    *licence_from*, where the kept licence is stated
    (:class:`~pitloom.extract.project._setuptools_build.SetuptoolsProject`),
    is where ``setup.py`` states its own. A licence of the family the
    other file names becomes the metadata's."""
    for field_name, key in _OVERRIDE_CHECKED:
        py_option, cfg_option = py.get(key), cfg.get(key)
        if not (py_option and cfg_option and py_option.given):
            continue
        if not disagree(field_name, py_option.value, cfg_option.value):
            continue
        sides = (
            ConflictSide(py_option.value, option_claim_entry(py_option, field_name)),
            ConflictSide(cfg_option.value, option_claim_entry(cfg_option, field_name)),
        )
        _record(metadata, field_name, sides, True, report)
    py_licence, py_option = own_licence(py)
    cfg_licence, cfg_option = own_licence(cfg)
    # A placeholder never conflicts (disagree): it gave way to the other.
    if not (
        py_option and cfg_option and disagree("license_name", py_licence, cfg_licence)
    ):
        return
    licence_sides = (
        ConflictSide(py_licence, py_option.source),
        ConflictSide(cfg_licence, cfg_option.source),
    )
    if settle_family(metadata, licence_sides, report.subject, quiet=report.quiet):
        return
    py_wins = licence_from is not None and licence_from == py_option.origin
    _record(metadata, "license_name", licence_sides, py_wins, report)
