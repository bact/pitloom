# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Run one old release of Pitloom, taken from the clone with ``git archive``.

The old source runs in a subprocess, with its ``src`` on ``PYTHONPATH``. Its
third-party dependencies are those of the current environment, so: the
installed distributions that a fixture declares are hidden from it, the
LicenseID version it records and its random ids are fixed, the creation time
is ``SOURCE_DATE_EPOCH`` and it runs offline.

See also: :mod:`scripts.old_form_corpus`.
"""

from __future__ import annotations

import io
import os
import sys
import tarfile
from pathlib import Path

# By name, so that a test patches them here and not for every module.
from subprocess import CompletedProcess, TimeoutExpired, run

REPO_ROOT = Path(__file__).resolve().parents[2]

#: 2026-01-01T00:00:00Z.
EPOCH = "1767225600"

#: Git variables that would point ``git`` at another repository.
_GIT_REDIRECTS = ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE")


class CorpusError(Exception):
    """The corpus cannot be made: one line saying why."""


# Runs before the old Pitloom is imported. argv: the old ``src`` directory, a
# seed for the random ids (``loom.run()`` makes its document id with
# ``uuid4``), then "-m" and ``loom`` arguments, or a script to run.
_LAUNCHER = """
import importlib.metadata as metadata
import itertools
import runpy
import sys
import uuid

src, seed, *args = sys.argv[1:]
del sys.path[0]
hidden = {"certifi", "idna", "six"}
fixed = {"licenseid": "0.10.4"}
from_name = metadata.Distribution.from_name.__func__
version = metadata.version
count = itertools.count()


def seeded_uuid():
    name = uuid.uuid5(uuid.NAMESPACE_URL, f"{seed}/{next(count)}")
    return uuid.UUID(bytes=name.bytes, version=4)


uuid.uuid4 = seeded_uuid


def only_known(cls, name):
    if name.lower() in hidden:
        raise metadata.PackageNotFoundError(name)
    return from_name(cls, name)


metadata.Distribution.from_name = classmethod(only_known)
metadata.version = lambda name: fixed.get(name) or version(name)

import pitloom

if not pitloom.__file__.startswith(src):
    sys.exit("old Pitloom not imported: " + pitloom.__file__)
if args[0] == "-m":
    sys.argv = ["loom", *args[1:]]
    runpy.run_module("pitloom", run_name="__main__")
else:
    sys.argv = args
    runpy.run_path(args[0], run_name="__main__")
"""


def _git(*args: str) -> CompletedProcess[bytes]:
    env = {k: v for k, v in os.environ.items() if k not in _GIT_REDIRECTS}
    try:
        return run(
            ["git", "-C", str(REPO_ROOT), *args],
            capture_output=True,
            check=False,
            env=env,
            timeout=600,
        )
    except (OSError, TimeoutExpired) as error:
        raise CorpusError(f"git {args[0]} did not run: {error}") from error


def extract(ref: str, dest: Path) -> Path:
    """The ``src`` directory of *ref*, extracted into *dest*."""
    if _git("cat-file", "-e", f"{ref}^{{commit}}").returncode:
        raise CorpusError(
            f"ref {ref} is not in this clone; fetch it with its history "
            "(git fetch --tags origin, with --unshallow for a shallow clone)"
        )
    archive = _git("archive", "--format=tar", ref, "src")
    if archive.returncode:
        raise CorpusError(f"git archive of {ref} failed: {_last(archive.stderr)}")
    with tarfile.open(fileobj=io.BytesIO(archive.stdout)) as tar:
        if hasattr(tarfile, "data_filter"):
            tar.extractall(dest, filter="data")
        else:
            tar.extractall(dest)  # nosec B202 -- our own repository
    return dest / "src"


def _last(stderr: bytes) -> str:
    """The last line of *stderr*."""
    lines = stderr.decode(errors="replace").strip().splitlines()
    return lines[-1] if lines else "no message"


def _environment(src: Path) -> dict[str, str]:
    dropped = ("PYTHON", "PITLOOM_", "GITHUB_", "SOURCE_DATE_EPOCH", *_GIT_REDIRECTS)
    env = {k: v for k, v in os.environ.items() if not k.startswith(dropped)}
    env.update(
        PYTHONPATH=str(src),
        PYTHONHASHSEED="0",
        PYTHONUTF8="1",
        PYTHONDONTWRITEBYTECODE="1",
        SOURCE_DATE_EPOCH=EPOCH,
    )
    return env


def run_release(src: Path, work: Path, seed: str, args: tuple[str, ...]) -> bytes:
    """``out.json`` as *args*, run in *work* by the release at *src*, wrote it."""
    try:
        done = run(
            [sys.executable, "-c", _LAUNCHER, str(src), seed, *args],
            cwd=work,
            env=_environment(src),
            capture_output=True,
            check=False,
            timeout=600,
        )
    except (OSError, TimeoutExpired) as error:
        raise CorpusError(f"{seed} did not run: {error}") from error
    if done.returncode:
        raise CorpusError(
            f"{seed} failed with status {done.returncode}: {_last(done.stderr)}"
        )
    try:
        return (work / "out.json").read_bytes()
    except OSError as error:
        raise CorpusError(f"{seed} wrote no out.json: {error}") from error
