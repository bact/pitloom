# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The :class:`~pitloom.core.project.ProjectMetadata` built from the
``setup.py`` and ``setup.cfg`` options merged as setuptools merges them
(:func:`~pitloom.extract.project._setuptools_options.merge_setup_options`),
with each field's provenance.

A placeholder name, author, e-mail or URL label in ``setup.py``
(``UNKNOWN``, or an empty URL) gives way to ``setup.cfg``'s real value,
with no conflict and no line (value-strength.md, rule 2).

See also: :mod:`pitloom.extract.project._setuptools_options` (the options
and their claims), :mod:`pitloom.extract.project._setuptools_conflicts`
(the conflicts recorded).
"""

from __future__ import annotations

from collections.abc import Collection, Iterable
from dataclasses import replace
from typing import NamedTuple

from pitloom.core import claim as cm
from pitloom.core.dependency_statements import requirement_claims
from pitloom.core.field_origin import FieldOrigin, table_entry
from pitloom.core.project import ProjectMetadata
from pitloom.core.requirements import flatten_optional_dependencies
from pitloom.core.stated_licence import StatedLicence, stated_licences
from pitloom.core.value_strength import FieldType, is_claim, is_placeholder, overrides
from pitloom.extract._core_metadata import stated_licence_classifiers
from pitloom.extract.authors import (
    AuthorField,
    AuthorSplit,
    is_unset_placeholder,
    read_author_fields,
    split_into_several,
    warn_author_splits,
)
from pitloom.extract.project._field_agreement import gives_way
from pitloom.extract.project._setuptools_claims import (
    SETUP_CFG,
    SETUP_PY,
    files_entry,
    option_entry,
)
from pitloom.extract.project._setuptools_options import (
    LICENCE_OPTIONS,
    PRESENCE_GATED,
    VALUE_GATED,
    SetupOption,
    SetupOptions,
    extras_complete,
    known_options,
    licence_unread,
    merge_setup_options,
    option_located,
    option_value,
    overlong_options,
    read_listed_requirements,
    resolve_setuptools_licence,
    split_extras,
)

#: The author options, each with its field type.
_AUTHOR_OPTIONS: tuple[tuple[str, AuthorField], ...] = (
    ("author", "author"),
    ("author_email", "email"),
)

#: An option, its field type, and the options of ``setup.cfg`` that a
#: placeholder there gives way to.
_GIVING_WAY: tuple[tuple[str, FieldType, frozenset[str]], ...] = (
    ("name", "name", frozenset({"name"})),
    ("license", "licence", frozenset({"license", "classifiers"})),
    ("url", "url", frozenset({"url"})),
)

__all__ = [
    "SetuptoolsProject",
    "UrlPart",
    "build_setuptools_metadata",
    "build_setuptools_project",
    "option_urls",
    "url_parts",
]


def _stating(merged: SetupOptions, keys: Iterable[str]) -> list[SetupOption]:
    """The options *keys* of *merged* that state something: one with a
    value (inherited from ``[DEFAULT]`` too), or declared empty."""
    options = [merged[key] for key in keys if key in merged]
    return [option for option in options if option.value or option.declared]


def _dependencies(
    merged: SetupOptions, quiet: bool
) -> tuple[list[str], dict[str, tuple[cm.Claim, ...]]]:
    """``install_requires``, then each ``extras_require`` extra's
    requirements tagged as a built wheel's ``Requires-Dist`` has them
    (:func:`~pitloom.core.requirements.flatten_optional_dependencies`); an
    ``extra:marker`` key with no extra gives an unconditional requirement.
    Then the claims of each, when the two options are of two files."""
    unconditional, extras = split_extras(merged, quiet)
    base = list(option_value(merged, "install_requires") or [])
    flat = flatten_optional_dependencies(
        base + unconditional,
        extras,
        option_value(merged, "name"),
        source="extras_require",
        base_source="install_requires",
        moved=len(unconditional),
        complete=extras_complete(merged),
        quiet=quiet,
    )
    keys = ("install_requires", "extras_require")
    stated = [option_located(option) for option in _stating(merged, keys)]
    if len({option.file for option in stated}) < 2:
        return flat, {}
    lists = (flat[: len(base)], flat[len(base) :])
    return flat, requirement_claims(
        zip((option.claim_of("dependencies") for option in stated), lists, strict=True)
    )


def _less_placeholders(
    options: SetupOptions, overlong: Collection[str]
) -> SetupOptions:
    """*options* less each placeholder where ``setup.cfg`` states a value that is
    not known, as it is over a cap (*overlong*): it gives way to that one too,
    so it is no name, licence or URL of the project."""
    less = dict(options)
    for key, field, stated in _GIVING_WAY:
        option = options.get(key)
        if option and is_placeholder(field, option.value) and stated & set(overlong):
            del less[key]
    return less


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
        option_value(merged, "author"),
        option_value(merged, "author_email"),
        quiet=quiet,
        splits=splits,
    )
    warn_author_splits(splits, quiet=quiet)
    return authors, split_into_several(splits)


class UrlPart(NamedTuple):
    """A URL label's *value*, the *option* that gave it and, for a
    ``project_urls`` label, that label as *part* (``None`` for ``url``)."""

    value: str
    option: SetupOption
    part: str | None


def _urls(merged: SetupOptions, cfg: SetupOptions) -> dict[str, str]:
    return {label: url for label, (url, _, _) in url_parts(merged, cfg).items()}


def url_parts(merged: SetupOptions, cfg: SetupOptions) -> dict[str, UrlPart]:
    """Each URL label of *merged* (:func:`option_urls`), a label left empty
    or a placeholder taking *cfg*'s claim of it where ``setup.py`` stated
    the option (value-strength.md, rule 2); a label only *cfg* states is
    not added, as setuptools replaces the whole option."""
    parts = option_urls(merged)
    for label, fallback in option_urls(cfg).items():
        held = parts.get(label)
        if held is None or is_claim("url", held.value):
            continue
        if is_claim("url", fallback.value):
            parts[label] = fallback
    return parts


def option_urls(options: SetupOptions) -> dict[str, UrlPart]:
    """Each URL label of *options*: ``url`` is ``Homepage``, and a
    ``project_urls`` label takes the place of the same label unless it is
    empty or a placeholder and ``url`` states one
    (:func:`~pitloom.core.value_strength.overrides`)."""
    parts: dict[str, UrlPart] = {}
    url, project_urls = options.get("url"), options.get("project_urls")
    if url is not None and url.value:
        parts["Homepage"] = UrlPart(url.value, url, None)
    if project_urls is None:
        return parts
    for label, value in (project_urls.value or {}).items():
        held = parts.get(label)
        if overrides("url", value, None if held is None else held.value):
            parts[label] = UrlPart(value, project_urls, label)
    return parts


def _one_source(option: SetupOption, field: str) -> str:
    """The provenance of *field*, a field of one option (the Python
    requirement, the keywords), stated by *option*: its claim."""
    return option_entry(replace(option_located(option).claim, field=field))


def _urls_entry(
    merged: SetupOptions, cfg: SetupOptions, stating: list[SetupOption]
) -> str:
    """The entry of the URL table, a claim per label of :func:`_urls`: the
    ``project_urls`` part, else ``url`` for ``Homepage``, of the file that
    gave it; the first option *stating* the table when it has none."""
    parts = []
    for label, (_, option, part) in url_parts(merged, cfg).items():
        located = option_located(option)
        parts.append((label, located if part is None else located.at_part(part)))
    table = option_located(stating[0]).claim_of("urls")
    return table_entry(table, ((label, at.claim_of("urls")) for label, at in parts))


#: The fields whose entry is one claim per file, its location the keys of
#: that file read.
_PER_FILE = frozenset({"authors", "dependencies"})


def _provenance(
    merged: SetupOptions, cfg: SetupOptions, authors_split: bool
) -> dict[str, str]:
    prov: dict[str, str] = {}
    name = option_value(merged, "name")
    if name:
        prov["name"] = merged["name"].source
    for field_name, key in VALUE_GATED.items():
        option = merged.get(key)
        if option is not None and option.value and option.source:
            prov[field_name] = option.source
    for prov_key, keys in PRESENCE_GATED.items():
        # the files the values came from, else the one declaring it empty
        declared = _stating(merged, keys)
        if prov_key != "dependencies":  # an inherited value has no entry there
            declared = [option for option in declared if option.declared]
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


def _stated_by_file(options: SetupOptions) -> tuple[StatedLicence, ...]:
    """What the ``license_expression``, the ``license`` and the ``License ::``
    classifiers of one file each say of the licence, whether or not the other
    file's or another option's is kept."""
    *fields, classifiers = (options.get(key) for key in LICENCE_OPTIONS)
    listed = [] if classifiers is None else classifiers.value
    values = [(field, None if field is None else field.value) for field in fields]
    values.append((classifiers, stated_licence_classifiers(listed)))
    return stated_licences(
        *(
            (value, option.claim.source)
            for option, value in values
            if option and option.claim and option.claim.source
        )
    )


def build_setuptools_metadata(
    cfg: SetupOptions, py: SetupOptions, *, quiet: bool = False
) -> ProjectMetadata:
    """:func:`build_setuptools_project`'s metadata."""
    return build_setuptools_project(cfg, py, quiet=quiet).metadata


def build_setuptools_project(
    cfg: SetupOptions, py: SetupOptions, *, quiet: bool = False
) -> SetuptoolsProject:
    """:class:`~pitloom.core.project.ProjectMetadata` from *cfg* and *py*
    merged by
    :func:`~pitloom.extract.project._setuptools_options.merge_setup_options`;
    name ``""`` when neither file names the project. *quiet* silences the
    ``WARNING:`` for an ``extras_require`` entry that cannot be used and for
    the authors. *py* holds the options whose value is not known, for
    :attr:`~pitloom.core.project.ProjectMetadata.licence_unread`."""
    unread = licence_unread(py)
    cfg, py = known_options(cfg, py)
    overlong = overlong_options(cfg)
    cfg, py = _less_placeholders(cfg, overlong), _less_placeholders(py, overlong)
    merged = _stated_options(merge_setup_options(cfg, py), cfg)
    merged, files = read_listed_requirements(merged, quiet=quiet)
    authors, authors_split = _authors(merged, quiet)
    dependencies, dependency_claims = _dependencies(merged, quiet)
    metadata = ProjectMetadata(
        name=option_value(merged, "name") or "",
        version=option_value(merged, "version"),
        description=option_value(merged, "description"),
        readme=option_value(merged, "long_description"),
        requires_python=option_value(merged, "python_requires"),
        keywords=list(option_value(merged, "keywords") or []),
        authors=authors,
        urls=_urls(merged, cfg),
        dependencies=dependencies,
        dependency_claims=dependency_claims,
        dependency_files=files,
        licence_unread=unread,
    )
    metadata.provenance = _provenance(merged, cfg, authors_split)
    metadata.version_placeholder_files = tuple(
        file
        for file, options in ((SETUP_PY, py), (SETUP_CFG, cfg))
        if (option := options.get("version")) is not None and option.placeholder
    )
    metadata.stated_licences = _stated_by_file(py) + _stated_by_file(cfg)
    licence, option = resolve_setuptools_licence(merged, cfg)
    metadata.license_name = licence
    if not (licence and option and option.source):
        return SetuptoolsProject(metadata, None)
    # a stated licence always has a source
    metadata.provenance["license"] = option.source
    return SetuptoolsProject(metadata, option.origin)
