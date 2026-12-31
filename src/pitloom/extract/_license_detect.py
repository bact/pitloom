# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""File and metadata scanning for project-level licence files and metadata.

See also: :mod:`pitloom.extract._license` for the public facade and
:mod:`pitloom.extract._license_text_match` for text matching.
"""

from __future__ import annotations

import logging
import os
import re
from collections.abc import Callable, Collection, Iterable, Mapping, Sequence
from pathlib import Path, PurePath
from typing import NamedTuple

from pitloom.core.clone_mark import clone_path
from pitloom.core.hub_areas import HUB_BASE_URL
from pitloom.core.lfs_pointer import (
    log_pointer_not_read,
    parse_lfs_pointer,
    say_license_pointer,
)
from pitloom.core.licence_list import read_list
from pitloom.core.license_text_ref import is_plain_text
from pitloom.core.path_confine import open_inside
from pitloom.core.path_probe import is_missing_errno
from pitloom.core.project import project_relative_or_fallback
from pitloom.core.stated_licence import LicenceFilesTried, StatedLicence
from pitloom.extract._license_codemeta import codemeta_object
from pitloom.extract._license_entries import (
    LicenceOrigin,
    file_origin,
)
from pitloom.extract._license_file_name import first_license_names, pick_license_names
from pitloom.extract._license_link import link_failure, link_failures, say_unread
from pitloom.extract._license_outcomes import (
    POINTER,
    PastCap,
    Unread,
    over_cap,
    tried_files,
)
from pitloom.extract._license_resolve import resolve_value
from pitloom.logging_config import once_path
from pitloom.messages.files import (
    Cap,
    warn_over_cap,
)

log = logging.getLogger(__name__)

#: Root-level metadata files carrying a ``license`` field.
CITATION_CFF = "CITATION.cff"
CODEMETA_JSON = "codemeta.json"

#: Largest licence file (or ``CITATION.cff``/``codemeta.json``) read for
#: detection. Real licence texts are a few KiB to some tens of KiB; a
#: larger one is skipped with one ``WARNING:`` (:data:`LICENSE_FILE_CAP`).
LICENSE_FILE_MAX_BYTES = 256 * 1024
#: :data:`LICENSE_FILE_MAX_BYTES` as every reader of a licence source warns
#: of it: through :func:`~pitloom.messages.files.warn_over_cap`, with
#: ``once=True`` (one run reads a project more than once: a lock-file
#: re-read, a declared and a concluded licence, always alike).
LICENSE_FILE_CAP = Cap(LICENSE_FILE_MAX_BYTES, "byte", "license-detection")
#: Most licence files read of one project, archive or dependency: each is
#: matched against every known licence, which takes a tenth of a second.
LICENSE_FILES_MAX = 32


def _files_cap(subject: str = "FILE") -> Cap:
    """:data:`LICENSE_FILES_MAX` as a warning about a *subject* names it."""
    return Cap(LICENSE_FILES_MAX, "file", "license-files", subject=subject)


def files_past_cap(names: Sequence[str], kept: Sequence[str]) -> PastCap | None:
    """Those of *names* that :func:`within_files_cap` has not *kept*;
    ``None`` when it kept all."""
    left = tuple(name for name in names if name not in kept)
    return PastCap(left, len(names), _files_cap()) if left else None


# Heuristic: single-token SPDX License IDs and expressions like "GPL-3.0-or-later"
_SPDX_LICENSE_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9.\-+]*$")


def _looks_like_spdx_license_id(value: str) -> bool:
    """Return True when *value* looks like a bare SPDX License ID, not licence text."""
    stripped = value.strip()
    return bool(
        stripped
        and "\n" not in stripped
        and len(stripped) < 100
        and _SPDX_LICENSE_ID_RE.match(stripped)
    )


#: The start of an address or a path, whose last part may be an id
#: (``https:``, ``spdx.org/``, ``./``, ``LICENSES/``); not ``Apache-2.0/``.
_LOCATION_RE = re.compile(
    r"[a-z][a-z0-9+.-]*:|(?:[\w-]+\.)+[a-z]{2,}/|\.{0,2}/|licen[cs]es?/",
    re.IGNORECASE,
)


def _choices(value: str) -> list[str]:
    """The ids of *value* when it is a choice written with ``/``
    (``MIT/Apache-2.0``), as LicenseID reads it; else *value* alone (an
    address, ``N/A``)."""
    ids = [part.strip() for part in value.split("/")]
    if (
        len(ids) > 1
        and not _LOCATION_RE.match(value)
        and all(map(_looks_like_spdx_license_id, ids))
        and resolve_value(value) is not None
    ):
        return ids
    return [value]


# Detects compound SPDX expressions: "MIT OR Apache-2.0", "GPL-2.0 WITH ..."
_SPDX_LICENSE_EXPR_KEYWORDS_RE = re.compile(r"\s+(OR|AND|WITH)\s+", re.IGNORECASE)


def _looks_like_spdx_license_expression(value: str) -> bool:
    """Return True when *value* looks like a compound SPDX License Expression."""
    stripped = value.strip()
    if "\n" in stripped or len(stripped) > 200 or not is_plain_text(stripped):
        return False
    return bool(_SPDX_LICENSE_EXPR_KEYWORDS_RE.search(stripped))


def within_files_cap(
    names: Sequence[str],
    where: str,
    *,
    subject: str = "FILE",
    key: str | None = None,
    package: str | None = None,
    links: Sequence[str] = (),
) -> list[str]:
    """*names*, the licence files of *where* (an archive; a folder, with the
    *subject* ``DIR``), but no more than :data:`LICENSE_FILES_MAX`
    (:func:`first_license_names`). One ``WARNING:`` (``over-cap``) says how
    many are not read, once per *key* (default: *where*), after the
    dependency *package* if any. *links*, the names of links that lead to no
    file, count after the files, which they never displace."""
    kept = first_license_names(names, LICENSE_FILES_MAX)
    kept += first_license_names(links, LICENSE_FILES_MAX - len(kept))
    count = len(names) + len(links)
    if len(kept) < count:
        warn_over_cap(
            log,
            _files_cap(subject),
            where,
            f"{count - len(kept)} of its {count} licence files not read",
            once=True,
            key=key,
            package=package,
        )
    return kept


def license_source_names(
    names: Iterable[str], archive: str, links: Iterable[str] = ()
) -> tuple[list[str], PastCap | None]:
    """The root-level *names*, and names of *links*, of the archive at *archive*
    that detection reads: ``CITATION.cff`` and ``codemeta.json`` by exact name,
    then :func:`pick_license_names`, up to the cap (:func:`within_files_cap`);
    and those past it (:func:`files_past_cap`)."""
    names, links = list(names), list(links)
    exact = [n for n in (CITATION_CFF, CODEMETA_JSON) if n in names or n in links]
    picked, linked = pick_license_names(names), pick_license_names(links)
    kept = within_files_cap(picked, Path(archive).name, key=archive, links=linked)
    return [*exact, *kept], files_past_cap([*picked, *linked], kept)


def _license_files(project_dir: Path) -> tuple[list[str], PastCap | None]:
    """The names of the licence files in *project_dir*, in priority order
    (see :func:`pick_license_names`), then of the links of such a name that lead
    to no file (:func:`~pitloom.extract._license_link.link_failures`), up to the
    cap on all (:func:`within_files_cap`); and those past it."""
    try:
        names = os.listdir(project_dir)
    except OSError:
        return [], None
    files = [n for n in names if os.path.isfile(os.path.join(project_dir, n))]
    picked = pick_license_names(files)
    linked = pick_license_names(link_failures(project_dir))
    shown, key = clone_path(project_dir) or str(project_dir), str(project_dir)
    kept = within_files_cap(picked, shown, subject="DIR", links=linked, key=key)
    return kept, files_past_cap([*picked, *linked], kept)


def find_license_files(project_dir: Path) -> list[Path]:
    """Return the licence files in *project_dir* in priority order, up to the
    cap (:func:`_license_files`)."""
    return [project_dir / name for name in _license_files(project_dir)[0]]


def decode_text(raw: bytes, errors: str = "strict") -> str:
    """*raw* as UTF-8 text with universal newlines, as
    :meth:`pathlib.Path.read_text` gives it.

    Raises:
        UnicodeDecodeError: *raw* is not UTF-8 and *errors* is ``"strict"``.
    """
    return raw.decode("utf-8", errors).replace("\r\n", "\n").replace("\r", "\n")


def _cff_value(raw: str) -> str:
    """The YAML scalar *raw* without its comment and quotes."""
    return re.sub(r"(?:^|\s)#.*", "", raw).strip().strip("\"'").strip()


def _license_from_citation_cff(raw: bytes) -> str | None:
    """Extract the ``license:`` field from ``CITATION.cff`` without a YAML
    dep: one id, or a list of them
    (:mod:`pitloom.core.licence_list`)."""
    try:
        text = decode_text(raw)
    except UnicodeDecodeError:
        return None
    key = re.search(r"^license:(.*)$", text, re.MULTILINE)
    if key is None:
        return None
    lines = [_cff_value(key.group(1))]
    for line in text[key.end() :].splitlines()[1:]:
        value = _cff_value(line)
        if value and not (line[0].isspace() or re.match(r"-\s", line)):
            break
        lines.append(value)
    lines = [line for line in lines if line]
    if lines and lines[0].startswith("["):
        items = " ".join(lines).partition("]")[0][1:].split(",")
    elif lines and re.match(r"-\s", lines[0]):
        items = [line[1:] for line in lines if re.match(r"-\s", line)]
    else:
        value = lines[0] if lines else ""
        ids = _choices(value)
        items = [value] if all(map(_looks_like_spdx_license_id, ids)) else []
    named = [one for item in items for one in _choices(_cff_value(item))]
    stated = [name for name in named if name not in ("", "~", "null")]
    return read_list("citation-cff", stated).joined


def _license_from_codemeta_json(
    raw: bytes, shown: str, place: str | None = None
) -> str | None:
    """The ``license`` field of the ``codemeta.json`` *raw*, named *shown*
    (:func:`~pitloom.extract._license_codemeta.codemeta_object`)."""
    data = codemeta_object(raw, shown, place)
    if data is None:
        return None
    value = data.get("license", "")
    if not isinstance(value, str) or not value:
        return None

    if _LOCATION_RE.match(value):
        candidate = value.rstrip("/").rsplit("/", 1)[-1]
        candidate = re.sub(r"\.(html|txt|md)$", "", candidate, flags=re.IGNORECASE)
        # An address may name its licence by more than its last part
        # (``.../LICENSE-2.0``, ``.../by/4.0/``).
        if resolve_value(candidate) is None and resolve_value(value) is not None:
            return value
        return candidate if _looks_like_spdx_license_id(candidate) else None

    named = all(map(_looks_like_spdx_license_id, value.split("/")))
    return value if named else None


class LicenseCandidate(NamedTuple):
    """One licence source to read: *value*, an id, an expression or a
    licence text; *origin*, where it was read
    (:class:`~pitloom.extract._license_entries.LicenceOrigin`); *file*, the
    file it was read from as a message names it (``LICENSE``,
    ``<archive>:LICENSE``, a ``RECORD`` entry)."""

    value: str
    origin: LicenceOrigin
    file: str


def candidate_licence(candidate: LicenseCandidate) -> StatedLicence:
    """*candidate* as a stated licence: a whole file, or the value of a key
    of one (``CITATION.cff``'s ``license``)."""
    source = candidate.origin.ref
    return StatedLicence(candidate.value, source, is_file=source.location is None)


def member_file(label: str, archive: str | None) -> str:
    """*label*, a project file, as a message names it: ``<archive>:<label>`` when
    from *archive*, ``<id>/<label>`` when that is a Hub page, else *label*."""
    if archive is None:
        return label
    repo = archive.removeprefix(f"{HUB_BASE_URL}/")
    return f"{repo}/{label}" if repo != archive else f"{archive}:{label}"


def license_candidates_from_members(
    members: Mapping[str, bytes],
    archive: str | None = None,
    *,
    project: PurePath | str | None = None,
    listed: Collection[str] = (),
) -> list[LicenseCandidate]:
    """Every licence source among *members* (:class:`LicenseCandidate`): a
    project root's files, by exact name, to their bytes (``CITATION.cff``,
    ``codemeta.json``, the licence files of :func:`pick_license_names`,
    those *listed* by the metadata too; other names are ignored). An empty or
    whitespace-only licence file gives no candidate. *archive* names the archive
    the members come from (``| File: <archive>`` in each source). *project*, the
    directory or archive they come from, tells one project's unreadable file
    from another's, so each is said once.

    See also: :func:`collect_license_candidates`, the directory adapter.
    """
    candidates: list[LicenseCandidate] = []

    cff = members.get(CITATION_CFF)
    cff_id = _license_from_citation_cff(cff) if cff is not None else None
    if cff_id:
        candidates.append(
            LicenseCandidate(
                cff_id,
                file_origin(CITATION_CFF, archive, field="license"),
                member_file(CITATION_CFF, archive),
            )
        )

    codemeta = members.get(CODEMETA_JSON)
    codemeta_file = member_file(CODEMETA_JSON, archive)
    place = None
    if project is not None:
        place = once_path(Path(project, CODEMETA_JSON))
    codemeta_id = (
        _license_from_codemeta_json(codemeta, codemeta_file, place)
        if codemeta is not None
        else None
    )
    if codemeta_id:
        candidates.append(
            LicenseCandidate(
                codemeta_id,
                file_origin(CODEMETA_JSON, archive, field="license"),
                codemeta_file,
            )
        )

    for name in pick_license_names(members, listed):
        if name in (CITATION_CFF, CODEMETA_JSON):
            continue  # read above, by their field
        text = decode_text(members[name], errors="replace")
        if text.strip():
            candidates.append(
                LicenseCandidate(
                    text, file_origin(name, archive), member_file(name, archive)
                )
            )

    return candidates


def _shown(path: Path, root: Path | None) -> str:
    """*path* as a warning names it: below *root* as spelled, relative to
    it (a project's ``LICENSE``); else as given, unless absolute (a
    directory of this machine's), then its name."""
    if root is not None and path.is_relative_to(root):
        return path.relative_to(root).as_posix()
    return project_relative_or_fallback(str(path), path.name)


def _read_capped(
    path: Path, root: Path | None, shown: str | None
) -> bytes | Unread | None:
    """*path*'s bytes as :func:`read_license_bytes` gives them, those of a Git
    LFS pointer too."""
    try:
        with path.open("rb") if root is None else open_inside(path, root) as fh:
            raw = fh.read(LICENSE_FILE_MAX_BYTES + 1)
    except OSError as exc:
        name = _shown(path, root) if shown is None else shown
        failure = link_failure(path) if is_missing_errno(exc) else exc
        return None if failure is None else say_unread(failure, name, once_path(path))
    if len(raw) > LICENSE_FILE_MAX_BYTES:
        warn_over_cap(
            log,
            LICENSE_FILE_CAP,
            _shown(path, root) if shown is None else shown,
            once=True,
            key=str(path),
        )
        return over_cap(LICENSE_FILE_CAP)
    return raw


def read_license_bytes(
    path: Path,
    root: Path | None = None,
    *,
    shown: str | None = None,
    say_pointer: bool = False,
) -> bytes | Unread | None:
    """*path*'s bytes, read no further than one byte past the cap; ``None``
    when it is absent, and why (:class:`~pitloom.extract._license_outcomes.\
Unread`) when it cannot be read or is over the cap. With *root*, a
    file not inside it (a symlink out) is not read
    (:func:`~pitloom.core.path_confine.open_inside`): its content is no
    part of the project. A file present but not read is warned about, once
    per file and process, named *shown* (default: below *root*, relative to
    it); a file over the cap is named the same way. A Git LFS pointer is no
    licence text: not read, with a ``DEBUG`` line only (one among the
    project's files is also in the run's one pointer warning), or, with
    *say_pointer*, the ``INFO:`` of a file shipped as one
    (``license-lfs-pointer``)."""
    raw = _read_capped(path, root, shown)
    pointer = parse_lfs_pointer(raw) if isinstance(raw, bytes) else None
    if pointer is not None:
        # Text standing in for a file not pulled: no licence text.
        name = _shown(path, root) if shown is None else shown
        if say_pointer:
            say_license_pointer(name, once=str(path), shipped=True)
        else:
            log_pointer_not_read(name, pointer)
        return POINTER
    return raw


def read_license_file(
    path: Path,
    root: Path | None = None,
    *,
    shown: str | None = None,
    say_pointer: bool = False,
) -> bytes | None:
    """:func:`read_license_bytes`, but ``None`` for every file not read."""
    raw = read_license_bytes(path, root, shown=shown, say_pointer=say_pointer)
    return raw if isinstance(raw, bytes) else None


class LicenceMembers(NamedTuple):
    """The licence sources of a project directory: the *members* read, name to
    bytes, and every file *tried*, with why each one not read was not."""

    members: dict[str, bytes]
    tried: LicenceFilesTried


def read_license_sources(
    project_dir: Path,
    *,
    place: str | None = None,
    bound: Callable[[Path], Path | None] | None = None,
) -> LicenceMembers:
    """The licence sources in *project_dir* (``CITATION.cff``, ``codemeta.json``
    and :func:`find_license_files`), as :func:`license_candidates_from_members`
    takes them. A source resolving outside *project_dir* (a symlink out) is not
    read (:func:`read_license_bytes`), nor a link that leads to no file, said by
    :func:`~pitloom.extract._license_link.say_unread`. A Git LFS pointer in place
    of one is said (``license-lfs-pointer``), once per file.

    With *place*, *project_dir* is a model's folder: its licence files alone,
    each named after *place* in a message, and outside the directory *bound*
    gives for its path not read (``None``: read wherever it is)."""
    members: dict[str, bytes] = {}
    of_model = place is not None
    kept, past = _license_files(project_dir)
    unread: dict[str, Unread] = {}
    names = kept if of_model else [CITATION_CFF, CODEMETA_JSON, *kept]
    for name in names:
        path = project_dir / name
        shown = f"{place}{name}" if of_model else None
        root = project_dir if bound is None else bound(path)
        raw = _read_capped(path, root, shown)
        if isinstance(raw, Unread):
            unread[name] = raw
        elif raw is not None and parse_lfs_pointer(raw) is not None:
            say_license_pointer(shown or name, once=str(path))
            unread[name] = POINTER
        elif raw is not None:
            members[name] = raw
    return LicenceMembers(members, tried_files(names, unread, past=past))


def read_license_members(project_dir: Path) -> dict[str, bytes]:
    """The licence sources in *project_dir* that were read, name to bytes
    (:func:`read_license_sources`)."""
    return read_license_sources(project_dir).members


def collect_license_candidates(project_dir: Path) -> list[LicenseCandidate]:
    """Every licence source in *project_dir*
    (:func:`license_candidates_from_members`)."""
    return license_candidates_from_members(
        read_license_members(project_dir), project=project_dir
    )
