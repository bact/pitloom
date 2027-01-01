# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""``setup.py`` and ``setup.cfg`` options merged as setuptools merges them,
each with its claim.

setuptools sets the ``setup()`` keywords first and applies a ``setup.cfg``
option only when the keyword's value is falsy
(``setuptools.config.setupcfg.ConfigHandler.__setitem__``): per option
(``author`` and ``author_email`` apart, ``url`` and ``project_urls`` apart),
on the raw value, a list replacing the other, never joined. Pitloom reads
``setup.py`` without running it: a keyword that is no literal has no known
value, and ``setup.cfg``'s is not used for it, as a build does not use it
(:func:`unknown_option`; the name alone is taken from there). One that is
blank or of a type Pitloom does not read is not an option here and
``setup.cfg``'s is used. Each has a ``WARNING:``. A placeholder name,
licence, author or version (``UNKNOWN``; each file's reader drops the
version's) gives way to a real one in the other file, with no conflict
and no line. A real disagreement on the name, the version, the licence,
the description, an author option or a held URL label is recorded as a
conflict.

See also: :mod:`pitloom.extract.project._setuptools_build` (the
:class:`~pitloom.core.project.ProjectMetadata` built from them),
:mod:`pitloom.extract.project.setuptools_py` and
:mod:`pitloom.extract.project.setuptools_cfg` (the option readers),
:mod:`pitloom.extract.project._requirements_files` (``file:`` requirements),
:mod:`pitloom.extract.project._setuptools_conflicts` (the conflicts
recorded).
"""

from __future__ import annotations

import logging
from collections.abc import Mapping
from dataclasses import dataclass, replace
from typing import Any

from pitloom.core import claim as cm
from pitloom.core.field_origin import FieldOrigin
from pitloom.core.internal_error import InternalError
from pitloom.extract._core_metadata import (
    first_license,
    license_cascade,
)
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
    option_claim,
    option_entry,
)
from pitloom.extract.project._setuptools_extras import split_extra_table
from pitloom.messages.files import Cap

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
    and the claim of ``setup.cfg``'s ``version``. *placeholder*: the file
    stated the placeholder ``UNKNOWN`` (a version), held as no value
    (:func:`placeholder_option`). *unknown*: the file gives the option a
    value that only running it tells (:func:`unknown_option`); a *value* is then
    that of a build of the project, from its ``PKG-INFO``.
    """

    value: Any
    source: str
    given: bool = True
    declared: bool = True
    origin: FieldOrigin | None = None
    claim: cm.Claim | None = None
    placeholder: bool = False
    unknown: bool = False


#: A file's options, keyed by setuptools option name.
SetupOptions = dict[str, SetupOption]


#: The options that state the licence, the first that does taken.
LICENCE_OPTIONS = ("license_expression", "license", "classifiers")


def placeholder_option() -> SetupOption:
    """An option a file states as the placeholder ``UNKNOWN``: no value, not
    given (the other file's stands), not declared, no source; only
    :attr:`SetupOption.placeholder` says the file stated it."""
    return SetupOption(None, "", given=False, declared=False, placeholder=True)


#: The key of a mark, no setuptools option, that holds the options of
#: ``setup.cfg`` over a cap.
_OVERLONG = "metadata (over a cap)"


def overlong_mark(caps: Mapping[str, Cap]) -> SetupOptions:
    """The options *caps* of ``[metadata]``, each over the cap it names: a mark
    :func:`overlong_options` reads, that states nothing."""
    mark = SetupOption(dict(caps), "", given=False, declared=False)
    return {_OVERLONG: mark} if caps else {}


def overlong_options(options: SetupOptions) -> dict[str, Cap]:
    """Each option that ``setup.cfg`` states and that is over a cap, so its
    value is not known, with that cap."""
    return dict(option_value(options, _OVERLONG) or {})


def unknown_option() -> SetupOption:
    """An option ``setup.py`` gives a value that is not known, so the other
    file's is not used (:func:`known_options`)."""
    return SetupOption(None, "", declared=False, unknown=True)


def known_options(
    cfg: SetupOptions, py: SetupOptions
) -> tuple[SetupOptions, SetupOptions]:
    """*cfg* and *py* less each option whose value in *py* is not known: the
    project states it, and neither file says what it is; one that a build of
    the project told is kept in *py*. Another option of the same field stays, a
    licence classifier beside an unknown ``license`` too (:func:`licence_unread`)."""
    unknown = {key for key, option in py.items() if option.unknown}
    return (
        {key: option for key, option in cfg.items() if key not in unknown},
        {
            key: option
            for key, option in py.items()
            if key not in unknown or (option.unknown and option.value is not None)
        },
    )


def licence_unread(py: SetupOptions) -> bool:
    """Whether *py*, the options of ``setup.py`` before :func:`known_options`,
    give a ``license_expression`` or a ``license`` whose value is not known."""
    return any(key in py and py[key].unknown for key in LICENCE_OPTIONS[:-1])


#: The key of an option that is no setuptools option: the file may declare
#: extras that could not be read (:func:`unread_extras`).
_UNREAD_EXTRAS = "extras_require (not read)"


def unread_extras() -> SetupOptions:
    """The options of a file whose ``extras_require`` could not be read (not
    a literal, in ``**kwargs``, or the whole file): a mark
    :func:`extras_complete` reads, that states nothing."""
    return {_UNREAD_EXTRAS: SetupOption(None, "", given=False, declared=False)}


def extras_complete(merged: SetupOptions) -> bool:
    """Whether *merged*'s ``extras_require`` holds every extra setuptools
    reads: no file's could not be read, or ``setup.py``'s, read, overrides
    it."""
    extras = merged.get("extras_require")
    if extras is not None and extras.given and extras.origin is not None:
        if extras.origin.file == SETUP_PY:
            return True
    return _UNREAD_EXTRAS not in merged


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
    entry = option_entry(claim)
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


def option_origin(option: SetupOption) -> FieldOrigin:
    """The file and field of *option*.

    Raises:
        pitloom.core.internal_error.InternalError: *option* was built
            without them (not through :func:`stated_option`).
    """
    if option.origin is None:
        raise InternalError(f"setuptools option without an origin: {option.source}")
    return option.origin


def merge_setup_options(cfg: SetupOptions, py: SetupOptions) -> SetupOptions:
    """*cfg* with each *py* option that setuptools keeps over it: one that is
    given, or one ``setup.cfg`` does not have; neither's where *py*'s value is
    not known (:func:`known_options`)."""
    cfg, py = known_options(cfg, py)
    merged = dict(cfg)
    for key, option in py.items():
        if option.given or key not in cfg:
            merged[key] = option
    return merged


def option_value(options: SetupOptions, key: str) -> Any:
    option = options.get(key)
    return None if option is None else option.value


def resolve_setuptools_licence(
    merged: SetupOptions, cfg: SetupOptions
) -> tuple[str | None, SetupOption | None]:
    """``(licence, the option stating it)`` as a built wheel gives it -- the
    ``license_expression`` setuptools keeps, else the ``license``, then the
    ``License ::`` classifiers kept, by
    :func:`~pitloom.extract._core_metadata.license_cascade` -- except that a
    placeholder there gives way to a real ``license`` in ``setup.cfg`` that
    ``setup.py``'s overrode. ``(None, None)`` when none states a licence."""
    options = [merged.get(key) for key in LICENCE_OPTIONS]
    *fields, classifiers = options
    index, licence = license_cascade(
        [None if field is None else field.value for field in fields],
        [] if classifiers is None else classifiers.value,
    )
    chosen = None if index is None else options[index]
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
    return split_extra_table(option_value(merged, "extras_require"), quiet)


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


#: ProjectMetadata field -> the option it is read from, its provenance set
#: when the value is non-empty.
VALUE_GATED = {
    "version": "version",
    "description": "description",
    "readme": "long_description",
}

#: Provenance key -> the options it is read from, its provenance set when
#: either is declared, even empty. Built from both files, it names both.
PRESENCE_GATED = {
    "requires_python": ("python_requires",),
    "keywords": ("keywords",),
    "dependencies": ("install_requires", "extras_require"),
    "authors": ("author", "author_email"),
    "urls": ("url", "project_urls"),
}


#: Each option -> the field it feeds, from the two tables above.
_OPTION_FIELDS = {
    "name": "name",
    **dict.fromkeys(LICENCE_OPTIONS, "license"),
    **{key: field for field, key in VALUE_GATED.items()},
    **{key: field for field, keys in PRESENCE_GATED.items() for key in keys},
}
