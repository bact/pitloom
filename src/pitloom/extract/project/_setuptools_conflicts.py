# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Where ``setup.py`` and ``setup.cfg`` state different real values: the
conflicts recorded on the :class:`~pitloom.core.project.ProjectMetadata`
built from them, in this order: name, version, licence, description, authors
(``author`` and ``author_email`` apart), then each URL label an element
holds. An absent or placeholder value is no side of a conflict,
nor is a licence that names only a family the other file's is a licence of
(:func:`~pitloom.extract.project._licence_family.settle_family`).

Each value is compared as Pitloom reads its field
(:func:`~pitloom.extract.project._field_agreement.disagree` for the first
three): a description with its white space collapsed, an author field as the
authors it names (in any order; an address with its letter case), a URL
stripped, under the exact label the two tables are merged by.

See also: :mod:`pitloom.extract.project._setuptools_options` (the options
and the metadata), :mod:`pitloom.extract.project._field_agreement` (the
conflict rule), :mod:`pitloom.core.field_conflict` (what is held for a
conflict).
"""

from __future__ import annotations

import logging
from typing import NamedTuple

from pitloom.core.field_conflict import ConflictSide, source_order_conflict
from pitloom.core.field_origin import (
    DOWNLOAD_LOCATION_LABELS,
    HOME_PAGE_LABEL,
    FieldOrigin,
    project_url_field,
)
from pitloom.core.legacy_entry import claims_entry
from pitloom.core.project import ProjectMetadata
from pitloom.core.provenance_keys import provenance_key_for
from pitloom.core.stated_licence import StatedLicence
from pitloom.core.value_strength import is_real
from pitloom.extract._core_metadata import first_license, license_from_classifiers
from pitloom.extract._license_compare import differing, one_names_none
from pitloom.extract._license_reading import licence_text
from pitloom.extract.authors import AuthorField, read_author_fields
from pitloom.extract.project._field_agreement import (
    add_conflict,
    conflict_text,
    disagree,
)
from pitloom.extract.project._licence_family import settle_family
from pitloom.extract.project._setuptools_build import (
    licences_of_file,
    option_urls,
    url_parts,
)
from pitloom.extract.project._setuptools_claims import SETUP_PY
from pitloom.extract.project._setuptools_options import (
    SetupOption,
    SetupOptions,
    merge_setup_options,
    option_claim_entry,
    option_located,
    option_origin,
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

#: The author options, each compared on its own, as setuptools merges them.
_AUTHOR_OPTIONS: tuple[tuple[str, AuthorField], ...] = (
    ("author", "author"),
    ("author_email", "email"),
)

#: The URL labels compared: those an element holds.
_URL_LABELS = tuple(dict.fromkeys((HOME_PAGE_LABEL, *DOWNLOAD_LOCATION_LABELS)))


def _option_sides(
    py_option: SetupOption, cfg_option: SetupOption, field_name: str
) -> tuple[ConflictSide, ConflictSide]:
    """The two options' values as the sides of *field_name*'s conflict."""
    return (
        ConflictSide(py_option.value, option_claim_entry(py_option, field_name)),
        ConflictSide(cfg_option.value, option_claim_entry(cfg_option, field_name)),
    )


def _record_overrides(
    metadata: ProjectMetadata,
    cfg: SetupOptions,
    py: SetupOptions,
    report: ConflictReport,
) -> None:
    """The name and version ``setup.py`` overrides."""
    for field_name, key in _OVERRIDE_CHECKED:
        py_option, cfg_option = py.get(key), cfg.get(key)
        if not (py_option and cfg_option and py_option.given):
            continue
        if not disagree(field_name, py_option.value, cfg_option.value):
            continue
        sides = _option_sides(py_option, cfg_option, field_name)
        _record(metadata, field_name, sides, True, report)


def _licence_side(options: SetupOptions, licence: StatedLicence) -> ConflictSide:
    """*licence*, stated in the file of *options*, as a side of a conflict."""
    is_field = isinstance(licence.text, str)
    option = options["license" if is_field else "classifiers"]
    value = (licence_text(licence) or "").strip()
    return ConflictSide(value, option.source)


def _fields_of_one_licence(py: SetupOptions, cfg: SetupOptions) -> bool:
    """Whether both files state a ``license`` and only one names a licence."""
    fields = [
        one
        for options in (py, cfg)
        for one in licences_of_file(options)
        if isinstance(one.text, str)
    ]
    return len(fields) == 2 and one_names_none(*fields)


def _record_licence(
    metadata: ProjectMetadata,
    cfg: SetupOptions,
    py: SetupOptions,
    report: ConflictReport,
    licence_from: FieldOrigin | None,
) -> None:
    """The licence each file states on its own (:func:`own_licence`); two
    that differ, of its field and its classifiers. Two fields differ also when
    only one names a licence (``Proprietary`` beside ``MIT``)."""
    py_licence, py_option = own_licence(py)
    cfg_licence, cfg_option = own_licence(cfg)
    # A placeholder never conflicts (disagree): it gave way to the other.
    if py_licence is None or cfg_licence is None or not (py_option and cfg_option):
        return
    own = (
        ConflictSide(py_licence, py_option.source),
        ConflictSide(cfg_licence, cfg_option.source),
    )
    is_apart = disagree("license_name", py_licence, cfg_licence)
    if is_apart and settle_family(metadata, own, report.subject, quiet=report.quiet):
        return
    pair = differing(licences_of_file(py), licences_of_file(cfg))
    if pair is not None:
        own = _licence_side(py, pair[0]), _licence_side(cfg, pair[1])
    elif not (is_apart and _fields_of_one_licence(py, cfg)):
        return
    options = (cfg.get("license"), cfg.get("classifiers"))
    py_wins = licence_from not in [one.origin for one in options if one is not None]
    _record(metadata, "license_name", own, py_wins, report)


def _record_description(
    metadata: ProjectMetadata,
    cfg: SetupOptions,
    py: SetupOptions,
    report: ConflictReport,
) -> None:
    """Two descriptions that differ beyond their white space. ``setup.cfg``'s
    ``file:`` directive is not compared: Pitloom does not read the file, so
    the text the option states is not known."""
    py_option, cfg_option = py.get("description"), cfg.get("description")
    if not (py_option and cfg_option and py_option.given):
        return
    py_value, cfg_value = py_option.value, cfg_option.value
    if not (is_real("description", py_value) and is_real("description", cfg_value)):
        return
    if cfg_value.startswith("file:") or py_value.split() == cfg_value.split():
        return
    sides = _option_sides(py_option, cfg_option, "description")
    _record(metadata, "description", sides, True, report)


def _authors_of(values: dict[str, str | None]) -> frozenset[tuple[str, str]]:
    """The ``(name, address)`` of each author the ``author`` and
    ``author_email`` of *values* name together."""
    return frozenset(
        (author.get("name", ""), author.get("email", ""))
        for author in read_author_fields(
            values.get("author"), values.get("author_email"), quiet=True
        )
    )


def _named(value: str | None, field: AuthorField) -> frozenset[tuple[str, str]]:
    """The authors one option's *value* names on its own; empty when it names
    none."""
    key = "author" if field == "author" else "author_email"
    return _authors_of({key: value})


def _record_authors(
    metadata: ProjectMetadata,
    cfg: SetupOptions,
    py: SetupOptions,
    report: ConflictReport,
) -> None:
    """Each author option whose two values name different authors, one record
    per option. None when the two files' options together name what
    ``setup.cfg`` names alone: ``author_email = "Ann <a@x.org>"`` against
    ``author = Ann`` and ``author_email = a@x.org``."""
    found: list[tuple[SetupOption, SetupOption]] = []
    effective: dict[str, str | None] = {}
    for key, field in _AUTHOR_OPTIONS:
        py_option, cfg_option = py.get(key), cfg.get(key)
        effective[key] = None if cfg_option is None else cfg_option.value
        if not (py_option and py_option.given and is_real(field, py_option.value)):
            continue
        effective[key] = py_option.value
        if not (cfg_option and is_real(field, cfg_option.value)):
            continue
        if _named(py_option.value, field) != _named(cfg_option.value, field):
            found.append((py_option, cfg_option))
    if not found or _authors_of(effective) == _authors_of(
        {key: None if (o := cfg.get(key)) is None else o.value for key in effective}
    ):
        return
    for py_option, cfg_option in found:
        sides = _option_sides(py_option, cfg_option, "authors")
        _record(metadata, "authors", sides, True, report)


def _record_urls(
    metadata: ProjectMetadata,
    cfg: SetupOptions,
    py: SetupOptions,
    report: ConflictReport,
) -> None:
    """Each held URL label the two files give different URLs: the file whose
    URL the merged table holds is kept, which is ``setup.cfg`` where its
    ``project_urls`` label stands over ``setup.py``'s ``url``."""
    py_urls, cfg_urls = option_urls(py), option_urls(cfg)
    merged = url_parts(merge_setup_options(cfg, py), cfg)
    for label in _URL_LABELS:
        py_part, cfg_part = py_urls.get(label), cfg_urls.get(label)
        if not (py_part and cfg_part):
            continue
        if not (is_real("url", py_part.value) and is_real("url", cfg_part.value)):
            continue
        if py_part.value.strip() == cfg_part.value.strip():
            continue
        field_name = project_url_field(label)
        py_side, cfg_side = (
            ConflictSide(
                part.value,
                claims_entry(
                    (
                        option_located(part.option)
                        if part.part is None
                        else option_located(part.option).at_part(part.part)
                    ).claim_of(field_name)
                ),
            )
            for part in (py_part, cfg_part)
        )
        py_wins = option_origin(merged[label].option).file == SETUP_PY
        _record(metadata, field_name, (py_side, cfg_side), py_wins, report)


def record_setuptools_conflicts(
    metadata: ProjectMetadata,
    cfg: SetupOptions,
    py: SetupOptions,
    report: ConflictReport,
    *,
    licence_from: FieldOrigin | None,
) -> None:
    """Record where the two files state different real values, ``setup.py``'s
    kept: the name, the version, the description, each author option and
    each held URL label (where ``setup.cfg``'s stands, it is kept); and the
    licence each file states on its own (:func:`own_licence`), whichever
    file's is kept (a ``license`` field beats a classifier): ``setup.py``'s
    when *licence_from*, where the kept licence is stated
    (:class:`~pitloom.extract.project._setuptools_build.SetuptoolsProject`),
    is where ``setup.py`` states its own."""
    _record_overrides(metadata, cfg, py, report)
    _record_licence(metadata, cfg, py, report, licence_from)
    _record_description(metadata, cfg, py, report)
    _record_authors(metadata, cfg, py, report)
    _record_urls(metadata, cfg, py, report)
