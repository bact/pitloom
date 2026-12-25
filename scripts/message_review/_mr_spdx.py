# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Check SBOMs against SPDX 3 with ``spdx3-validate``: its JSON schema and its
SHACL shapes, from the test suite's copy of the model, with nothing
downloaded.

A document takes about a second, so equal ones are checked once, in a few
processes. As a command (``_mr_spdx.py FILE ...``) it is one of these.

See also: ``_mr_graph.py`` (the checks SPDX 3 does not make).
"""

from __future__ import annotations

import json
import re
import subprocess  # nosec B404
import sys
import tempfile
from collections import defaultdict
from collections.abc import Iterable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

__all__ = ["spdx_problems"]

_MODEL = Path(__file__).resolve().parents[2] / "tests" / "fixtures" / "spdx-model"
#: What alone differs between the surfaces of one input.
_ROUTE = re.compile(r'"Generated via [A-Za-z ]+"')


def _check(files: list[str]) -> dict[str, list[str]]:
    # pylint: disable-next=import-outside-toplevel
    import spdx3_validate

    found: dict[str, list[str]] = {name: [] for name in files}
    for one in spdx3_validate.validate(files, model_dir=str(_MODEL)).errors:
        first = " ".join(str(one.message).split())
        found[str(one.source)].append(f"[{one.kind}] {first[:300]}")
    return found


def _in_a_process(files: list[str]) -> dict[str, list[str]]:
    done = subprocess.run(  # nosec B603
        [sys.executable, str(Path(__file__).resolve()), *files],
        stdin=subprocess.DEVNULL,
        capture_output=True,
        check=True,
    )
    found: dict[str, list[str]] = json.loads(done.stdout)
    return found


def spdx_problems(sboms: Iterable[str], jobs: int) -> dict[str, list[str]]:
    """What SPDX 3 says against each text of *sboms*, by the text.

    Raises:
        subprocess.CalledProcessError: the validator did not run, so nothing
            is known of the documents.
    """
    alike: dict[str, list[str]] = defaultdict(list)
    for text in dict.fromkeys(sboms):
        alike[_ROUTE.sub('"-"', text)].append(text)
    with tempfile.TemporaryDirectory() as name:
        files = {}
        for number, texts in enumerate(alike.values()):
            path = Path(name) / f"{number}.spdx3.json"
            path.write_text(texts[0], encoding="utf-8")
            files[str(path)] = texts
        names = list(files)
        parts = [part for at in range(jobs) if (part := names[at::jobs])]
        with ThreadPoolExecutor(jobs) as pool:
            found = [
                one for part in pool.map(_in_a_process, parts) for one in part.items()
            ]
    return {text: said for name, said in found for text in files[name]}


if __name__ == "__main__":
    sys.stdout.write(json.dumps(_check(sys.argv[1:])))
