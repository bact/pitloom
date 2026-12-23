# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Make the probe corpus of old-form input, ``tests/fixtures/old-forms/``.

Usage::

    python -m scripts.old_form_corpus --write
    python -m scripts.old_form_corpus --check

``--check`` exits 1 when the committed files differ from what the script
makes, and 2 when it cannot run (a ref is not in the clone).

Each old release is taken with ``git archive`` into a temporary directory
and run in a subprocess, with its ``src`` on ``PYTHONPATH``, on copies of
the fixtures named below. Its third-party dependencies are those of the
current environment, so: the installed distributions that a fixture
declares are hidden from it, the LicenseID version it records and its
random ids are fixed, the creation time is ``SOURCE_DATE_EPOCH`` and it
runs offline.

Run it from the root of a clone that holds both refs.

See also: ``tests/fixtures/old-forms/README.md`` (what the corpus holds),
``tests/scripts/test_old_form_corpus.py`` (what today's merge does with it).
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
from collections.abc import Callable
from pathlib import Path
from typing import Any, NamedTuple

REPO_ROOT = Path(__file__).resolve().parents[1]
FIXTURES = REPO_ROOT / "tests" / "fixtures"
CORPUS = FIXTURES / "old-forms"
MANIFEST = "manifest.json"

#: Directory name in the corpus to the ref that writes its files.
#: ``step-2`` is the merge of PR 705, the last of wiring step 2: a
#: ``fields/2`` statement holds typed claims for content facts and source
#: outcomes, and every area that steps 3 to 7 wire later is still in its
#: ``legacy`` map.
REFS = {
    "v0.25.2": "v0.25.2",
    "step-2": "88edb03115d46d27ca4a122b8189d811ccc9857b",
}

#: 2026-01-01T00:00:00Z.
EPOCH = "1767225600"

#: A clearly fake credential, for the hand-edited files.
FAKE_URL = "https://user:not-a-secret@example.org/model.bin"

_CARD = """---
license: apache-2.0
language:
- en
pipeline_tag: text-generation
library_name: transformers
tags:
- fixture
datasets:
- roneneldan/TinyStories
base_model: microsoft/phi-1_5
base_model_relation: finetune
---
# Probe model
"""

_TRAIN = """from pitloom import loom

with loom.run("out.json"):
    loom.set_model("probe-model", path="model.safetensors")
    loom.set_model_hyperparameters({"learning_rate": "0.1"})
    loom.add_dataset("train.txt", croissant="full.json")
"""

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


def _project(work: Path) -> None:
    shutil.copytree(
        FIXTURES / "projects" / "dependency-pin-conflict",
        work / "project",
        ignore=shutil.ignore_patterns("__pycache__"),
    )


def _weights(work: Path) -> None:
    source = FIXTURES / "aimodels" / "safetensors" / "phi-tiny-random.safetensors"
    shutil.copyfile(source, work / "model.safetensors")


def _model(work: Path) -> None:
    folder = work / "model"
    folder.mkdir()
    _weights(folder)
    for sidecar in sorted((FIXTURES / "aimodels" / "hf-folder").glob("*.json")):
        shutil.copyfile(sidecar, folder / sidecar.name)
    (folder / "README.md").write_bytes(_CARD.encode())


def _loom_run(work: Path) -> None:
    _weights(work)
    shutil.copyfile(FIXTURES / "croissant" / "full.json", work / "full.json")
    shutil.copyfile(FIXTURES / "croissant" / "minimal.json", work / "train.txt")
    (work / "train.py").write_bytes(_TRAIN.encode())


class Case(NamedTuple):
    """One file each old release writes."""

    name: str
    prepare: Callable[[Path], None]
    args: tuple[str, ...]
    #: Forms the file of each corpus directory holds.
    forms: dict[str, tuple[str, ...]]


_STEP2 = ("new-host", "fields/2", "legacy-map")

CASES = (
    Case(
        "project",
        _project,
        (
            "-m",
            "project",
            "project",
            "-o",
            "out.json",
            "--offline",
            "--no-creation-tool",
            "--extract-file-header",
            "--content-type",
            "--content-type-method",
            "extension",
        ),
        {
            "v0.25.2": ("old-host", "fields/1", "conflict/1", "comment-line"),
            "step-2": (*_STEP2, "conflict/1", "comment-line", "run/1"),
        },
    ),
    Case(
        "model",
        _model,
        (
            "-m",
            "model",
            "model",
            "-o",
            "out.json",
            "--offline",
            "--no-creation-tool",
            "--enrich",
        ),
        {
            "v0.25.2": (
                "old-host",
                "fields/1",
                "enrichment/1",
                "artifact-metadata/2",
                "comment-line",
            ),
            "step-2": (
                *_STEP2,
                "typed-claim",
                "enrichment/1",
                "artifact-metadata/2",
                "comment-line",
                "comment-line/2",
                "run/1",
            ),
        },
    ),
    Case(
        "loom",
        _loom_run,
        ("train.py",),
        {
            "v0.25.2": ("old-host", "fields/1", "caller-entry", "comment-line"),
            "step-2": (
                *_STEP2,
                "typed-claim",
                "caller-entry",
                "comment-line",
                "comment-line/2",
            ),
        },
    ),
)


def _add_line(doc: dict[str, Any], model: dict[str, Any]) -> None:
    """Add to *model*'s comment an old provenance line with the fake URL."""
    line = f"download_location: Source: {FAKE_URL} | Method: hf_hub_api"
    model["comment"] = f"{model['comment']}; {line}"
    del doc  # both editors take the same arguments


def _add_statement(doc: dict[str, Any], model: dict[str, Any]) -> None:
    """Add to *doc* a ``fields/1`` statement on *model* with the fake URL."""
    statement = {
        "fields": {"download_location": {"method": "hf_hub_api", "source": FAKE_URL}},
        "kind": "fields",
        "schema": "https://pitloom.dev/provenance/fields/1",
    }
    doc["@graph"].append(
        {
            "annotationType": "other",
            "creationInfo": model["creationInfo"],
            "spdxId": model["spdxId"] + "-hand-made",
            "statement": json.dumps(statement, sort_keys=True, separators=(",", ":")),
            "subject": model["spdxId"],
            "type": "Annotation",
        }
    )


_HAND_FORMS = ("old-host", "fields/1", "comment-line", "caller-entry")

#: The hand-edited files: the edit, and the forms the result holds.
HAND: dict[str, tuple[Callable[..., None], tuple[str, ...]]] = {
    "credential-line": (
        _add_line,
        (*_HAND_FORMS, "credential-in-line"),
    ),
    "credential-statement": (
        _add_statement,
        (*_HAND_FORMS, "credential-in-statement"),
    ),
}

#: The generated file the hand-edited ones start from.
_HAND_BASE = "v0.25.2/loom.spdx3.json"


def hand_edited(base: bytes, edit: Callable[..., None]) -> bytes:
    """*base* with *edit* applied to the document and its one AI package."""
    doc = json.loads(base)
    (model,) = (e for e in doc["@graph"] if e["type"] == "ai_AIPackage")
    edit(doc, model)
    return json.dumps(doc, sort_keys=True, separators=(",", ":")).encode()


def command_text(case: Case) -> str:
    """The command of *case* as the manifest records it."""
    if case.args[0] == "-m":
        return " ".join(("loom", *case.args[1:]))
    return "python " + " ".join(case.args)


def _git(*args: str) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(
        ["git", "-C", str(REPO_ROOT), *args], capture_output=True, check=False
    )


def _extract(ref: str, dest: Path) -> Path:
    """The ``src`` directory of *ref*, extracted into *dest*."""
    if _git("cat-file", "-e", f"{ref}^{{commit}}").returncode:
        raise LookupError(
            f"ref {ref} is not in this clone; fetch it with its history "
            "(git fetch --tags origin, with --unshallow for a shallow clone)"
        )
    archive = _git("archive", "--format=tar", ref, "src")
    archive.check_returncode()
    with tarfile.open(fileobj=io.BytesIO(archive.stdout)) as tar:
        if hasattr(tarfile, "data_filter"):
            tar.extractall(dest, filter="data")
        else:
            tar.extractall(dest)  # nosec B202 -- our own repository
    return dest / "src"


def _environment(src: Path) -> dict[str, str]:
    dropped = ("PYTHON", "PITLOOM_", "GITHUB_", "SOURCE_DATE_EPOCH")
    env = {k: v for k, v in os.environ.items() if not k.startswith(dropped)}
    env.update(
        PYTHONPATH=str(src),
        PYTHONHASHSEED="0",
        PYTHONUTF8="1",
        PYTHONDONTWRITEBYTECODE="1",
        SOURCE_DATE_EPOCH=EPOCH,
    )
    return env


def _run_case(case: Case, src: Path, work: Path, seed: str) -> bytes:
    work.mkdir(parents=True)
    case.prepare(work)
    done = subprocess.run(
        [sys.executable, "-c", _LAUNCHER, str(src), seed, *case.args],
        cwd=work,
        env=_environment(src),
        capture_output=True,
        check=False,
        timeout=600,
    )
    if done.returncode:
        sys.stderr.write(done.stderr.decode(errors="replace"))
        raise LookupError(f"{case.name} failed with status {done.returncode}")
    return (work / "out.json").read_bytes()


def _entry(
    data: bytes, ref: str, command: str, forms: tuple[str, ...]
) -> dict[str, Any]:
    return {
        "command": command,
        "forms": sorted(forms),
        "ref": ref,
        "sha256": hashlib.sha256(data).hexdigest(),
    }


def build() -> dict[str, bytes]:
    """Every file of the corpus, by its path in it, the manifest included."""
    files: dict[str, bytes] = {}
    entries: dict[str, Any] = {}
    with tempfile.TemporaryDirectory(prefix="old-forms-") as tmp:
        root = Path(tmp).resolve()
        for label, ref in REFS.items():
            src = _extract(ref, root / label / "release")
            for case in CASES:
                path = f"{label}/{case.name}.spdx3.json"
                work = root / label / case.name
                files[path] = _run_case(case, src, work, f"{label}/{case.name}")
                entries[path] = _entry(
                    files[path], ref, command_text(case), case.forms[label]
                )
    for name, (edit, forms) in HAND.items():
        path = f"hand/{name}.spdx3.json"
        files[path] = hand_edited(files[_HAND_BASE], edit)
        command = f"hand-made edit of {_HAND_BASE}"
        entries[path] = _entry(files[path], REFS["v0.25.2"], command, forms)
    manifest = {"source_date_epoch": int(EPOCH), "files": entries}
    files[MANIFEST] = (json.dumps(manifest, indent=1, sort_keys=True) + "\n").encode()
    return files


def stale(files: dict[str, bytes], corpus: Path) -> list[str]:
    """The paths of *corpus* that differ from *files*, sorted."""
    held = {
        p.relative_to(corpus).as_posix() for p in corpus.rglob("*.json") if p.is_file()
    }
    return sorted(
        path
        for path in held | set(files)
        if path not in held
        or path not in files
        or (corpus / path).read_bytes() != files[path]
    )


def _write(files: dict[str, bytes], corpus: Path) -> None:
    for path in stale(files, corpus):
        target = corpus / path
        if path not in files:
            target.unlink()
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(files[path])


def main(argv: list[str] | None = None) -> int:
    """Write the corpus, or check it."""
    parser = argparse.ArgumentParser(description="Make the old-form corpus.")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--write", action="store_true", help="write the files")
    mode.add_argument("--check", action="store_true", help="exit 1 when stale")
    args = parser.parse_args(argv)
    try:
        files = build()
    except LookupError as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 2
    if args.write:
        _write(files, CORPUS)
        return 0
    differing = stale(files, CORPUS)
    for path in differing:
        print(f"STALE={path}")
    return 1 if differing else 0


if __name__ == "__main__":
    sys.exit(main())
