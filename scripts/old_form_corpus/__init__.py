# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Make the probe corpus of old-form input, ``tests/fixtures/old-forms/``.

Usage, from the root of a clone that holds the refs of :data:`REFS`::

    python -m scripts.old_form_corpus --write
    python -m scripts.old_form_corpus --check

``--check`` exits 1 when the committed files differ from what the script
makes, and 2 when it cannot run (a ref is not in the clone, ``git`` or an old
release fails). CI does not run it: its checkout holds no old ref.

See also: ``tests/fixtures/old-forms/README.md`` (what the corpus holds),
``tests/scripts/test_old_form_corpus_merge.py`` (what today's merge does with
it).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import tempfile
from pathlib import Path
from typing import Any

from ._hand import FAKE_URL, HAND
from ._inputs import CASES, FIXTURES, REFS
from ._release import EPOCH, REPO_ROOT, CorpusError, extract, run_release

__all__ = [
    "CASES",
    "CORPUS",
    "EPOCH",
    "FAKE_URL",
    "HAND",
    "MANIFEST",
    "REFS",
    "REPO_ROOT",
    "CorpusError",
    "build",
    "main",
    "stale",
]

CORPUS = FIXTURES / "old-forms"
MANIFEST = "manifest.json"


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
            src = extract(ref, root / label / "release")
            for case in (c for c in CASES if label in c.forms):
                path = f"{label}/{case.name}.spdx3.json"
                work = root / label / case.name
                work.mkdir(parents=True)
                case.prepare(work)
                seed = f"{label}/{case.seed or case.name}"
                files[path] = run_release(src, work, seed, case.args)
                entries[path] = _entry(
                    files[path], ref, case.command, case.forms[label]
                )
    for name, hand in HAND.items():
        path = f"hand/{name}.spdx3.json"
        base = f"{hand.base}.spdx3.json"
        files[path] = hand.make(files[base])
        ref = REFS[hand.base.split("/")[0]]
        entries[path] = _entry(files[path], ref, f"hand edit of {base}", hand.forms)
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
    except CorpusError as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 2
    if args.write:
        _write(files, CORPUS)
        return 0
    differing = stale(files, CORPUS)
    for path in differing:
        print(f"STALE={path}")
    return 1 if differing else 0
