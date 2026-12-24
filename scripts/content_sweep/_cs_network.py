# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The two cases that need the real network (``--network``): a Hugging Face
Hub model (writer W5) and a PyPI wheel (the file fetched), the one
exception to the network block, and what a run that used them reports.

The objects are the ones ``scripts/manual_cli_checks/_matrix_targets.py``
already reads over the network. The CLI cannot pin a Hub revision (a
revision in a URL is ignored, with a warning), so the model is the bare id
and the summary records the commit each tree was served.

See also: ``_cs_corpus.py`` (the cases), ``_cs_run.py`` (the runs),
``working-docs/implementation/content-facts-sweep.md``.
"""

from __future__ import annotations

import json
import re
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from _cs_diff import RunFiles
from _cs_entries import entries_of
from _cs_facts import facts_of, usable_sbom
from _cs_writers import writer_of

__all__ = [
    "FILE_URL",
    "HUB_CASE",
    "HUB_MODEL",
    "NETWORK_WRITERS",
    "PYPI_CASE",
    "PYPI_RELEASE",
    "REACHED_BY",
    "RETRY_AFTER",
    "SHOWN_BY",
    "failed_runs",
    "fetched_objects",
    "not_answered",
    "rate_limited",
    "open_network",
]

#: The Hub model (``loom model <id>``), as the project's own live checks use it.
HUB_MODEL = "openai-community/gpt2"
#: The PyPI release whose one wheel ``loom wheel`` downloads.
PYPI_RELEASE = "https://pypi.org/project/six/1.16.0/"
#: What the name of that wheel starts with.
PYPI_FILE = "six-1.16.0-"
HUB_CASE = "network-hub-openai-community-gpt2"
PYPI_CASE = "network-pypi-six-1.16.0"
#: In :data:`SHOWN_BY`: the SBOM names the wheel fetched from PyPI, and an
#: entry says PyPI gave its address. The case has no writer of its own: a
#: digest the SBOM does not hold has no entry.
FILE_URL = "file-url"
#: What the SBOM of each network case must show: the writer it reaches, or
#: :data:`FILE_URL`; and the writers they add.
SHOWN_BY = {HUB_CASE: "W5", PYPI_CASE: FILE_URL}
NETWORK_WRITERS = ("W5",)
#: What reaches each of them, for the report of a run with ``--network``.
REACHED_BY = {"W5": f"{HUB_CASE} (--network)"}

#: Variables the block or the offline settings set, and the ones that would
#: send the fetch elsewhere or sign it in: a network case reads the public
#: Hub and PyPI, anonymously. ``HF_TOKEN_PATH`` names a stored login.
_DROPPED = (
    "LICENCE_SWEEP_NETGUARD",
    "HF_HUB_OFFLINE",
    "HF_ENDPOINT",
    "HF_TOKEN",
    "HF_TOKEN_PATH",
    "HUGGING_FACE_HUB_TOKEN",
)
#: Set in a network case: ``pitloom.extract.remote._hub_files.hub_token()``
#: then returns no token, so a stored login (``$HF_HOME/token``,
#: ``~/.cache/huggingface/token``) is never read or sent.
_ANONYMOUS = {"HF_HUB_DISABLE_IMPLICIT_TOKEN": "1"}
_FILE_URL = re.compile(r"https://files\.pythonhosted\.org/[^\s;|\"\\]+\.whl")
_UNKNOWN = "not found in the SBOM"
#: A line of a request the Hub or PyPI did not answer (a rate limit, a
#: timeout). A run with one still ends well, on what was answered.
_NOT_ANSWERED = re.compile(rb"^.*\[download-(?:network-failed|timeout)\]", re.M)
#: A request that was answered with a refusal, which another try does not
#: change: a 4xx other than 408 and 429, in the words of ``urllib`` and of
#: ``huggingface_hub`` (whose text of a 400 has no status).
_REFUSED = re.compile(
    rb"(?:HTTP Error |Client error '|: )4(?!08|29)\d\d\b|: Bad request:"
)
#: A request turned away for the rate of requests, in the same words.
_RATE_LIMITED = re.compile(rb"(?:HTTP Error |Client error '|: )429\b")
#: The seconds waited before each further try of a rate-limited run. A
#: timeout is not tried again: it has taken its time already.
RETRY_AFTER = (15.0, 45.0)
#: What is said of a run that ended well without what its case must show.
_LACKS = {
    HUB_CASE: "has no entry for the Hub's parameter count",
    PYPI_CASE: "does not name the wheel with an entry saying PyPI gave its URL",
}


def open_network(env: Mapping[str, str], src: Path) -> dict[str, str]:
    """The environment of a network case: *env* (the blocked one of a run)
    with the network guard off the ``PYTHONPATH`` (the tree's *src* only),
    its switch dropped, the Hub's offline, endpoint and token settings
    dropped and the stored Hub login switched off.
    The caller calls it for a case flagged as network, with ``--network``
    only; every other run keeps the block."""
    opened = {name: value for name, value in env.items() if name not in _DROPPED}
    opened["PYTHONPATH"] = str(src)
    opened.update(_ANONYMOUS)
    return opened


def not_answered(files: RunFiles) -> str | None:
    """The first line of *files*' stderr that says a request was not answered
    (see :data:`_NOT_ANSWERED`; a refusal is an answer)."""
    for found in _NOT_ANSWERED.finditer(files.stderr):
        if not _REFUSED.search(found.group(0)):
            return found.group(0).decode("utf-8", "replace")
    return None


def rate_limited(files: RunFiles) -> str | None:
    """The line of *files*' stderr to try the run again for, if any: its
    first request not answered, turned away for the rate of requests."""
    line = not_answered(files)
    limited = line is not None and _RATE_LIMITED.search(line.encode("utf-8"))
    return line if limited and not files.timed_out else None


def failed_runs(
    wanted: Mapping[str, str], results: Mapping[str, Mapping[str, RunFiles]]
) -> tuple[list[str], list[str]]:
    """The network runs of *wanted* (case id to what it must show, as in
    :data:`SHOWN_BY`) that failed, as ``<run> <side>: <why>``, sorted, in two
    lists: those whose fetch failed (no run of the case on that side, a
    non-zero exit, no usable SBOM, or a request that was not answered) and
    those that ended well but whose SBOM does not show it (the tree no
    longer writes it)."""
    fetch: list[str] = []
    unshown: list[str] = []
    for side, runs in sorted(results.items()):
        for case, wants in sorted(wanted.items()):
            names = sorted(r for r in runs if r.partition("/")[0] == case)
            fetch += [] if names else [f"{case} {side}: the fetch failed"]
            for run in names:
                failed = _failed_fetch(runs[run])
                if failed is not None:
                    fetch.append(f"{run} {side}: {failed}")
                elif not _shows(wants, run, usable_sbom(runs[run].sbom) or {}):
                    unshown.append(
                        f"{run} {side}: ended well, but its SBOM {_LACKS[case]}; "
                        "the tree no longer writes it"
                    )
    return sorted(fetch), sorted(unshown)


def _failed_fetch(files: RunFiles) -> str | None:
    """That the fetch of a run failed, with the line that says why, if any (a
    request not answered, else the last ``ERROR:``); ``None`` for a run that
    ended well."""
    line = not_answered(files)
    if line is None:
        if files.exit_code == 0 and usable_sbom(files.sbom) is not None:
            return None
        said = files.stderr.decode("utf-8", "replace").splitlines()
        line = next((x for x in reversed(said) if x.startswith("ERROR: ")), None)
    return "the fetch failed" + (f" ({line})" if line else "")


def _shows(wants: str, run: str, document: dict[str, Any]) -> bool:
    """Whether the SBOM *document* of *run* shows *wants*: the wheel fetched
    from PyPI (see :data:`FILE_URL`), or a record the writer owns with a
    provenance entry."""
    if wants != FILE_URL:
        return any(writer_of(fact) == wants for fact in facts_of(run, document))
    url = _file_url(json.dumps(document).encode("ascii"))
    return url.rpartition("/")[2].startswith(PYPI_FILE) and any(
        entry.key in ("download_location", "download_url") and "PyPI" in entry.text
        for entry in entries_of(run, document)
    )


def _revision(document: dict[str, Any]) -> str:
    """The commit of the Hub model of *document* (the package version)."""
    for element in document["@graph"]:
        url = element.get("software_packageUrl") if isinstance(element, dict) else None
        if isinstance(url, str) and url.startswith("pkg:huggingface/"):
            return url.partition("@")[2] or _UNKNOWN
    return _UNKNOWN


def _file_url(raw: bytes) -> str:
    found = _FILE_URL.search(raw.decode("utf-8", "replace"))
    return found.group(0) if found else _UNKNOWN


def _per_side(base: str, head: str) -> str:
    return base if base == head else f"base {base}, head {head}"


def fetched_objects(results: Mapping[str, Mapping[str, RunFiles]]) -> list[str]:
    """What the network runs of *results* (tree label to runs) fetched, one
    line each: the Hub model and the commit each tree was served, and the
    PyPI file, as each tree's SBOM names them."""
    seen: dict[str, dict[str, str]] = {HUB_CASE: {}, PYPI_CASE: {}}
    for side, runs in results.items():
        for run in sorted(runs):
            case, raw = run.partition("/")[0], runs[run].sbom
            document = usable_sbom(raw)
            if case in seen and raw is not None and document is not None:
                found = _revision(document) if case == HUB_CASE else _file_url(raw)
                if found != _UNKNOWN:
                    seen[case].setdefault(side, found)
    hub, pypi = seen[HUB_CASE], seen[PYPI_CASE]
    return [
        f"Hub model `{HUB_MODEL}`, revision "
        f"{_per_side(hub.get('base', _UNKNOWN), hub.get('head', _UNKNOWN))}",
        f"PyPI file {_per_side(pypi.get('base', _UNKNOWN), pypi.get('head', _UNKNOWN))}"
        f" (release {PYPI_RELEASE})",
    ]
