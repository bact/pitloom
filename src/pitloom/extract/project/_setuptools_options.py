# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""``setup.py`` and ``setup.cfg`` options merged as setuptools merges them,
and the :class:`~pitloom.core.project.ProjectMetadata` built from them.

setuptools sets the ``setup()`` keywords first and applies a ``setup.cfg``
option only when the keyword's value is falsy
(``setuptools.config.setupcfg.ConfigHandler.__setitem__``): per option
(``author`` and ``author_email`` apart, ``url`` and ``project_urls`` apart),
on the raw value, a list replacing the other, never joined. Pitloom reads
``setup.py`` without running it, so a keyword it cannot use (not a
literal, blank, of a type it does not read) is not an option here and
``setup.cfg``'s is used, with a ``WARNING:``. A placeholder name,
licence, author or version (``UNKNOWN``; each file's reader drops the
version's) gives way to a real one in the other file, with no conflict
and no line. A real disagreement on the name, the licence or the version
is recorded as a conflict.

See also: :mod:`pitloom.extract.project.setuptools_py` and
:mod:`pitloom.extract.project.setuptools_cfg` (the option readers),
:mod:`pitloom.extract.project._requirements_files` (``file:`` requirements),
:mod:`pitloom.extract.project._setuptools_conflicts` (the conflicts
recorded).
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, replace
from typing import Any, NamedTuple

from pitloom.core import claim as cm
from pitloom.core.claim import entry as ce
from pitloom.core.field_origin import FieldOrigin, table_entry
from pitloom.core.internal_error import InternalError
from pitloom.core.legacy_entry import claims_entry
from pitloom.core.project import ProjectMetadata
from pitloom.core.requirements import (
    flatten_optional_dependencies,
)
from pitloom.core.value_strength import is_claim, overrides
from pitloom.extract._core_metadata import (
    first_license,
    license_cascade,
)
from pitloom.extract.authors import (
    AuthorField,
    AuthorSplit,
    is_unset_placeholder,
    read_author_fields,
    split_into_several,
    warn_author_splits,
)
from pitloom.extract.project._field_agreement import gives_way
from pitloom.extract.project._requirements_files import (
    ListedFiles,
    RequirementsFiles,
    pep508_only,
    setup_cfg_requirement_lines,
)
from pitloom.extract.project._setuptools_claims import (
    SETUP_CFG,
    SETUP_PY,
    Located,
    files_entry,
    option_claim,
    option_entry,
)
from pitloom.extract.project._setuptools_extras import split_extra_table

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class SetupOption:
    """One setuptools option as one file states it.

    *value* is parsed (stripped string, list, dict) or ``None``; *source* is
    its provenance. *given* is setuptools' own test, the truthiness of the
    raw value (``""``/``[]`` is not given), of the normalised one for
    ``version`` and ``install_requires``: a given ``setup()`` keyword
    overrides ``setup.cfg``. *declared* is whether the file itself states
    the option (``False`` for a ``setup.cfg`` value only inherited from
    ``[DEFAULT]``); it gates the provenance of a field whose empty value is
    a statement (``install_requires = ``). *origin* is the file and field
    *source* names, as typed facts (:func:`stated_option` sets both);
    ``None`` for an option nothing reads them from (``version``). *claim*
    is the typed claim *source* is written from (``None`` with no origin),
    and the claim of ``setup.cfg``'s ``version``; *source* stays today's
    string (a licence's and the dependencies' entry, which their own steps
    convert). *placeholder*: the file stated the placeholder ``UNKNOWN``
    (a version), held as no value (:func:`placeholder_option`).
    """

    value: Any
    source: str
    given: bool = True
    declared: bool = True
    origin: FieldOrigin | None = None
    claim: cm.Claim | None = None
    placeholder: bool = False


def placeholder_option() -> SetupOption:
    """An option a file states as the placeholder ``UNKNOWN``: no value, not
    given (the other file's stands), not declared, no source; only
    :attr:`SetupOption.placeholder` says the file stated it."""
    return SetupOption(None, "", given=False, declared=False, placeholder=True)


def stated_option(
    value: Any,
    origin: FieldOrigin,
    key: str,
    *,
    location: str | None = None,
    given: bool = True,
    declared: bool = True,
) -> SetupOption:
    """*value* as *origin* states the option *key*: a claim of the field
    *key* feeds, at *location* (the ``setup.cfg`` key read; for
    ``setup.py`` the keyword *key*; else *origin*'s field), written with
    *origin*'s ``Field`` text."""
    if origin.file == SETUP_PY or location is None:
        location = key if origin.file == SETUP_PY else origin.field
    claim = option_claim(option_field(key), origin, location)
    entry = option_entry(claim, origin)
    return SetupOption(value, entry, given, declared, origin, claim)


def option_field(key: str) -> str:
    """The :class:`~pitloom.core.project.ProjectMetadata` field the
    setuptools option *key* feeds (``author_email`` feeds ``authors``,
    ``classifiers`` the licence); *key* itself for an option no table
    names."""
    return _OPTION_FIELDS.get(key, key)


def option_located(option: SetupOption | None) -> Located:
    """*option*'s claim, with its file and location.

    Raises:
        pitloom.core.internal_error.InternalError: *option* is ``None`` or
            has no claim at one location (not built through
            :func:`stated_option`).
    """
    if option is None:
        raise InternalError("setuptools option missing")
    claim = option.claim
    if claim is None or claim.source is None:
        raise InternalError(f"setuptools option without a claim: {option.source}")
    location = claim.source.one_location()
    if location is None:
        raise InternalError(f"setuptools option without a location: {option.source}")
    return Located(claim.source.label, location, claim)


def option_claim_entry(option: SetupOption, field: str) -> str:
    """*option* as the entry of *field* in the claim form: its *source*
    when that is one already (``setup.cfg``'s ``version``, read through a
    directive), else its claim at its location."""
    if isinstance(option.source, ce.ClaimEntry):
        return option.source
    return claims_entry(option_located(option).claim_of(field))


def option_origin(option: SetupOption) -> FieldOrigin:
    """The file and field of *option*.

    Raises:
        pitloom.core.internal_error.InternalError: *option* was built
            without them (not through :func:`stated_option`).
    """
    if option.origin is None:
        raise InternalError(f"setuptools option without an origin: {option.source}")
    return option.origin


#: A file's options, keyed by setuptools option name.
SetupOptions = dict[str, SetupOption]


def merge_setup_options(cfg: SetupOptions, py: SetupOptions) -> SetupOptions:
    """*cfg* with each *py* option that setuptools keeps over it: one that is
    given, or one ``setup.cfg`` does not have."""
    merged = dict(cfg)
    for key, option in py.items():
        if option.given or key not in cfg:
            merged[key] = option
    return merged


def _value(options: SetupOptions, key: str) -> Any:
    option = options.get(key)
    return None if option is None else option.value


def resolve_setuptools_licence(
    merged: SetupOptions, cfg: SetupOptions
) -> tuple[str | None, SetupOption | None]:
    """``(licence, the option stating it)`` as a built wheel gives it -- the ``license``
    setuptools keeps, then the ``License ::`` classifiers kept, by
    :func:`~pitloom.extract._core_metadata.license_cascade` -- except that a
    placeholder there gives way to a real ``license`` in ``setup.cfg`` that
    ``setup.py``'s overrode. ``(None, None)`` when none states a licence."""
    field, classifiers = merged.get("license"), merged.get("classifiers")
    index, licence = license_cascade(
        [None if field is None else field.value],
        [] if classifiers is None else classifiers.value,
    )
    chosen = None if index is None else classifiers if index == 1 else field
    overridden = cfg.get("license")
    # first_license([x, x]) is 0: no check that it is the same option
    if overridden is not None and first_license([licence, overridden.value]) == 1:
        return overridden.value, overridden
    return licence, chosen


def split_extras(
    merged: SetupOptions, quiet: bool
) -> tuple[list[str], dict[str, list[str]]]:
    """``extras_require`` as ``(unconditional, extras)``: an
    ``extra:marker`` key's marker joined to each requirement, one with no
    extra unconditional, as setuptools moves it to ``install_requires``."""
    return split_extra_table(_value(merged, "extras_require"), quiet)


def _dependencies(merged: SetupOptions, quiet: bool) -> list[str]:
    """``install_requires``, then each ``extras_require`` extra's
    requirements tagged as a built wheel's ``Requires-Dist`` has them
    (:func:`~pitloom.core.requirements.flatten_optional_dependencies`); an
    ``extra:marker`` key with no extra gives an unconditional requirement."""
    unconditional, extras = split_extras(merged, quiet)
    base = list(_value(merged, "install_requires") or []) + unconditional
    return flatten_optional_dependencies(
        base, extras, _value(merged, "name"), source="extras_require", quiet=quiet
    )


def read_listed_requirements(
    merged: SetupOptions, *, quiet: bool = False
) -> tuple[SetupOptions, list[str]]:
    """*merged* with each ``file:`` directive
    (:class:`~pitloom.extract.project._requirements_files.ListedFiles`) of
    ``install_requires`` and ``extras_require`` read, by one
    :class:`~pitloom.extract.project._requirements_files.RequirementsFiles`
    so its caps and read-once hold across them, an ``install_requires``
    entry that is not PEP 508 skipped with a ``WARNING:`` (setuptools fails
    the build on it), and the files read, as listed."""
    base = merged.get("install_requires")
    extras = merged.get("extras_require")
    values = [None if base is None else base.value]
    values += [] if extras is None else list(extras.value.values())
    listed = [v for v in values if isinstance(v, ListedFiles)]
    files = (
        RequirementsFiles(listed[0].project_dir, SETUP_CFG, "options", quiet)
        if listed
        else None
    )

    def read(value: Any, key: str) -> Any:
        if files is None or not isinstance(value, ListedFiles):
            return value
        return files.requirements(value.names, key, setup_cfg_requirement_lines)

    resolved = dict(merged)
    if base is not None:
        reqs = read(base.value, "install_requires")
        field = option_origin(base).field
        resolved["install_requires"] = replace(
            base, value=pep508_only(reqs, field, quiet)
        )
    if extras is not None:
        resolved["extras_require"] = replace(
            extras,
            value={
                extra: read(reqs, f"extras_require.{extra}")
                for extra, reqs in extras.value.items()
            },
        )
    if files is None:
        return resolved, []
    files.warn_skipped()
    return resolved, list(files.used)


#: The author options, each with its field type.
_AUTHOR_OPTIONS: tuple[tuple[str, AuthorField], ...] = (
    ("author", "author"),
    ("author_email", "email"),
)


def _stated_options(merged: SetupOptions, cfg: SetupOptions) -> SetupOptions:
    """*merged* with a placeholder ``setup.py`` states giving way to
    ``setup.cfg``'s real value (value-strength.md, rule 2): a ``name``
    (:func:`~pitloom.extract.project._field_agreement.gives_way`; two
    placeholders, ``setup.py``'s is kept), and an ``author`` or
    ``author_email`` holding the ``UNKNOWN`` placeholder, else left out: a
    placeholder is no statement, so it neither hides a real value nor
    records ``authors`` provenance."""
    stated = dict(merged)
    name, cfg_name = stated.get("name"), cfg.get("name")
    if name and cfg_name and gives_way("name", name.value, cfg_name.value):
        stated["name"] = cfg_name
    for key, field in _AUTHOR_OPTIONS:
        option = stated.get(key)
        if option is None or not is_unset_placeholder(option.value, field):
            continue
        fallback = cfg.get(key)
        if fallback is None or is_unset_placeholder(fallback.value, field):
            del stated[key]
        else:
            stated[key] = fallback
    return stated


def _authors(merged: SetupOptions, quiet: bool) -> tuple[list[dict[str, str]], bool]:
    """``(authors, split)``: ``author`` and ``author_email`` read as
    setuptools writes them to ``Author`` and ``Author-email`` and a wheel's
    reader reads them back (:func:`~pitloom.extract.authors.read_author_fields`):
    ``author`` is one author, cut only next to an address; ``author_email``
    is split on ``,`` and ``;``; a split warns, and *split* says a field
    was cut into more than one author."""
    splits: list[AuthorSplit] = []
    authors = read_author_fields(
        _value(merged, "author"),
        _value(merged, "author_email"),
        quiet=quiet,
        splits=splits,
    )
    warn_author_splits(splits, quiet=quiet)
    return authors, split_into_several(splits)


class _UrlPart(NamedTuple):
    """A URL label's *value*, the *option* that gave it and, for a
    ``project_urls`` label, that label as *part* (``None`` for ``url``)."""

    value: str
    option: SetupOption
    part: str | None


def _urls(merged: SetupOptions, cfg: SetupOptions) -> dict[str, str]:
    return {label: url for label, (url, _, _) in _url_parts(merged, cfg).items()}


def _url_parts(merged: SetupOptions, cfg: SetupOptions) -> dict[str, _UrlPart]:
    """Each URL label of *merged* (:func:`_option_urls`), a label left empty
    or a placeholder taking *cfg*'s claim of it where ``setup.py`` stated
    the option (value-strength.md, rule 2); a label only *cfg* states is
    not added, as setuptools replaces the whole option."""
    parts = _option_urls(merged)
    for label, fallback in _option_urls(cfg).items():
        held = parts.get(label)
        if held is None or is_claim("url", held.value):
            continue
        if is_claim("url", fallback.value):
            parts[label] = fallback
    return parts


def _option_urls(options: SetupOptions) -> dict[str, _UrlPart]:
    """Each URL label of *options*: ``url`` is ``Homepage``, and a
    ``project_urls`` label takes the place of the same label unless it is
    empty or a placeholder and ``url`` states one
    (:func:`~pitloom.core.value_strength.overrides`)."""
    parts: dict[str, _UrlPart] = {}
    url, project_urls = options.get("url"), options.get("project_urls")
    if url is not None and url.value:
        parts["Homepage"] = _UrlPart(url.value, url, None)
    if project_urls is None:
        return parts
    for label, value in (project_urls.value or {}).items():
        held = parts.get(label)
        if overrides("url", value, None if held is None else held.value):
            parts[label] = _UrlPart(value, project_urls, label)
    return parts


#: ProjectMetadata field -> the option it is read from, its provenance set
#: when the value is non-empty.
_VALUE_GATED = {
    "version": "version",
    "description": "description",
    "readme": "long_description",
}

#: Provenance key -> the options it is read from, its provenance set when
#: either is declared, even empty. Built from both files, it names both.
_PRESENCE_GATED = {
    "requires_python": ("python_requires",),
    "keywords": ("keywords",),
    "dependencies": ("install_requires", "extras_require"),
    "authors": ("author", "author_email"),
    "urls": ("url", "project_urls"),
}


#: Each option -> the field it feeds, from the two tables above.
_OPTION_FIELDS = {
    "name": "name",
    "license": "license",
    "classifiers": "license",
    **{key: field for field, key in _VALUE_GATED.items()},
    **{key: field for field, keys in _PRESENCE_GATED.items() for key in keys},
}


def _one_source(option: SetupOption, field: str) -> str:
    """The provenance of *field*, a field of one option (the Python
    requirement, the keywords), stated by *option*: its claim, today's
    ``Field`` text."""
    claim = replace(option_located(option).claim, field=field)
    return option_entry(claim, option_origin(option))


def _urls_entry(
    merged: SetupOptions, cfg: SetupOptions, stating: list[SetupOption]
) -> str:
    """The entry of the URL table, a claim per label of :func:`_urls`: the
    ``project_urls`` part, else ``url`` for ``Homepage``, of the file that
    gave it; the first option *stating* the table when it has none."""
    parts = []
    for label, (_, option, part) in _url_parts(merged, cfg).items():
        located = option_located(option)
        parts.append((label, located if part is None else located.at_part(part)))
    table = option_located(stating[0]).claim_of("urls")
    return table_entry(table, ((label, at.claim_of("urls")) for label, at in parts))


#: The fields whose entry is written in the claim form; the others are
#: today's strings, not written (``requires_python``, ``keywords``,
#: ``readme``: no element holds their value).
_CLAIM_FORM = frozenset({"name", "version", "description", "authors", "urls"})
#: The fields whose entry is one claim per file, its location the keys of
#: that file read.
_PER_FILE = frozenset({"authors", "dependencies"})


def _provenance(
    merged: SetupOptions, cfg: SetupOptions, authors_split: bool
) -> dict[str, str]:
    prov: dict[str, str] = {}
    name = _value(merged, "name")
    if name:
        prov["name"] = option_claim_entry(merged["name"], "name")
    for field_name, key in _VALUE_GATED.items():
        option = merged.get(key)
        if option is not None and option.value and option.source:
            prov[field_name] = option.source
            if field_name in _CLAIM_FORM:
                prov[field_name] = option_claim_entry(option, field_name)
    for prov_key, keys in _PRESENCE_GATED.items():
        declared = [merged[k] for k in keys if k in merged and merged[k].declared]
        # the files the values came from, else the one declaring it empty
        stating = [o for o in declared if o.value] or declared[:1]
        if not stating:
            continue
        split = authors_split and prov_key == "authors"
        if prov_key == "urls":
            prov[prov_key] = _urls_entry(merged, cfg, stating)
        elif prov_key in _PER_FILE:
            located = [option_located(option) for option in stating]
            prov[prov_key] = files_entry(prov_key, located, split=split)
        else:
            prov[prov_key] = _one_source(stating[0], prov_key)
    return prov


class SetuptoolsProject(NamedTuple):
    """What the two files give: the metadata, and where the licence it
    keeps is stated (``None`` when it keeps none)."""

    metadata: ProjectMetadata
    licence_from: FieldOrigin | None


def build_setuptools_metadata(
    cfg: SetupOptions, py: SetupOptions, *, quiet: bool = False
) -> ProjectMetadata:
    """:func:`build_setuptools_project`'s metadata."""
    return build_setuptools_project(cfg, py, quiet=quiet).metadata


def build_setuptools_project(
    cfg: SetupOptions, py: SetupOptions, *, quiet: bool = False
) -> SetuptoolsProject:
    """:class:`~pitloom.core.project.ProjectMetadata` from *cfg* and *py*
    merged by :func:`merge_setup_options`; name ``""`` when neither file
    names the project. *quiet* silences the ``WARNING:`` for an
    ``extras_require`` entry that cannot be used and for the authors."""
    merged = _stated_options(merge_setup_options(cfg, py), cfg)
    merged, files = read_listed_requirements(merged, quiet=quiet)
    authors, authors_split = _authors(merged, quiet)
    metadata = ProjectMetadata(
        name=_value(merged, "name") or "",
        version=_value(merged, "version"),
        description=_value(merged, "description"),
        readme=_value(merged, "long_description"),
        requires_python=_value(merged, "python_requires"),
        keywords=list(_value(merged, "keywords") or []),
        authors=authors,
        urls=_urls(merged, cfg),
        dependencies=_dependencies(merged, quiet),
        dependency_files=files,
    )
    metadata.provenance = _provenance(merged, cfg, authors_split)
    metadata.version_placeholder_files = tuple(
        file
        for file, options in ((SETUP_PY, py), (SETUP_CFG, cfg))
        if (option := options.get("version")) is not None and option.placeholder
    )
    licence, option = resolve_setuptools_licence(merged, cfg)
    metadata.license_name = licence
    if not (licence and option and option.source):
        return SetuptoolsProject(metadata, None)
    # a stated licence always has a source
    metadata.provenance["license"] = option.source
    return SetuptoolsProject(metadata, option.origin)
