# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Shared RFC 822 Core-Metadata parsing helpers, usable against either
:class:`email.message.Message` (raw ``METADATA``/``PKG-INFO`` text) or
:class:`importlib.metadata.PackageMetadata` (an installed distribution) --
both expose the same ``__contains__``/``__getitem__``/``get_all()``
interface.
"""

from __future__ import annotations

import email.message
import logging
import re
from collections.abc import Iterable, Sequence
from dataclasses import replace
from importlib.metadata import PackageMetadata
from pathlib import Path
from types import MappingProxyType
from typing import TYPE_CHECKING, Final, NamedTuple

from pitloom.core import claim as cm
from pitloom.core.field_origin import located, split_claim, stated_claim, table_entry
from pitloom.core.legacy_entry import (
    NO_FIELD,
    LegacyForm,
    claims_entry,
    legacy_claim_entry,
)
from pitloom.core.lfs_pointer import is_pointer_text
from pitloom.core.provenance import provenance_segment, provenance_source
from pitloom.extract._license import classify_license, warn_unless_expression
from pitloom.extract._license_resolve import resolve_value, say_resolved
from pitloom.extract.authors import (
    AuthorSplit,
    read_author_fields,
    warn_author_splits,
)
from pitloom.extract.license_refs import classifier_expression, is_plain_id
from pitloom.messages import emit
from pitloom.messages.licences import LICENSE_AMBIGUOUS

if TYPE_CHECKING:
    #: The two RFC 822 Core-Metadata carriers callers pass to
    #: :func:`parse_project_urls`. A plain union, not a ``Protocol``: mypy
    #: cannot match one non-overloaded method against their ``@overload``-ed
    #: ``get_all()``. ``TYPE_CHECKING``-only since
    #: ``email.message.Message[str, str]`` is not subscriptable at runtime.
    _MessageLike = email.message.Message[str, str] | PackageMetadata


def _get_str(msg: _MessageLike, name: str) -> str | None:
    """Return *msg*'s value for header *name*, or ``None`` when absent --
    guards with ``in`` before ``__getitem__`` since ``PackageMetadata``'s
    ``__getitem__`` is typed to return ``str`` (not ``str | None``), i.e.
    it may raise/misbehave on a missing key rather than returning
    ``None`` the way :meth:`email.message.Message.get` does."""
    return msg[name] if name in msg else None


def parse_core_metadata_authors(
    msg: _MessageLike, *, quiet: bool = False, splits: list[AuthorSplit] | None = None
) -> list[dict[str, str]]:
    """A package's own authors from ``Author``/``Author-email``, by
    :func:`~pitloom.extract.authors.read_author_fields`: the one reading of
    a free-text author field on every surface. ``Author`` is one author
    unless it holds several complete mailboxes, cut only next to an
    address; ``Author-email`` is a list. A split
    field warns once per key and call (unless *quiet*), or is appended to
    *splits* when given.

    A route that also has the ``pyproject.toml`` (an sdist,
    ``embed-wheel --project-dir``) uses its declared authors instead.
    """
    return read_author_fields(
        _get_str(msg, "Author"),
        _get_str(msg, "Author-email"),
        quiet=quiet,
        splits=splits,
    )


#: The headers of a package's authors, in the order a location lists them.
AUTHOR_HEADERS: Final = ("Author", "Author-email")


def read_core_metadata_authors(
    msg: _MessageLike, *, quiet: bool = False, splits: list[AuthorSplit] | None = None
) -> tuple[list[dict[str, str]], bool]:
    """:func:`parse_core_metadata_authors`, and whether a field was split
    into several authors (its claim is then ``list-split``)."""
    noted: list[AuthorSplit] = []
    authors = parse_core_metadata_authors(msg, quiet=quiet, splits=noted)
    if splits is None:
        warn_author_splits(noted, quiet=quiet)
    else:
        splits.extend(noted)
    return authors, bool(noted)


def _url_headers(
    msg: _MessageLike,
    *,
    lowercase_labels: bool,
    include_homepage: bool,
    include_download: bool,
) -> dict[str, tuple[str, str]]:
    """Each URL label of *msg* with its URL and the header that gave it
    (:func:`parse_project_urls` has the rule)."""
    urls: dict[str, tuple[str, str]] = {}
    if include_homepage:
        homepage = _get_str(msg, "Home-page")
        if homepage:
            urls["Homepage"] = (homepage, "Home-page")
    if include_download:
        download = _get_str(msg, "Download-URL")
        if download:
            urls["Download"] = (download, "Download-URL")
    for entry in msg.get_all("Project-URL") or []:
        if "," in entry:
            label, url = entry.split(",", 1)
            label = label.strip()
            if lowercase_labels:
                label = label.lower()
            urls[label] = (url.strip(), "Project-URL")
    return urls


def parse_project_urls(
    msg: _MessageLike,
    *,
    lowercase_labels: bool = False,
    include_homepage: bool = True,
    include_download: bool = False,
) -> dict[str, str]:
    """``Project-URL`` (``Label, URL`` -- first-comma-only split, a URL's
    own query string can legally contain commas) plus optionally legacy
    ``Home-page``/``Download-URL``. ``Project-URL`` always wins on a key
    collision with ``Home-page``, matching every existing call site's net
    behaviour.

    The flags let each call site keep its own behaviour; none changes
    silently.

    A malformed ``Project-URL`` entry (no comma) is silently dropped --
    matches every existing call site's behaviour, not a deviation worth a
    ``WARNING:``.
    """
    found = _url_headers(
        msg,
        lowercase_labels=lowercase_labels,
        include_homepage=include_homepage,
        include_download=include_download,
    )
    return {label: url for label, (url, _) in found.items()}


_logger = logging.getLogger(__name__)

#: The fold a Core-Metadata writer puts before each continuation line of a
#: multi-line value: 8 spaces (setuptools, hatchling), 7 spaces and ``|``
#: (the older ``Description`` convention) or a tab (RFC 5322).
_FOLD_RE = re.compile(r"\n(?:        |       \||\t)")


def _unfolded(value: str | None) -> str | None:
    """*value* with each continuation line's fold removed, so a multi-line
    licence text reads as the bytes the project wrote."""
    if value is None:
        return None
    return _FOLD_RE.sub("\n", value)


def _license_header(msg: _MessageLike, name: str) -> str | None:
    """Licence header *name* of *msg*, unfolded (:func:`_unfolded`), or
    ``None`` when absent or a whole Git LFS pointer: a licence file not
    pulled, which a build backend wrote in as its text, states no licence
    (:func:`pitloom.extract._license.stated_license` reads a pointer hint
    the same way)."""
    value = _unfolded(_get_str(msg, name))
    return None if value is not None and is_pointer_text(value) else value


#: The one ``License ::`` classifier that is a category in the trove list,
#: not a licence: left out even alone, as if absent.
_CATEGORY_CLASSIFIER = "License :: OSI Approved"


def _licence_classifiers(classifiers: Iterable[object]) -> list[str]:
    """The ``License ::`` classifiers in *classifiers*, sorted, no repeats,
    without a trove parent of another one (``License :: OSI Approved`` next
    to ``License :: OSI Approved :: MIT License`` is a category, not a
    licence) and without :data:`_CATEGORY_CLASSIFIER`. A non-string entry
    (a malformed PyPI record) is no classifier."""
    found = {
        c
        for c in classifiers
        if isinstance(c, str)
        and c.startswith("License ::")
        and c != _CATEGORY_CLASSIFIER
    }
    return sorted(c for c in found if not any(o.startswith(c + " ::") for o in found))


def _classifier_names(classifiers: Iterable[str]) -> list[str]:
    """The licence names the ``License ::`` classifiers give, in classifier
    order (sorted), no repeats, blanks left out."""
    names = (c.rsplit("::", maxsplit=1)[-1].strip() for c in classifiers)
    return [n for n in dict.fromkeys(names) if n]


def licence_classifier_names(classifiers: Iterable[object]) -> list[str]:
    """The licence names the ``License ::`` classifiers in *classifiers*
    give (categories and trove parents left out), sorted, no repeats: more
    than one is several licences."""
    return _classifier_names(_licence_classifiers(classifiers))


def license_from_classifiers(classifiers: Iterable[str]) -> str | None:
    """The licence the ``License ::`` trove classifiers state, or ``None``:
    one licence name as written; several, their ``AND``
    (:func:`~pitloom.extract.license_refs.classifier_expression`), in sorted
    classifier order so a build tool's reordering changes nothing. A name
    LicenseID reads as one id is that id, as a lone name is."""
    names = licence_classifier_names(classifiers)
    if not names:
        return None
    if len(names) == 1:
        return names[0]
    ids: dict[str, str] = {}
    for name in names:
        resolved = resolve_value(name)
        if resolved is not None and is_plain_id(resolved.expression):
            say_resolved(name, resolved, "classifiers")
            ids[name] = resolved.expression
    return classifier_expression(names, ids)


def _warn_several_classifiers(classifiers: Iterable[str], recorded: str) -> None:
    """One ``WARNING:`` per set when *recorded* is the ``AND`` of several
    licence classifiers, ``license-ambiguous``."""
    if len(licence_classifier_names(classifiers)) > 1:
        found = _licence_classifiers(classifiers)
        emit(
            _logger,
            LICENSE_AMBIGUOUS,
            logging.WARNING,
            once="license-classifiers:" + "\x00".join(found),
            classifiers=found,
            expression=recorded,
        )


def first_license(candidates: Sequence[str | None]) -> int | None:
    """The index of the licence to record from *candidates*, in priority
    order: the first that states one, except that ``NOASSERTION``/``UNKNOWN``
    is weak and gives way to any later one (``NONE`` is a statement). The
    first weak one when no other states a licence; ``None`` when none states
    any (absent, blank). The one weak-cascade rule for a package's own
    licence fields and classifiers, on every surface."""
    weak: int | None = None
    for index, value in enumerate(candidates):
        classified = classify_license(value, warn=False)
        if classified is None:
            continue
        if classified.kind != "noassertion":
            return index
        if weak is None:
            weak = index
    return weak


def license_cascade(
    fields: Sequence[str | None], classifiers: Iterable[str]
) -> tuple[int | None, str | None]:
    """``(index, licence)`` of the licence to record from *fields* (in
    priority order) and then the ``License ::`` *classifiers*, by
    :func:`first_license`; index ``len(fields)`` is the classifier. ``(None,
    None)`` when none states a licence. The one cascade for a package's own
    licence and for a dependency's record."""
    classifiers = list(classifiers)  # read twice: a generator would be spent
    candidates = [*fields, license_from_classifiers(classifiers)]
    index = first_license(candidates)
    if index is None:
        return None, None
    licence = candidates[index]
    if index == len(fields) and licence is not None:
        _warn_several_classifiers(classifiers, licence)
    return index, licence


def license_or_classifier(
    primary: str | None, classifiers: Iterable[str]
) -> tuple[str | None, bool]:
    """``(licence, from_classifier)``: *primary*, then a ``License ::``
    classifier, by :func:`license_cascade`; *primary* as given when neither
    states a licence."""
    index, licence = license_cascade([primary], classifiers)
    if index is None:
        return primary, False
    return licence, index == 1


class CoreMetadataSource(NamedTuple):
    """A Core-Metadata file read: *file* (``PKG-INFO``, ``METADATA``) inside
    *container* (the archive, the ``.egg-info``/``.dist-info`` folder), the
    label and container of a claim (rule 7 of the claim model's source
    page); and *legacy_label* and *legacy_container*, as the entries of a
    licence and of the dependencies name it until their steps convert
    them (``sdist PKG-INFO`` and the archive; the folder and the file)."""

    file: str
    container: str
    legacy_label: str
    legacy_container: str

    @property
    def legacy(self) -> cm.SourceRef:
        """The source as the licence and dependencies entries name it."""
        return cm.SourceRef(
            label=self.legacy_label,
            kind=cm.KIND_CORE_METADATA,
            container=self.legacy_container,
        )

    def at(self, location: str | tuple[str, ...] | None) -> cm.SourceRef:
        """The file at *location* (its header), as a claim names it."""
        return cm.SourceRef(
            label=self.file,
            kind=cm.KIND_CORE_METADATA,
            location=location,
            container=self.container,
        )


def archive_container(archive: Path | str) -> str:
    """The ``Container`` a claim names for a file read inside the wheel or
    sdist at *archive*: today its file name as given.

    To be replaced by the shared helper of the canonical archive name (the
    PEP 427 or PEP 625 name rebuilt from the archive's own metadata, ruled
    2026-12-09), so that a renamed archive gives the same SBOM; every
    container of a project claim inside an archive comes from here."""
    return Path(archive).name


def archive_metadata_source(
    file: str, archive: Path | str, legacy_label: str
) -> CoreMetadataSource:
    """The Core-Metadata *file* of the archive at *archive* (an sdist's
    ``PKG-INFO``, a wheel's ``METADATA``): the container of its claims
    (:func:`archive_container`), and *legacy_label* with the file name, as
    the entries not converted yet name it."""
    return CoreMetadataSource(
        file, archive_container(archive), legacy_label, Path(archive).name
    )


def folder_metadata_source(file: str, folder: str) -> CoreMetadataSource:
    """The Core-Metadata *file* of the metadata folder *folder*
    (``<name>.egg-info``) beside a project."""
    return CoreMetadataSource(file, folder, folder, file)


#: The header each field is read from. ``urls`` (``Home-page`` and
#: ``Project-URL``) and ``authors`` (``Author`` and ``Author-email``) have
#: several: :func:`core_metadata_urls_entry`,
#: :func:`core_metadata_authors_entry`.
CORE_METADATA_HEADERS: Final = MappingProxyType(
    {
        "name": "Name",
        "version": "Version",
        "description": "Summary",
        "requires_python": "Requires-Python",
        "keywords": "Keywords",
        "dependencies": "Requires-Dist",
    }
)


def core_metadata_claim(field: str, source: CoreMetadataSource) -> cm.Claim:
    """The claim that the Core-Metadata *source* states *field*, located at
    its header (:data:`CORE_METADATA_HEADERS`)."""
    return stated_claim(field, source.at(CORE_METADATA_HEADERS.get(field)))


def core_metadata_entry(field: str, source: CoreMetadataSource) -> str:
    """The entry of *field* as the Core-Metadata *source* states it: the
    claim form (:func:`core_metadata_claim`); for ``dependencies``, which
    the dependencies step converts, today's ``Source: <legacy label> |
    File: <legacy container>``."""
    if field == "dependencies":
        claim = stated_claim(field, replace(source.legacy, location="Requires-Dist"))
        return legacy_claim_entry(claim, LegacyForm(field=NO_FIELD))
    return claims_entry(core_metadata_claim(field, source))


def core_metadata_authors_entry(
    msg: _MessageLike, source: CoreMetadataSource, *, split: bool
) -> str:
    """The entry of the authors *msg* states: one claim of *source* at the
    author headers that hold a value (a list for both), ``list-split``
    when *split* (a field was split into several authors)."""
    headers = located(h for h in AUTHOR_HEADERS if _get_str(msg, h))
    claim = stated_claim("authors", source.at(headers))
    if split:
        claim = split_claim(claim)
    return claims_entry(claim)


def core_metadata_urls_entry(
    msg: _MessageLike,
    source: CoreMetadataSource,
    *,
    include_homepage: bool = True,
    include_download: bool = False,
) -> str:
    """The entry of the URLs *msg* states, as :func:`parse_project_urls`
    reads them with the same flags: a claim per label, at the header that
    gave it (``Home-page``, ``Project-URL``)."""
    found = _url_headers(
        msg,
        lowercase_labels=False,
        include_homepage=include_homepage,
        include_download=include_download,
    )
    table = stated_claim("urls", source.at("Project-URL"))
    return table_entry(
        table,
        (
            (label, stated_claim("urls", source.at(header)))
            for label, (_, header) in found.items()
        ),
    )


def licence_source_text(source: CoreMetadataSource) -> str:
    """*source* as the plain string a licence entry starts from: the
    licence entries are converted to claims in their own step."""
    return provenance_source(source.legacy_label, file=source.legacy_container)


def classifier_provenance(source: str) -> str:
    """*source* with the note that the licence came from a classifier."""
    return provenance_segment(source, "Field", "Classifier")


def core_metadata_license_with_source(
    msg: _MessageLike, source: str
) -> tuple[str | None, str]:
    """``(licence, provenance)`` for a Core-Metadata carrier read from
    *source*: ``License-Expression``, ``License``, then its ``License ::``
    classifiers, by :func:`license_cascade` (so a weak
    ``License-Expression: UNKNOWN`` gives way to ``License``), each header
    unfolded, so *msg* is parsed from the raw ``METADATA``/``PKG-INFO``
    text (:attr:`importlib.metadata.Distribution.metadata` has removed the
    fold already); the provenance names the classifier when one was used. When
    none states a licence: ``None`` if neither header is present, ``""`` if
    one is present but blank (declared "no value", not absent). A header
    that is a whole Git LFS pointer is absent (:func:`_license_header`). A
    ``License-Expression`` that is no SPDX expression is recorded as text
    with a ``WARNING:`` (:func:`~pitloom.extract._license.warn_unless_expression`);
    a ``License`` text is free text, quiet.
    """
    fields = [
        _license_header(msg, "License-Expression"),
        _license_header(msg, "License"),
    ]
    index, licence = license_cascade(fields, msg.get_all("Classifier") or [])
    if index is None:
        return ("" if any(f is not None for f in fields) else None), source
    if index == 0:
        warn_unless_expression(licence, "License-Expression")
    return licence, classifier_provenance(source) if index == 2 else source
