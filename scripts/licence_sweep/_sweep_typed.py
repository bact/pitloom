# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The typed licence modules run over real elements: every statement an
element makes about its licence, each read alone, and what they
conclude together.

Two kinds of element, one ``typed`` record each:

- each installed distribution (``typed:dist:<name> <version>``): its
  ``License-Expression``, its ``License``, its classifiers as the one
  value Pitloom joins them to, and each licence file the dependency
  route reads (Pitloom's own ``dist_license_files`` and
  ``read_dist_info_text``);
- each sdist fixture whose one folder holds a ``PKG-INFO``
  (``typed:sdist:<path under the fixtures>``): the same three values of
  ``PKG-INFO`` and each file a ``License-File`` value of it names,
  read from the archive in memory. That is not the file set 0.25.2
  reads for an sdist (the licence-named files at its root).

A statement that is ``None`` (no value, no text) is skipped; a listed
file with no text is named in ``no_text``. Nothing Pitloom writes reads
the typed modules: the records say what they would conclude, not what
an SBOM holds.

Runs in the swept tree's process (``_sweep_worker.py``): the modules
are that tree's, handed over as :class:`Typed`, so a tree that lacks a
field of the conclusion (``blocked_by``, ``left_out``) gives it empty.

See also: ``_sweep_typed_report.py`` (the summary and the before/after
of two trees), ``_sweep_corpus.py`` (the sdist fixtures),
``working-docs/implementation/licence-statements-typed-measure.md``.
"""

from __future__ import annotations

import email
import fnmatch
import importlib.metadata
import tarfile
import zlib
from collections.abc import Callable, Iterable, Iterator, Sequence
from dataclasses import dataclass
from functools import partial
from pathlib import Path, PurePosixPath
from typing import Any

from _sweep_corpus import FIXTURES, MAX_BYTES, SweepError, header, sdist_paths

# pylint: disable-next=wrong-import-order
from packaging.utils import canonicalize_name

Record = dict[str, Any]
#: A statement's source and what it says: label, path (a file's), text.
Said = tuple[str, "str | None", "str | None"]
#: An element not read yet: its label, and what gives its name and
#: statements (``None``: no element after all).
Pending = tuple[str, Callable[[], "tuple[str, list[Said]] | Skipped | None"]]

#: The metadata fields read as a statement each, in this order; the
#: classifiers follow as one value under :data:`CLASSIFIERS`.
FIELDS = ("License-Expression", "License")
CLASSIFIERS = "classifiers"
_DIGITS = 4


@dataclass(frozen=True)
class Skipped:
    """An element that has a ``PKG-INFO`` which is not read: the
    *reason* is named in a ``typed-skipped`` record, never dropped."""

    reason: str


@dataclass(frozen=True)
class Typed:
    """The swept tree's own functions: *read* is ``read_statement``,
    *source* ``StatementSource``, *conclude* ``conclude`` (the typed
    modules); *classifiers* is ``license_from_classifiers``, *files*
    ``dist_license_files`` and *text* ``read_dist_info_text`` (what
    0.25.2 reads a distribution with)."""

    read: Callable[..., Any]
    source: Callable[..., Any]
    conclude: Callable[..., Any]
    classifiers: Callable[[Iterable[str]], str | None]
    files: Callable[[Any, list[str]], list[Any]]
    text: Callable[[Any, Any], str | None]


def _statement(statement: Any) -> Record:
    similarity = statement.similarity
    return {
        "label": statement.label,
        "outcome": statement.outcome,
        "expression": statement.expression,
        "candidates": list(statement.candidates),
        "similarity": None if similarity is None else round(similarity, _DIGITS),
    }


def _conclusion(conclusion: Any) -> Record:
    blocked = getattr(conclusion, "blocked_by", None) or ()
    # A tree before 7.2a names one statement, as a string.
    blocked = blocked if isinstance(blocked, str) else ", ".join(blocked)
    return {
        "expression": conclusion.expression,
        "rule": conclusion.rule,
        "reason": conclusion.reason,
        "blocked_by": blocked or None,
        "left_out": list(getattr(conclusion, "left_out", ())),
    }


def typed_record(typed: Typed, label: str, name: str, said: Sequence[Said]) -> Record:
    """The record of one element: *label* is its id, *name* its name
    and version, *said* its statements in order. Each is read alone;
    one with no text is skipped (a file's is named in ``no_text``)."""
    statements = []
    no_text = []
    for source, path, text in said:
        read = typed.read(text, typed.source(source, path))
        if read is not None:
            statements.append(read)
        elif path is not None:
            no_text.append(source)
    return {
        "record": "typed",
        "id": label,
        "kind": label.split(":")[1],
        "name": name,
        "statements": [_statement(s) for s in statements],
        "no_text": no_text,
        "conclusion": _conclusion(typed.conclude(statements)),
    }


def skipped_record(label: str, skipped: Skipped) -> Record:
    """The record of an element left unread, with the reason."""
    return {
        "record": "typed-skipped",
        "id": label,
        "kind": label.split(":")[1],
        "reason": skipped.reason,
    }


def _metadata_said(typed: Typed, metadata: Any) -> list[Said]:
    """The three metadata statements of *metadata* (an
    :class:`email.message.Message` or an installed distribution's):
    an absent field has no text."""
    said: list[Said] = [
        (name, None, str(metadata[name]) if name in metadata else None)
        for name in FIELDS
    ]
    names = [str(c) for c in metadata.get_all("Classifier") or []]
    return [*said, (CLASSIFIERS, None, typed.classifiers(names))]


def _wanted(label: str, only: Sequence[str]) -> bool:
    return any(fnmatch.fnmatchcase(label, pattern) for pattern in only)


def _dist_made(typed: Typed, dist: Any, shown: str) -> tuple[str, list[Said]]:
    metadata = dist.metadata
    said = _metadata_said(typed, metadata)
    listed = [str(v) for v in metadata.get_all("License-File") or []]
    for entry in typed.files(dist, listed):
        said.append((str(entry), str(entry), typed.text(entry, dist)))
    return shown, said


def installed_elements(
    typed: Typed, dists: Iterable[Any] | None = None
) -> Iterator[Pending]:
    """Each distribution of *dists* (default: the installed ones), by
    name (PEP 503) and version, each once, as ``typed:dist:<name> <version>``."""
    found = dists if dists is not None else importlib.metadata.distributions()
    named = sorted(
        ((header(d.metadata, "Name"), header(d.metadata, "Version"), d) for d in found),
        key=lambda item: (canonicalize_name(item[0]), item[1], item[0]),
    )
    seen: set[tuple[str, str]] = set()
    for name, version, dist in named:
        key = (canonicalize_name(name), version)
        if not name or key in seen:
            continue
        seen.add(key)
        shown = f"{name} {version}"
        yield f"typed:dist:{shown}", partial(_dist_made, typed, dist, shown)


def _member_text(archive: tarfile.TarFile, name: str) -> str | None:
    """The text of the member *name*; ``None`` when it is absent, no
    regular file or over the cap."""
    try:
        member = archive.getmember(name)
    except KeyError:
        return None
    handle = None
    if member.isfile() and member.size <= MAX_BYTES:
        handle = archive.extractfile(member)
    if handle is None:
        return None
    with handle:
        return handle.read(MAX_BYTES + 1).decode("utf-8", "replace")


def _pkg_info(archive: tarfile.TarFile, name: str) -> str | Skipped:
    """The text of the ``PKG-INFO`` *name*, or why it is not read: a
    link, no regular file, or over the cap."""
    member = archive.getmember(name)
    if member.issym() or member.islnk():
        return Skipped("PKG-INFO is a link")
    if not member.isfile():
        return Skipped("PKG-INFO is no regular file")
    if member.size > MAX_BYTES:
        return Skipped(f"PKG-INFO is over the cap of {MAX_BYTES} bytes")
    return _member_text(archive, name) or ""


def _sdist_said(
    typed: Typed, path: Path, relative: str
) -> tuple[str, list[Said]] | Skipped | None:
    """The name and the statements of the sdist at *path*; ``None``
    when its one folder holds no ``PKG-INFO``, :class:`Skipped` when
    that is not read. A ``License-File`` value repeated is read once
    (the paths as written).

    Raises:
        SweepError: the fixture is no readable archive.
    """
    try:
        with tarfile.open(path, "r:gz") as archive:
            roots = sorted(
                m.name
                for m in archive.getmembers()
                if PurePosixPath(m.name).name == "PKG-INFO"
                and len(PurePosixPath(m.name).parts) == 2
            )
            info = _pkg_info(archive, roots[0]) if roots else None
            if info is None or isinstance(info, Skipped):
                return info
            metadata: Any = email.message_from_string(info)
            said = _metadata_said(typed, metadata)
            top = PurePosixPath(roots[0]).parent
            values = dict.fromkeys(
                str(v) for v in metadata.get_all("License-File") or []
            )
            for value in values:
                text = _member_text(archive, (top / value).as_posix())
                said.append((value, value, text))
    except (tarfile.TarError, OSError, EOFError, zlib.error) as exc:
        raise SweepError(
            f"cannot read the sdist {relative}: {type(exc).__name__}"
        ) from exc
    return f"{header(metadata, 'Name')} {header(metadata, 'Version')}", said


def sdist_elements(typed: Typed, corpus_root: Path) -> Iterator[Pending]:
    """Each sdist fixture of *corpus_root* (the harness's own list,
    never the hostile fixtures), as ``typed:sdist:<path under the
    fixtures>``; one with no ``PKG-INFO`` gives no record."""
    for path in sdist_paths(corpus_root):
        relative = path.relative_to(corpus_root / FIXTURES).as_posix()
        yield f"typed:sdist:{relative}", partial(_sdist_said, typed, path, relative)


def typed_records(
    typed: Typed,
    pending: Iterable[Pending],
    only: Sequence[str] = ("*",),
    shard: tuple[int, int] = (0, 1),
) -> list[Record]:
    """The records of the elements of *pending* whose label matches one
    of *only* (:mod:`fnmatch` patterns) and whose place among those is
    in *shard* (index, count): chosen before anything of the element is
    read."""
    index, count = shard
    wanted = [item for item in pending if _wanted(item[0], only)]
    records = []
    for label, make in wanted[index::count]:
        made = make()
        if isinstance(made, Skipped):
            records.append(skipped_record(label, made))
        elif made is not None:
            records.append(typed_record(typed, label, made[0], made[1]))
    return records
