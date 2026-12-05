# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The process one tree is swept in: started by ``_sweep_run.py`` with
``PYTHONPATH`` pinned to that tree's ``src``, so the ``pitloom`` imported
here is the tree's. Two jobs:

- ``files``: the file-level records of one shard of the corpus;
- ``target``: the SBOM of one target, through the library API, and its
  element-level records. What the run writes to stderr is the caller's
  to capture.

Every socket is blocked first: a sweep reads nothing from the network.

See also: ``_sweep_files.py``, ``_sweep_sbom.py`` (the records).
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
from _sweep_files import STATED, file_record
from _sweep_probes import PROBES
from _sweep_sbom import element_records

NETGUARD_MARK = "NETGUARD: blocked"


def _block_network() -> None:
    def blocked(name: str) -> Any:
        def guard(*_args: object, **_kwargs: object) -> None:
            sys.stderr.write(f"{NETGUARD_MARK} {name}\n")
            raise OSError("NETGUARD: network access blocked")

        return guard

    socket.socket.connect = blocked("connect")  # type: ignore[method-assign]
    socket.create_connection = blocked("create_connection")
    socket.getaddrinfo = blocked("getaddrinfo")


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
        "pitloom_file": str(Path(pitloom.__file__).resolve()),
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

    detector = LicenseDetector()
    index, count = (int(n) for n in args.shard.split("/"))
    corpus = collect(Path(args.corpus_root), PROBES)
    done: dict[str, dict[str, Any]] = {}
    records = [_meta()]
    for position, (entry, raw) in enumerate(corpus):
        if position % count != index or not fnmatch.fnmatchcase(
            entry.shown, args.match
        ):
            continue
        if entry.sha256 not in done:
            done[entry.sha256] = file_record(entry, raw, read_license_text, detector)
        same = done[entry.sha256]
        records.append(
            {
                **same,
                "id": entry.shown,
                "kind": entry.kind,
                "dist": entry.dist,
                "version": entry.version,
            }
        )
    return records


def _target(args: argparse.Namespace) -> list[dict[str, Any]]:
    # pylint: disable-next=import-outside-toplevel
    import pitloom

    try:
        if args.kind == "env":
            sbom = pitloom.generate_env_sbom(offline=True)
        elif args.kind == "model":
            sbom = pitloom.generate(args.path)
        else:
            sbom = pitloom.generate(args.path, offline=True)
    # pylint: disable-next=broad-exception-caught
    except Exception as exc:
        first = (str(exc).splitlines() or [""])[0]
        return [{"record": "outcome", "error": f"{type(exc).__name__}: {first}"}]
    records: list[dict[str, Any]] = [{"record": "outcome", "error": None}]
    records.extend(element_records(args.label, json.loads(sbom)))
    return records


def main(argv: list[str] | None = None) -> int:
    """Run one job and write its records as JSON lines to ``--out``."""
    parser = argparse.ArgumentParser(prog="_sweep_worker")
    parser.add_argument("job", choices=("files", "target"))
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--corpus-root", default="")
    parser.add_argument("--shard", default="0/1")
    parser.add_argument("--match", default="*")
    parser.add_argument("--kind", default="")
    parser.add_argument("--label", default="")
    parser.add_argument("--path", default="")
    args = parser.parse_args(argv)
    _block_network()
    _write(args.out, _files(args) if args.job == "files" else _target(args))
    return 0


if __name__ == "__main__":
    sys.exit(main())
