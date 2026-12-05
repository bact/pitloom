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
(:func:`refuse_hostile`).

The manifest (one JSON line per file: shown path, kind, distribution
name and version, sha256, size) tells a later run whether its corpus is
the same (:func:`compare_manifests`, :func:`corpus_digest`).

See also: ``__main__.py`` (the runner), ``_sweep_files.py`` (what is
recorded for each file).
"""

from __future__ import annotations

import hashlib
import importlib.metadata
import json
import re
import tarfile
from collections.abc import Iterable, Iterator, Mapping
from dataclasses import asdict, dataclass
from pathlib import Path, PurePosixPath

#: Largest licence file read, as Pitloom's own readers cap it
#: (``pitloom.extract._license_detect.LICENSE_FILE_MAX_BYTES``; copied,
#: not imported: the harness reaches into nothing private).
MAX_BYTES = 256 * 1024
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


@dataclass(frozen=True)
class CorpusFile:
    """One licence file of the corpus. *shown* is its path as written in
    the manifest and in every record; *dist* and *version* name the
    installed distribution (``dist``) or are empty."""

    shown: str
    kind: str
    sha256: str
    size: int
    dist: str = ""
    version: str = ""


def refuse_hostile(path: Path | PurePosixPath | str) -> None:
    """Raise :class:`ValueError` for a path under the hostile model
    fixtures, however it is spelt (``..`` is not collapsed: a path that
    names the folder at all is refused)."""
    parts = tuple(
        part.casefold() for part in PurePosixPath(Path(path).as_posix()).parts
    )
    width = len(_HOSTILE)
    for start in range(len(parts) - width + 1):
        if parts[start : start + width] == _HOSTILE:
            raise ValueError(f"refused, a hostile fixture: {Path(path).as_posix()}")


def is_licence_name(name: str) -> bool:
    """Whether the file name *name* is a licence file's: a licence word
    (``LICENSE``, ``LICENCE``, ``COPYING``, ``COPYRIGHT``, ``NOTICE``)
    alone or set off by ``-``, ``_`` or ``.``, and no code or data
    suffix."""
    suffix = PurePosixPath(name).suffix.casefold()
    return suffix not in _NOT_TEXT and bool(_LICENCE_NAME.match(name))


def _entry(shown: str, kind: str, raw: bytes, **more: str) -> CorpusFile:
    return CorpusFile(shown, kind, hashlib.sha256(raw).hexdigest(), len(raw), **more)


def _read_capped(path: Path) -> bytes | None:
    """The bytes of *path*, or ``None`` when it is no regular file, is
    over :data:`MAX_BYTES` or cannot be read."""
    refuse_hostile(path)
    try:
        if not path.is_file() or path.stat().st_size > MAX_BYTES:
            return None
        return path.read_bytes()
    except OSError:
        return None


def _walk(folder: Path) -> Iterator[Path]:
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
            yield from _walk(child)
        elif child.is_file():
            yield child


def fixture_files(corpus_root: Path) -> Iterator[tuple[CorpusFile, bytes]]:
    """The licence files among the fixtures of *corpus_root*."""
    base = corpus_root / FIXTURES
    for path in _walk(base):
        relative = path.relative_to(corpus_root).as_posix()
        in_texts = path.parent.name == _TEXTS_DIR
        if in_texts and path.name in _TEXTS_DIR_OTHER:
            continue
        if not (in_texts or is_licence_name(path.name)):
            continue
        raw = _read_capped(path)
        if raw is not None:
            yield _entry(relative, "fixture", raw), raw


def sdist_files(corpus_root: Path) -> Iterator[tuple[CorpusFile, bytes]]:
    """The licence files inside the ``.tar.gz`` fixtures of *corpus_root*,
    read from the archive in memory (nothing is extracted to disk)."""
    for path in _walk(corpus_root / FIXTURES):
        if not path.name.endswith(".tar.gz"):
            continue
        relative = path.relative_to(corpus_root).as_posix()
        with tarfile.open(path, "r:gz") as archive:
            members = sorted(
                (m for m in archive.getmembers() if m.isfile()),
                key=lambda m: m.name,
            )
            for member in members:
                name = PurePosixPath(member.name).name
                if not is_licence_name(name) or member.size > MAX_BYTES:
                    continue
                handle = archive.extractfile(member)
                if handle is None:
                    continue
                with handle:
                    raw = handle.read(MAX_BYTES + 1)
                yield _entry(f"{relative}!{member.name}", "sdist", raw), raw


def _dist_licence_paths(files: Iterable[PurePosixPath]) -> list[PurePosixPath]:
    """The licence files among a distribution's recorded *files*: all of
    ``<x>.dist-info/licenses/``, and the licence-named files right in
    ``<x>.dist-info/``."""
    found = []
    for file in files:
        parts = file.parts
        if len(parts) < 2 or not parts[0].endswith(".dist-info"):
            continue
        under_licenses = len(parts) > 2 and parts[1] == "licenses"
        at_root = len(parts) == 2 and is_licence_name(parts[1])
        if under_licenses or at_root:
            found.append(file)
    return sorted(found)


def dist_files() -> Iterator[tuple[CorpusFile, bytes]]:
    """The licence files of every installed distribution, shown as
    ``site-packages/<x>.dist-info/...`` wherever the environment is."""
    seen: set[tuple[str, str]] = set()
    dists = sorted(
        importlib.metadata.distributions(),
        key=lambda d: (d.metadata["Name"] or "", d.version),
    )
    for dist in dists:
        name = dist.metadata["Name"] or ""
        if not name or (name, dist.version) in seen:
            continue
        seen.add((name, dist.version))
        recorded = [PurePosixPath(str(f)) for f in dist.files or ()]
        for file in _dist_licence_paths(recorded):
            raw = _read_capped(Path(str(dist.locate_file(file))))
            if raw is None:
                continue
            shown = f"site-packages/{file.as_posix()}"
            yield _entry(shown, "dist", raw, dist=name, version=dist.version), raw


def _part(corpus_root: Path, part: str) -> bytes:
    kind, _, rest = part.partition(":")
    if kind == "literal":
        return rest.encode("utf-8")
    if kind == "lines":
        first, last, path = rest.split(":", 2)
        lines = _part(corpus_root, path).splitlines(keepends=True)
        return b"".join(lines[int(first) - 1 : int(last)])
    refuse_hostile(part)
    archive, _, member = part.partition("!")
    if not member:
        return (corpus_root / archive).read_bytes()
    with tarfile.open(corpus_root / archive, "r:gz") as tar:
        handle = tar.extractfile(member)
        if handle is None:
            raise FileNotFoundError(part)
        with handle:
            return handle.read()


def build_text(corpus_root: Path, parts: Iterable[str]) -> bytes:
    """A text put together from *parts*, joined as they are: a fixture
    path under *corpus_root*, ``<sdist>!<member>``, ``literal:<text>``,
    or ``lines:<first>:<last>:<path or member>`` (those lines of it,
    counted from 1)."""
    return b"".join(_part(corpus_root, part) for part in parts)


def probe_files(
    corpus_root: Path, probes: Mapping[str, tuple[str, ...]]
) -> Iterator[tuple[CorpusFile, bytes]]:
    """The built texts *probes* (name to parts, :func:`build_text`), shown
    as ``probe/<name>``."""
    for name in sorted(probes):
        raw = build_text(corpus_root, probes[name])
        yield _entry(f"probe/{name}", "probe", raw), raw


def collect(
    corpus_root: Path, probes: Mapping[str, tuple[str, ...]] | None = None
) -> list[tuple[CorpusFile, bytes]]:
    """The whole corpus, sorted by shown path: the fixtures' files, the
    sdists', the installed distributions' and the built *probes*."""
    found = [
        *fixture_files(corpus_root),
        *sdist_files(corpus_root),
        *dist_files(),
        *probe_files(corpus_root, probes or {}),
    ]
    return sorted(found, key=lambda item: item[0].shown)


def manifest_lines(files: Iterable[CorpusFile]) -> list[str]:
    """The manifest of *files*: one JSON line each, keys sorted, in the
    order of the shown paths."""
    ordered = sorted(files, key=lambda f: f.shown)
    return [json.dumps(asdict(f), sort_keys=True) for f in ordered]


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
    ``added``, ``removed`` and ``changed`` (same path, other bytes), each
    sorted; all empty for the same corpus."""
    before = {json.loads(line)["shown"]: line for line in old}
    after = {json.loads(line)["shown"]: line for line in new}
    return {
        "added": sorted(set(after) - set(before)),
        "removed": sorted(set(before) - set(after)),
        "changed": sorted(k for k in set(before) & set(after) if before[k] != after[k]),
    }
