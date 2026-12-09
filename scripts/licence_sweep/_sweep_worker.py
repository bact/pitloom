# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The process one tree is swept in: started by ``_sweep_run.py`` with
``PYTHONPATH`` pinned to that tree's ``src``, so the ``pitloom`` imported
here is the tree's. Four jobs:

- ``files``: the file-level records of one shard of the corpus;
- ``target``: the SBOM of one target, through the library API, its
  text (the caller's to mask and digest) and its element-level records.
  What the run writes to stderr is the caller's to capture;
- ``stated``: some files of the corpus, each read with a stated licence
  of its own (``--stated``: a JSON file, shown path to expression);
- ``typed``: one shard of the elements the typed licence modules are
  run over (``--only``: the labels wanted).

The network is blocked before this module runs, by the guard on the
worker's ``PYTHONPATH`` (``_netguard/sitecustomize.py``); a worker
started without it stops at once.

See also: ``_sweep_files.py``, ``_sweep_sbom.py``, ``_sweep_typed.py``
(the records).
"""

from __future__ import annotations

import argparse
import fnmatch
import json
import socket
import sys
from pathlib import Path
from typing import Any

from _sweep_corpus import collect
from _sweep_files import STATED, Readers, file_record, reading_of
from _sweep_probes import PROBES
from _sweep_sbom import element_records
from _sweep_typed import (
    Typed,
    installed_elements,
    sdist_elements,
    typed_records,
)


def _pitloom_file() -> str:
    # pylint: disable-next=import-outside-toplevel
    import pitloom

    return str(Path(pitloom.__file__).resolve())


def _write(path: Path, records: list[dict[str, Any]]) -> None:
    lines = [json.dumps(r, sort_keys=True, ensure_ascii=True) for r in records]
    path.write_bytes(("\n".join(lines) + "\n").encode("ascii"))


def _meta() -> dict[str, Any]:
    # pylint: disable-next=import-outside-toplevel
    import importlib.metadata

    # pylint: disable-next=import-outside-toplevel
    import pitloom

    return {
        "record": "meta",
        "id": "tree",
        "pitloom_file": _pitloom_file(),
        "pitloom_version": pitloom.__version__,
        "licenseid": importlib.metadata.version("licenseid"),
        "python": ".".join(str(n) for n in sys.version_info[:2]),
        "stated": list(STATED),
    }


def _files(args: argparse.Namespace) -> list[dict[str, Any]]:
    # pylint: disable-next=import-outside-toplevel
    from licenseid import LicenseDetector

    # pylint: disable-next=import-outside-toplevel
    from pitloom.extract._license_text_match import read_license_text

    # pylint: disable-next=import-outside-toplevel
    from pitloom.extract.copyright_notices import find_copyright_notices

    readers = Readers(read_license_text, LicenseDetector(), find_copyright_notices)
    index, count = (int(n) for n in args.shard.split("/"))
    corpus = collect(Path(args.corpus_root), PROBES)
    done: dict[str, dict[str, Any]] = {}
    records = [_meta()]
    for position, (entry, raw) in enumerate(corpus):
        mine = position % count == index and not entry.skipped
        if not mine or not fnmatch.fnmatchcase(entry.shown, args.match):
            continue
        if entry.sha256 not in done:
            done[entry.sha256] = file_record(entry, raw, readers)
        same = done[entry.sha256]
        records.append(
            {
                **same,
                "id": entry.shown,
                "kind": entry.kind,
                "dist": entry.dist,
                "version": entry.version,
                "listed": entry.listed,
                **({} if entry.claims else {"claims": False}),
            }
        )
    return records


def _stated(args: argparse.Namespace) -> list[dict[str, Any]]:
    # pylint: disable-next=import-outside-toplevel
    from pitloom.extract._license_text_match import read_license_text

    wanted = json.loads(Path(args.stated).read_bytes())
    records: list[dict[str, Any]] = [
        {"record": "outcome", "pitloom_file": _pitloom_file()}
    ]
    for entry, raw in collect(Path(args.corpus_root), PROBES):
        stated = wanted.get(entry.shown)
        if stated and not entry.skipped:
            text = raw.decode("utf-8", "replace")
            reading = reading_of(read_license_text, text, stated)
            records.append({"id": entry.shown, "stated": stated, "reading": reading})
    return records


def _typed(args: argparse.Namespace) -> list[dict[str, Any]]:
    # pylint: disable-next=import-outside-toplevel
    from pitloom.assemble.spdx3._deps_license_files import (
        dist_license_files,
        read_dist_info_text,
    )

    # pylint: disable-next=import-outside-toplevel
    from pitloom.extract._core_metadata import license_from_classifiers

    # pylint: disable-next=import-outside-toplevel
    from pitloom.extract._license_conclude import conclude

    # pylint: disable-next=import-outside-toplevel
    from pitloom.extract._license_statement import StatementSource, read_statement

    typed = Typed(
        read_statement,
        StatementSource,
        conclude,
        license_from_classifiers,
        dist_license_files,
        read_dist_info_text,
    )
    index, count = (int(n) for n in args.shard.split("/"))
    pending = [
        *sdist_elements(typed, Path(args.corpus_root)),
        *installed_elements(typed),
    ]
    records: list[dict[str, Any]] = [
        {"record": "outcome", "pitloom_file": _pitloom_file()}
    ]
    records.extend(typed_records(typed, pending, args.only or ["*"], (index, count)))
    return records


def _target(args: argparse.Namespace) -> list[dict[str, Any]]:
    # pylint: disable-next=import-outside-toplevel
    import pitloom

    outcome: dict[str, Any] = {"record": "outcome", "pitloom_file": _pitloom_file()}
    try:
        if args.kind == "env":
            sbom = pitloom.generate_env_sbom(offline=True)
        elif args.kind == "model":
            # ``offline`` has no effect on a local model file, and saying
            # so costs a WARNING line: nothing there uses the network.
            sbom = pitloom.generate(args.path)
        else:
            sbom = pitloom.generate(args.path, offline=True)
    # pylint: disable-next=broad-exception-caught
    except Exception as exc:
        first = (str(exc).splitlines() or [""])[0]
        return [{**outcome, "error": f"{type(exc).__name__}: {first}"}]
    records: list[dict[str, Any]] = [{**outcome, "error": None, "sbom": sbom}]
    records.extend(element_records(args.label, json.loads(sbom)))
    return records


def main(argv: list[str] | None = None) -> int:
    """Run one job and write its records as JSON lines to ``--out``."""
    parser = argparse.ArgumentParser(prog="_sweep_worker")
    parser.add_argument("job", choices=("files", "stated", "target", "typed"))
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--corpus-root", default="")
    parser.add_argument("--shard", default="0/1")
    parser.add_argument("--match", default="*")
    parser.add_argument("--kind", default="")
    parser.add_argument("--label", default="")
    parser.add_argument("--path", default="")
    parser.add_argument("--stated", default="")
    parser.add_argument("--only", action="append")
    args = parser.parse_args(argv)
    if not getattr(socket, "licence_sweep_netguard", False):
        parser.error("the network guard is not installed (see _sweep_run.child_env)")
    job = {"files": _files, "stated": _stated, "target": _target, "typed": _typed}[
        args.job
    ]
    _write(args.out, job(args))
    return 0


if __name__ == "__main__":
    sys.exit(main())
