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
``setup.cfg``'s is used, with a ``WARNING:``. A placeholder licence or
author (``UNKNOWN``) gives way to a real one in the other file. A real
disagreement on the name, the licence, the version or ``python_requires``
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

from packaging.markers import InvalidMarker
from packaging.requirements import InvalidRequirement

from pitloom.core.field_origin import FieldOrigin, field_provenance
from pitloom.core.internal_error import InternalError
from pitloom.core.pep508 import parse_requirement
from pitloom.core.project import ProjectMetadata
from pitloom.core.provenance import provenance_segment, provenance_source
from pitloom.core.requirements import (
    add_marker,
    flatten_optional_dependencies,
    warn_skipped_extra_entry,
)
from pitloom.extract._core_metadata import (
    first_license,
    license_cascade,
)
from pitloom.extract.authors import is_unset_placeholder, read_author_fields
from pitloom.extract.project._requirements_files import (
    ListedFiles,
    RequirementsFiles,
    pep508_only,
    setup_cfg_requirement_lines,
)

log = logging.getLogger(__name__)

SETUP_PY = "setup.py"
SETUP_CFG = "setup.cfg"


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
    ``None`` for an option nothing reads them from (``version``).
    """

    value: Any
    source: str
    given: bool = True
    declared: bool = True
    origin: FieldOrigin | None = None


def stated_option(
    value: Any, origin: FieldOrigin, *, given: bool = True, declared: bool = True
) -> SetupOption:
    """*value* as the option *origin* states, its provenance made from
    *origin*."""
    return SetupOption(value, field_provenance(origin), given, declared, origin)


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


def _extra_requirements(
    key: str, requirements: list[str], quiet: bool
) -> tuple[str, list[str]]:
    """``(extra, requirements)`` for an ``extras_require`` *key*; setuptools'
    ``extra:marker`` key gives each requirement the marker too. A
    requirement or marker that cannot be read is dropped with a
    ``WARNING:``."""
    extra, _, marker = key.partition(":")
    if not marker:  # as setuptools: an empty marker is none, a blank one invalid
        return extra.strip(), requirements
    merged: list[str] = []
    for text in requirements:
        try:
            req = parse_requirement(text, quiet=quiet)
            add_marker(req, marker)
        except InvalidRequirement:
            warn_skipped_extra_entry(
                "extras_require", key, text, "not-pep-508", quiet=quiet
            )
            continue
        except InvalidMarker as exc:
            warn_skipped_extra_entry(
                "extras_require", key, text, "marker", failure=exc, quiet=quiet
            )
            continue
        merged.append(str(req))
    return extra.strip(), merged


def split_extras(
    merged: SetupOptions, quiet: bool
) -> tuple[list[str], dict[str, list[str]]]:
    """``extras_require`` as ``(unconditional, extras)``: an
    ``extra:marker`` key's marker joined to each requirement, one with no
    extra unconditional, as setuptools moves it to ``install_requires``."""
    unconditional: list[str] = []
    extras: dict[str, list[str]] = {}
    for key, requirements in (_value(merged, "extras_require") or {}).items():
        extra, reqs = _extra_requirements(key, requirements, quiet)
        if extra:
            extras.setdefault(extra, []).extend(reqs)
        else:
            unconditional.extend(reqs)
    return unconditional, extras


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


def _stated_author_options(merged: SetupOptions, cfg: SetupOptions) -> SetupOptions:
    """*merged* with an ``author``/``author_email`` holding the ``UNKNOWN``
    placeholder replaced by ``setup.cfg``'s real one, else left out: a
    placeholder is no statement, so it neither hides a real value nor
    records ``authors`` provenance."""
    stated = dict(merged)
    for key in ("author", "author_email"):
        option = stated.get(key)
        if option is None or not is_unset_placeholder(option.value):
            continue
        fallback = cfg.get(key)
        if fallback is None or is_unset_placeholder(fallback.value):
            del stated[key]
        else:
            stated[key] = fallback
    return stated


def _authors(merged: SetupOptions, quiet: bool) -> list[dict[str, str]]:
    """``author`` and ``author_email`` read as setuptools writes them to
    ``Author`` and ``Author-email`` and a wheel's reader reads them back
    (:func:`~pitloom.extract.authors.read_author_fields`): ``author`` is
    one author, cut only next to an address; ``author_email`` is split on
    ``,`` and ``;``; a split warns."""
    return read_author_fields(
        _value(merged, "author"), _value(merged, "author_email"), quiet=quiet
    )


def _urls(merged: SetupOptions) -> dict[str, str]:
    urls: dict[str, str] = {}
    if _value(merged, "url"):
        urls["Homepage"] = _value(merged, "url")
    urls.update(_value(merged, "project_urls") or {})
    return urls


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


def _joint_source(options: list[SetupOption]) -> str:
    """The provenance of a field built from *options*: the one option's,
    or, from several, ``Source: <files> | Field: <fields>`` with the files
    in ``setup.py``, ``setup.cfg`` order."""
    if len(options) == 1:
        return options[0].source
    by_file: dict[str, list[str]] = {}
    for option in options:
        origin = option_origin(option)
        fields = by_file.setdefault(origin.file, [])
        if origin.field not in fields:
            fields.append(origin.field)
    names = [name for name in (SETUP_PY, SETUP_CFG) if name in by_file]
    fields = [field for name in names for field in by_file[name]]
    return provenance_segment(
        provenance_source(", ".join(names)), "Field", ", ".join(fields)
    )


def _provenance(merged: SetupOptions) -> dict[str, str]:
    prov: dict[str, str] = {}
    name = _value(merged, "name")
    if name:
        prov["name"] = merged["name"].source
    for field_name, key in _VALUE_GATED.items():
        option = merged.get(key)
        if option is not None and option.value and option.source:
            prov[field_name] = option.source
    for prov_key, keys in _PRESENCE_GATED.items():
        declared = [merged[k] for k in keys if k in merged and merged[k].declared]
        # the files the values came from, else the one declaring it empty
        stating = [o for o in declared if o.value] or declared[:1]
        if stating:
            prov[prov_key] = _joint_source(stating)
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
    merged = _stated_author_options(merge_setup_options(cfg, py), cfg)
    merged, files = read_listed_requirements(merged, quiet=quiet)
    metadata = ProjectMetadata(
        name=_value(merged, "name") or "",
        version=_value(merged, "version"),
        description=_value(merged, "description"),
        readme=_value(merged, "long_description"),
        requires_python=_value(merged, "python_requires"),
        keywords=list(_value(merged, "keywords") or []),
        authors=_authors(merged, quiet),
        urls=_urls(merged),
        dependencies=_dependencies(merged, quiet),
        dependency_files=files,
    )
    metadata.provenance = _provenance(merged)
    licence, option = resolve_setuptools_licence(merged, cfg)
    metadata.license_name = licence
    if not (licence and option and option.source):
        return SetuptoolsProject(metadata, None)
    # a stated licence always has a source
    metadata.provenance["license"] = option.source
    return SetuptoolsProject(metadata, option.origin)
