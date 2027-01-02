# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""File discovery, which lists the files a project's wheel would hold from
its static configuration, without a build: a discoverer that failed
(``file-discovery-unusable``), a list only a build can give
(``file-discovery-needs-build``), two files that map to one wheel path
(``file-discovery-conflict``: a setuptools project's list, and any
project's files under a model directory) and a list read with no time limit
(``file-discovery-unsafe``). Each is a ``WARNING``, but for a reading that
found no file, an ``INFO``; the SBOM is written.

See also: :mod:`pitloom.messages.file_discovery` (the public names),
:mod:`pitloom.messages._metadata_say` (:func:`warn_discovery`) and
:mod:`pitloom.core._models_wheel_dispatch` (the dispatch).
"""

from __future__ import annotations

from typing import Final

from pitloom.messages._surface import Twins
from pitloom.messages._types import ASK_FIRST, Line, Message

_SINCE: Final = "0.25.0"
#: The tail of a line whose fallback is Hatchling's heuristic.
_HEURISTIC: Final = "; Hatchling heuristic used, file list may be inaccurate"
#: The condition of a line whose project has no [project] table.
_NO_PROJECT: Final = " and no [project] table; file discovery unsupported"
#: A build-backend no discoverer reads.
_NOT_AWARE: Final = "file discovery not backend-aware for build-backend %(backend)s"
#: What the user may pass, and why only for a trusted project.
_ALLOW_BUILD: Final = (
    "With --allow-build, Pitloom builds the wheel and lists the files the "
    "build wrote, which runs the project's build code: only for a project "
    "they trust."
)
#: What every discovery line leaves to the user.
_NO_RUN: Final = f"Do not pass --allow-build or edit the project for them; {ASK_FIRST}"
#: What the SBOM holds when discovery gives up.
_UNSUPPORTED: Final = (
    "With a fallback, listed the files the Hatchling heuristic finds, which "
    "may miss or add some; with none (no [project] table), listed no "
    "package files."
)


def _line(template: str) -> Line:
    """The ``WARNING`` line naming the project directory, then *template*."""
    return Line(level="WARNING", template=f"DIR=%(dir)s: {template}")


#: A discoverer that raised; the failure is its own.
FAILED_LINE: Final = _line("%(discoverer)s file discovery failed; %(error)s")
#: A discoverer failed, said above; the Hatchling heuristic follows.
FAILED_HEURISTIC_LINE: Final = _line(f"file discovery failed{_HEURISTIC}")
#: A discoverer failed, said above, and no [project] table to fall back on.
FAILED_NO_PROJECT_LINE: Final = _line(f"file discovery failed{_NO_PROJECT}")
#: A backend's static config that its discoverer could not introspect.
INTROSPECTION_LINE: Final = _line(
    f"%(discoverer)s static config failed introspection{_NO_PROJECT}"
)
#: setuptools found several top-level packages or modules.
PACKAGES_AMBIGUOUS_LINE: Final = _line(
    "setuptools package auto-discovery is ambiguous; %(error)s"
)
#: The process that lists the files ended without an answer, or held too much
#: memory.
NOT_READ_LINE: Final = Line(
    level="WARNING",
    template="DIR=%(dir)s: file list not read; %(error)s",
    since="0.26.1",
)
#: A build the user allowed listed the files after all, where a line said that the
#: list was not read.
BUILD_LISTED_LINE: Final = Line(
    level="INFO",
    template="DIR=%(dir)s: file list read from the build",
    since="0.26.2",
)
#: The process that matches the license-files patterns ended without an answer.
LICENSE_FILES_LINE: Final = Line(
    level="WARNING",
    template="DIR=%(dir)s: license-files patterns not checked; %(error)s",
    since="0.26.1",
)
#: A reading that found none: what a build makes (an extension module) or adds
#: (a script), or what code in setup.py names, is not in the list. INFO, as a
#: project may ship no file on purpose.
NO_FILE_LINE: Final = Line(
    level="INFO",
    template="DIR=%(dir)s: no file found by reading the project; "
    "its build may add some",
    since="0.26.1",
)

FILE_DISCOVERY_UNUSABLE: Final = Message(
    code="file-discovery-unusable",
    condition="unusable",
    lines=(
        FAILED_LINE,
        FAILED_HEURISTIC_LINE,
        FAILED_NO_PROJECT_LINE,
        INTROSPECTION_LINE,
        PACKAGES_AMBIGUOUS_LINE,
        LICENSE_FILES_LINE,
        NOT_READ_LINE,
        NO_FILE_LINE,
        BUILD_LISTED_LINE,
    ),
    summary="A build backend's file discoverer failed on the project's static "
    "configuration: its own error (a refusal's cause alone; in a downloaded "
    "repository its type only), static config it could not introspect, or "
    "setuptools finding several top-level packages or modules where it expects "
    "one, or no answer on whether each license-files pattern matches a file; or the "
    "file list was not read, as the process that reads it was ended by the "
    "system, held more than 2 GiB of memory or had none left; or reading the "
    "project found no file. The lines after a failure say which fallback followed.",
    did=f"{_UNSUPPORTED} A file list that was not read has no fallback but the "
    "build of --allow-build: without one the SBOM "
    "says that the files are not known. Where reading the project "
    "found none, the SBOM lists no file of the project's: Pitloom runs no "
    "setup.py, and does not count what a build makes or adds (an extension "
    "module, a script, a data file).",
    effect="thinner",
    actor="user",
    advice="Tell the user that the SBOM's file list comes from a fallback, or "
    "lists no package files, and the discoverer's failure, as the line says. "
    "A file list not read for lack of memory: a run on a machine with more. "
    "No file found: the SBOM may miss files, as the built wheel can have some; "
    "never say that it has none. Nothing is missing if the project ships none "
    "(one of dependencies alone); else its files come from its build or from "
    "code in setup.py, or its package directory is missing or not selected. "
    "A setuptools project names packages or py_modules explicitly in "
    f"pyproject.toml or setup.cfg. {_ALLOW_BUILD} {_NO_RUN}",
    subject_key="DIR",
    since=_SINCE,
)

#: No static config the discoverer reads; the Hatchling heuristic follows.
NO_STATIC_HEURISTIC_LINE: Final = _line(
    f"no static %(discoverer)s config resolvable{_HEURISTIC}"
)
#: No static config and no [project] table: only a build lists the files.
NO_STATIC_LINE: Final = _line(
    f"no static %(discoverer)s config resolvable{_NO_PROJECT}"
)
#: A build-backend no discoverer reads; the Hatchling heuristic follows.
NOT_AWARE_LINE: Final = _line(f"{_NOT_AWARE}{_HEURISTIC}")
#: The same with no [project] table.
NOT_AWARE_NO_PROJECT_LINE: Final = _line(f"{_NOT_AWARE}{_NO_PROJECT}")
#: The same after --allow-build's build-and-read failed.
BUILD_FAILED_LINE: Final = _line(f"build-and-read failed and {_NOT_AWARE}{_HEURISTIC}")
#: The same with no [project] table.
BUILD_FAILED_NO_PROJECT_LINE: Final = _line(
    f"build-and-read failed and {_NOT_AWARE}{_NO_PROJECT}"
)
_UV_OVERRIDES: Final = "[tool.uv.build-backend] overrides the heuristic cannot see; "
_REAL_BUILD: Final = " for an exact file list from a real build"
#: uv_build overrides the heuristic does not read, without --allow-build.
_UV_OVERRIDES_LINE: Final = _line(f"{_UV_OVERRIDES}pass --allow-build{_REAL_BUILD}")
#: The same, as each surface asks for a build (the hook never builds; it
#: reads a Hatchling project).
UV_OVERRIDES_LINES: Final = Twins.no_hook(
    cli=_UV_OVERRIDES_LINE,
    library=Line(
        level="WARNING",
        template=f"DIR=%(dir)s: {_UV_OVERRIDES}set BuildOptions.allow=True"
        f"{_REAL_BUILD}",
        since="0.25.0",
    ),
)
#: setup.py passes file-selection keywords imperatively.
IMPERATIVE_LINE: Final = _line(
    "setup.py passes %(kwargs)s imperatively; file list read from static "
    "config may be incomplete"
)
#: The files a setuptools plugin takes from version control, without an answer.
TRACKED_FILES_LINE: Final = Line(
    level="WARNING",
    template="DIR=%(dir)s: no list of the files under version control; file list "
    "read from static config may be incomplete",
    since="0.26.0",
)
#: An installed plugin, not run nor loaded: whether it changes files is not known.
PLUGIN_NOT_RUN_LINE: Final = Line(
    level="WARNING",
    template="DIR=%(dir)s: an installed %(backend)s plugin is not run; file list read "
    "from static config may miss what it changes",
    since="0.26.0",
)
#: Flit's external-data with a version only importing the module gives.
FLIT_EXTERNAL_DATA_LINE: Final = _line(
    "no static version for [tool.flit.external-data] without running the "
    "module; external-data files left out"
)

FILE_DISCOVERY_NEEDS_BUILD: Final = Message(
    code="file-discovery-needs-build",
    condition="needs-build",
    lines=(
        NO_STATIC_HEURISTIC_LINE,
        NO_STATIC_LINE,
        NOT_AWARE_LINE,
        NOT_AWARE_NO_PROJECT_LINE,
        BUILD_FAILED_LINE,
        BUILD_FAILED_NO_PROJECT_LINE,
        *UV_OVERRIDES_LINES.members,
        IMPERATIVE_LINE,
        TRACKED_FILES_LINE,
        PLUGIN_NOT_RUN_LINE,
        FLIT_EXTERNAL_DATA_LINE,
    ),
    summary="The project's wheel file list cannot be read from static "
    "configuration; only a build gives it: no static config the backend's "
    "discoverer reads, a build-backend no discoverer reads (the line names "
    "it as declared), uv_build overrides the heuristic does not read, a "
    "setup.py passing file-selection keywords as code, an installed setuptools "
    "plugin that adds the files under version control where Git does not list "
    "them (no Git, another tool, a source archive), an installed PDM or "
    "setuptools plugin that may change the file list, or Flit "
    "external-data with a version only importing the module gives.",
    did=f"{_UNSUPPORTED} A setup.py passing keywords as code keeps the list "
    "static config gives, as does one whose tracked files Git does not list, "
    "or beside such a plugin; "
    "Flit's external-data files are left out.",
    effect="weaker",
    actor="user",
    advice="Tell the user that the SBOM's file list may differ from what a "
    f"build would put in the wheel, and why, as the line says. {_ALLOW_BUILD} "
    f"{_NO_RUN}",
    subject_key="DIR",
    since=_SINCE,
)

#: Two source files that map to one path in the wheel.
WHEEL_PATH_LINE: Final = _line(
    "two files map to wheel path %(entry)s; kept %(kept)s, dropped %(dropped)s"
)

FILE_DISCOVERY_CONFLICT: Final = Message(
    code="file-discovery-conflict",
    condition="conflict",
    lines=(WHEEL_PATH_LINE,),
    summary="Two different source files of a setuptools project map to the "
    "same path in the wheel (overlapping package_dir entries, for "
    "instance), so a build would keep only one of them; or two files of "
    "any project's list map to one path under a model directory (a "
    "force-include onto a file the package holds), a list no build writes.",
    did="A setuptools project: listed the first file found for that path "
    "and left the other out. Under a model directory: took the last listed "
    "(the line's kept) as the directory's file of that path, to tell "
    "whether the directory is a model and which files it lists; the "
    "document's file list is as the project lists it.",
    effect="thinner",
    actor="user",
    advice="Tell the user which wheel path two files map to, which was kept "
    "and which dropped, as the line says. They fix the overlapping "
    f"package_dir or packages settings. {_NO_RUN}",
    subject_key="DIR",
    since=_SINCE,
)

#: The patterns are matched in this process, which nothing can stop.
NO_LIMIT_LINE: Final = Line(
    level="WARNING",
    template="DIR=%(dir)s: no process to match its patterns in, so no time "
    "limit on them; %(error)s",
    since="0.26.1",
)

FILE_DISCOVERY_UNSAFE: Final = Message(
    code="file-discovery-unsafe",
    condition="unsafe",
    lines=(NO_LIMIT_LINE,),
    summary="Pitloom matches a project's patterns (its file list, its "
    "licence files, its version pattern) in a process of its own, so that it can "
    "stop one that takes "
    "too long. That process did not start (a "
    "program that holds its own Python and no interpreter to start, or a "
    "refusal of the system's).",
    did="Matched them in the process that runs Pitloom, for as long as that "
    "takes. The files found are the same.",
    effect="none",
    actor="user",
    advice="Tell the user that no time limit held for this project's file "
    "patterns, and why, as the line says. Only ending Pitloom stops "
    "a match that does not end. Do not read a project they do not trust this way "
    f"for them; {ASK_FIRST}",
    subject_key="DIR",
    since="0.26.1",
)

ENTRIES: Final = (
    FILE_DISCOVERY_UNUSABLE,
    FILE_DISCOVERY_NEEDS_BUILD,
    FILE_DISCOVERY_CONFLICT,
    FILE_DISCOVERY_UNSAFE,
)
