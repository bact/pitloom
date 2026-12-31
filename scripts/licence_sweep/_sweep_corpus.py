# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The licence-file corpus of the sweep, and its manifest.

Four sources, each file with a path that is shown the same on every
machine: the licence files among the test fixtures (``fixture``), those
of the installed distributions (``dist``: everything under
``.dist-info/licenses/`` and the licence-named files of ``.dist-info``
itself), those inside the sdist fixtures (``sdist``) and texts built
from them (``probe``, ``_sweep_probes.py``). Nothing under
``tests/fixtures/aimodels/hostile/`` is listed, opened or looked at
(:func:`refuse_hostile`, :func:`walk`).

The manifest (one JSON line per file: shown path, kind, distribution
name and version, sha256, size) tells a later run whether its corpus is
the same (:func:`compare_manifests`, :func:`corpus_digest`). A file that
is over the cap or cannot be read is listed too, as skipped with its
reason and no digest: the cap bounds reading, never reporting.

See also: ``__main__.py`` (the runner), ``_sweep_files.py`` (what is
recorded for each file).
"""

from __future__ import annotations

import hashlib
import importlib.metadata
import json
import posixpath
import re
import tarfile
import zlib
from collections.abc import Iterable, Iterator, Mapping
from dataclasses import asdict, dataclass
from pathlib import Path, PurePosixPath
from typing import Any

#: Largest licence file read, as Pitloom's own readers cap it
#: (``pitloom.extract._license_detect.LICENSE_FILE_MAX_BYTES``; a copy,
#: so that listing the corpus imports no ``pitloom``; a test compares
#: the two).
MAX_BYTES = 1024 * 1024
#: The names Pitloom's project route reads at a project's root
#: (``pitloom.extract._license_detect.pick_license_names``; a copy, a
#: test compares the two), any case.
PROJECT_STEMS = ("LICENSE", "LICENCE", "COPYING", "COPYRIGHT")
PROJECT_SUFFIXES = ("", ".txt", ".rst", ".md")
FIXTURES = PurePosixPath("tests/fixtures")
_HOSTILE = ("tests", "fixtures", "aimodels", "hostile")
_LICENCE_NAME = re.compile(
    r"^(?:.*[-_.])?(?:licen[sc]es?|copying|copyright|notice)(?:[-_.].*)?$",
    re.IGNORECASE,
)
#: Suffixes of code and data that carry a licence word in their name
#: (``licenses.json``, ``license.py``) and are no licence file.
_NOT_TEXT = frozenset(
    ".py .pyc .pyi .json .toml .yaml .yml .html .js .css .cfg .ini .xml "
    ".csv .tsv .typed .png .svg".split()
)
#: The fixture folder whose every file, but these two, is a licence text.
_TEXTS_DIR = "license-texts"
_TEXTS_DIR_OTHER = frozenset({"README.md", "expected.json"})


class SweepError(RuntimeError):
    """The sweep itself failed (a worker died, the wrong ``pitloom`` ran,
    a fixture cannot be read)."""


class HostilePath(SweepError, ValueError):
    """A path under the hostile model fixtures was asked for."""


@dataclass(frozen=True)
class CorpusFile:
    """One licence file of the corpus. *shown* is its path as written in
    the manifest and in every record; *dist* and *version* name the
    installed distribution (``dist``) or are empty. *skipped*: why the
    file was not read (then *sha256* is empty and *size* is what the
    file system or the archive states, ``-1`` when unknown). *listed*:
    the place of an installed file among its distribution's
    ``License-File`` fields, from 0 (the order the dependency route
    reads them in); ``-2`` for a file no field names where the
    distribution has such fields (the route then reads the named files
    alone); ``-1`` where it has none, and for any other kind.
    *claims*: whether the Core Metadata of an installed file's
    distribution names a licence at all (:func:`claims_licence`)."""

    shown: str
    kind: str
    sha256: str
    size: int
    dist: str = ""
    version: str = ""
    skipped: str = ""
    listed: int = -1
    claims: bool = True


def refuse_hostile(path: Path | PurePosixPath | str) -> None:
    """Raise :class:`HostilePath` for a path under the hostile model
    fixtures, however it is spelt: as written (a path that names the
    folder at all is refused) and with its ``..`` collapsed."""
    shown = Path(path).as_posix()
    width = len(_HOSTILE)
    for spelling in (shown, posixpath.normpath(shown)):
        parts = tuple(part.casefold() for part in PurePosixPath(spelling).parts)
        for start in range(len(parts) - width + 1):
            if parts[start : start + width] == _HOSTILE:
                raise HostilePath(f"refused, a hostile fixture: {shown}")


def on_project_route(shown: str, kind: str) -> bool:
    """Whether Pitloom's project route would read the corpus file
    *shown* by its name (:data:`PROJECT_STEMS` with
    :data:`PROJECT_SUFFIXES`) and only at a root: of the sdist's one
    folder for a member of an sdist; right in ``.dist-info`` or its
    ``licenses/`` for an installed file (where the project's own root
    files land). Any other file is read on the dependency route alone,
    as a ``License-File``."""
    member = shown.rpartition("!")[2]
    name = PurePosixPath(member).name.casefold()
    names = {(s + x).casefold() for s in PROJECT_STEMS for x in PROJECT_SUFFIXES}
    at_root = True
    if kind == "sdist":
        at_root = len(PurePosixPath(member).parts) == 2
    elif kind == "dist":
        at_root = at_dist_top(shown)
    return name in names and at_root


def at_dist_top(shown: str) -> bool:
    """Whether the installed file *shown* is right in its ``.dist-info``
    or right in that folder's ``licenses/``: not a bundled part's file
    deeper down."""
    under = shown.partition(".dist-info/")[2]
    return bool(under) and "/" not in under.removeprefix("licenses/")


def is_licence_name(name: str) -> bool:
    """Whether the file name *name* is a licence file's: a licence word
    (``LICENSE``, ``LICENCE``, ``COPYING``, ``COPYRIGHT``, ``NOTICE``)
    alone or set off by ``-``, ``_`` or ``.``, and no code or data
    suffix."""
    suffix = PurePosixPath(name).suffix.casefold()
    return suffix not in _NOT_TEXT and bool(_LICENCE_NAME.match(name))


Found = tuple[CorpusFile, bytes]


def _entry(shown: str, kind: str, raw: bytes, **more: Any) -> Found:
    digest = hashlib.sha256(raw).hexdigest()
    return CorpusFile(shown, kind, digest, len(raw), **more), raw


def _over_cap(size: int) -> str:
    return f"over the cap of {MAX_BYTES} bytes" if size > MAX_BYTES else ""


def _read_capped(shown: str, kind: str, path: Path, **more: Any) -> Found | None:
    """The corpus file at *path* with its bytes; with no bytes and a
    reason when it is over :data:`MAX_BYTES` or cannot be read; ``None``
    when it is no regular file."""
    refuse_hostile(path)
    try:
        if not path.is_file():
            return None
        size = path.stat().st_size
        if _over_cap(size):
            return CorpusFile(
                shown, kind, "", size, skipped=_over_cap(size), **more
            ), b""
        return _entry(shown, kind, path.read_bytes(), **more)
    except OSError as exc:
        reason = f"cannot be read: {type(exc).__name__}"
        return CorpusFile(shown, kind, "", -1, skipped=reason, **more), b""


def walk(folder: Path) -> Iterator[Path]:
    """Every file under *folder*, sorted, never entering the hostile
    fixtures (the folder is not listed)."""
    for child in sorted(folder.iterdir(), key=lambda p: p.name):
        try:
            refuse_hostile(child)
        except ValueError:
            continue
        if child.is_symlink():
            continue
        if child.is_dir():
            yield from walk(child)
        elif child.is_file():
            yield child


def fixture_files(corpus_root: Path) -> Iterator[Found]:
    """The licence files among the fixtures of *corpus_root*."""
    base = corpus_root / FIXTURES
    for path in walk(base):
        relative = path.relative_to(corpus_root).as_posix()
        in_texts = path.parent.name == _TEXTS_DIR
        if in_texts and path.name in _TEXTS_DIR_OTHER:
            continue
        if not (in_texts or is_licence_name(path.name)):
            continue
        found = _read_capped(relative, "fixture", path)
        if found is not None:
            yield found


def sdist_paths(corpus_root: Path) -> list[Path]:
    """The ``.tar.gz`` fixtures of *corpus_root*, sorted; none from the
    hostile fixtures, whose folder is not listed (:func:`walk`)."""
    return [p for p in walk(corpus_root / FIXTURES) if p.name.endswith(".tar.gz")]


def _sdist_members(path: Path, relative: str) -> Iterator[Found]:
    with tarfile.open(path, "r:gz") as archive:
        members = sorted(
            (m for m in archive.getmembers() if m.isfile()), key=lambda m: m.name
        )
        for member in members:
            if not is_licence_name(PurePosixPath(member.name).name):
                continue
            shown = f"{relative}!{member.name}"
            handle = None if _over_cap(member.size) else archive.extractfile(member)
            if handle is None:
                reason = _over_cap(member.size) or "cannot be read: no data"
                yield CorpusFile(shown, "sdist", "", member.size, skipped=reason), b""
                continue
            with handle:
                yield _entry(shown, "sdist", handle.read(MAX_BYTES + 1))


def sdist_files(corpus_root: Path) -> Iterator[Found]:
    """The licence files inside the ``.tar.gz`` fixtures of *corpus_root*,
    read from the archive in memory (nothing is extracted to disk).

    Raises:
        SweepError: a fixture is no readable archive.
    """
    for path in sdist_paths(corpus_root):
        relative = path.relative_to(corpus_root).as_posix()
        try:
            yield from _sdist_members(path, relative)
        except (tarfile.TarError, OSError, EOFError, zlib.error) as exc:
            raise SweepError(
                f"cannot read the sdist {relative}: {type(exc).__name__}"
            ) from exc


def listed_paths(
    files: Iterable[PurePosixPath], license_files: Iterable[str]
) -> dict[PurePosixPath, int]:
    """The recorded *files* the ``License-File`` values *license_files*
    name, each to the place of its first value: for a value,
    ``<x>.dist-info/licenses/<value>``, else ``<x>.dist-info/<value>``
    (as Pitloom's ``dist_license_files`` looks them up; a test compares
    the two)."""
    recorded = {file.as_posix() for file in files}
    heads = {f.split("/", 1)[0] for f in recorded if "/" in f}
    tops = sorted(head for head in heads if head.endswith(".dist-info"))
    found: dict[PurePosixPath, int] = {}
    for place, value in enumerate(license_files):
        for path in (
            (f"{tops[0]}/licenses/{value}", f"{tops[0]}/{value}") if tops else ()
        ):
            if path in recorded and "\x00" not in value:
                found.setdefault(PurePosixPath(path), place)
                break
    return found


def dist_licence_paths(
    files: Iterable[PurePosixPath], listed: Iterable[PurePosixPath] = ()
) -> list[PurePosixPath]:
    """The licence files among a distribution's recorded *files*: all of
    ``<x>.dist-info/licenses/``, the licence-named files right in
    ``<x>.dist-info/``, and those of *listed* (named by a
    ``License-File`` field, whatever their name)."""
    found = set(listed)
    for file in files:
        parts = file.parts
        if len(parts) < 2 or not parts[0].endswith(".dist-info"):
            continue
        under_licenses = len(parts) > 2 and parts[1] == "licenses"
        at_root = len(parts) == 2 and is_licence_name(parts[1])
        if under_licenses or at_root:
            found.add(file)
    return sorted(found)


def claims_licence(metadata: Any) -> bool:
    """Whether the Core Metadata *metadata* names a licence at all: a
    ``License-Expression`` or ``License`` value that is not blank,
    ``UNKNOWN`` or ``NOASSERTION``, or a ``License ::`` classifier
    with a name after it (``License :: OSI Approved`` alone is a
    category).
    Where it names none, an id Pitloom declares is its file's, and the
    SBOM does not say so."""
    fields = ("License-Expression", "License")
    values = [metadata[name] for name in fields if name in metadata]
    weak = ("", "UNKNOWN", "NOASSERTION")
    return any(
        isinstance(v, str) and v.strip().upper() not in weak for v in values
    ) or any(
        parts[0] == "License" and parts[-1] not in ("", "License", "OSI Approved")
        for parts in (
            [part.strip() for part in str(c).split("::")]
            for c in metadata.get_all("Classifier") or ()
        )
    )


def header(metadata: importlib.metadata.PackageMetadata, name: str) -> str:
    """The first *name* header of *metadata*, empty when it has none
    (the subscript of a missing one is deprecated)."""
    return str(metadata[name]) if name in metadata else ""


def dist_files() -> Iterator[Found]:
    """The licence files of every installed distribution, shown as
    ``site-packages/<x>.dist-info/...`` wherever the environment is."""
    seen: set[tuple[str, str]] = set()
    named = sorted(
        (
            (header(d.metadata, "Name"), header(d.metadata, "Version"), d)
            for d in importlib.metadata.distributions()
        ),
        key=lambda found: found[:2],
    )
    for name, version, dist in named:
        if not name or (name, version) in seen:
            continue
        seen.add((name, version))
        recorded = [
            PurePosixPath(PurePosixPath(f).as_posix()) for f in dist.files or ()
        ]
        fields = dist.metadata.get_all("License-File") or []
        listed = listed_paths(recorded, fields)
        for file in dist_licence_paths(recorded, listed):
            found = _read_capped(
                f"site-packages/{file.as_posix()}",
                "dist",
                Path(str(dist.locate_file(file))),
                dist=name,
                version=version,
                listed=listed.get(file, -2 if fields else -1),
                claims=claims_licence(dist.metadata),
            )
            if found is not None:
                yield found


def _fixture_part(corpus_root: Path, part: str) -> bytes:
    """At most :data:`MAX_BYTES` + 1 bytes of a fixture file or of a
    member of an sdist fixture."""
    archive, _, member = part.partition("!")
    if not member:
        with (corpus_root / archive).open("rb") as file:
            return file.read(MAX_BYTES + 1)
    with tarfile.open(corpus_root / archive, "r:gz") as tar:
        handle = tar.extractfile(member)
        if handle is None:
            raise FileNotFoundError(part)
        with handle:
            return handle.read(MAX_BYTES + 1)


def _part(corpus_root: Path, part: str) -> bytes:
    kind, _, rest = part.partition(":")
    if kind == "literal":
        return rest.encode("utf-8")
    if kind == "lines":
        first, last, path = rest.split(":", 2)
        lines = _part(corpus_root, path).splitlines(keepends=True)
        return b"".join(lines[int(first) - 1 : int(last)])
    refuse_hostile(part)
    try:
        raw = _fixture_part(corpus_root, part)
    except (tarfile.TarError, OSError, EOFError, KeyError, zlib.error) as exc:
        raise SweepError(f"cannot read {part}: {type(exc).__name__}") from exc
    if len(raw) > MAX_BYTES:
        raise SweepError(f"cannot build a text from {part}: {_over_cap(len(raw))}")
    return raw


def build_text(corpus_root: Path, parts: Iterable[str]) -> bytes:
    """A text put together from *parts*, joined as they are: a fixture
    path under *corpus_root*, ``<sdist>!<member>``, ``literal:<text>``,
    or ``lines:<first>:<last>:<path or member>`` (those lines of it,
    counted from 1).

    Raises:
        HostilePath: a part names the hostile fixtures.
        SweepError: a part cannot be read or is over :data:`MAX_BYTES`.
    """
    return b"".join(_part(corpus_root, part) for part in parts)


def probe_files(
    corpus_root: Path, probes: Mapping[str, tuple[str, ...]]
) -> Iterator[Found]:
    """The built texts *probes* (name to parts, :func:`build_text`), shown
    as ``probe/<name>``."""
    for name in sorted(probes):
        yield _entry(f"probe/{name}", "probe", build_text(corpus_root, probes[name]))


def collect(
    corpus_root: Path, probes: Mapping[str, tuple[str, ...]] | None = None
) -> list[Found]:
    """The whole corpus, sorted by shown path: the fixtures' files, the
    sdists', the installed distributions' and the built *probes*."""
    found = [
        *fixture_files(corpus_root),
        *sdist_files(corpus_root),
        *dist_files(),
        *probe_files(corpus_root, probes or {}),
    ]
    return sorted(found, key=lambda item: item[0].shown)


def _kept(key: str, value: object) -> bool:
    """Whether a manifest line holds *key*: ``skipped``, ``listed`` and
    ``claims`` only where they say something."""
    said = {"skipped": bool(value), "listed": value != -1, "claims": not value}
    return said.get(key, True)


def manifest_lines(files: Iterable[CorpusFile]) -> list[str]:
    """The manifest of *files*: one JSON line each, keys sorted, in the
    order of the shown paths; ``skipped`` only on a file that was not
    read."""
    ordered = sorted(files, key=lambda f: f.shown)
    return [
        json.dumps({k: v for k, v in asdict(f).items() if _kept(k, v)}, sort_keys=True)
        for f in ordered
    ]


def skipped_lines(lines: Iterable[str]) -> list[str]:
    """``<shown>: <reason>`` for each file of the manifest *lines* that
    was not read."""
    entries = (json.loads(line) for line in lines)
    return [f"{e['shown']}: {e['skipped']}" for e in entries if e.get("skipped")]


def corpus_digest(lines: Iterable[str]) -> str:
    """One sha256 over the manifest *lines*: equal for an equal corpus."""
    digest = hashlib.sha256()
    for line in sorted(lines):
        digest.update(line.encode("utf-8") + b"\n")
    return digest.hexdigest()


def kind_digests(lines: Iterable[str]) -> dict[str, tuple[int, str]]:
    """For each kind of file in the manifest *lines*: how many, and their
    :func:`corpus_digest`. The ``dist`` files follow the environment;
    the others are the repository's and the same on every machine."""
    by_kind: dict[str, list[str]] = {}
    for line in lines:
        by_kind.setdefault(json.loads(line)["kind"], []).append(line)
    return {
        kind: (len(found), corpus_digest(found))
        for kind, found in sorted(by_kind.items())
    }


def read_manifest(path: Path) -> list[str]:
    """The non-empty lines of the manifest at *path*."""
    text = path.read_bytes().decode("utf-8")
    return [line for line in text.splitlines() if line.strip()]


def compare_manifests(old: Iterable[str], new: Iterable[str]) -> dict[str, list[str]]:
    """How the corpus of *new* differs from *old*: the shown paths
    ``added``, ``removed`` and ``changed`` (same path, another line:
    other bytes, or another place or claim of its distribution), each
    sorted; all empty for the same corpus."""
    before = {json.loads(line)["shown"]: line for line in old}
    after = {json.loads(line)["shown"]: line for line in new}
    return {
        "added": sorted(set(after) - set(before)),
        "removed": sorted(set(before) - set(after)),
        "changed": sorted(k for k in set(before) & set(after) if before[k] != after[k]),
    }
