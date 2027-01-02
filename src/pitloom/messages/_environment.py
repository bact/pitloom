# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The installed environment ``loom env`` could not read,
``environment-unreadable``, and which one it describes,
``environment-ambiguous``, or a summary when it is Pitloom's own.
``pipdeptree --json`` lists what is installed; when it fails to run, exits
with an error, or prints what is not its flat ``--json`` list, no SBOM is
written. What it printed is third-party text: the ``output`` field masks a
credential in it, cuts it and escapes it.

See also: :mod:`pitloom.messages._environment_say` (the errors),
:mod:`pitloom.extract.env` (where they are raised) and
:mod:`pitloom.messages.dependencies` (the public names).
"""

from __future__ import annotations

from typing import Final

from pitloom.messages._summary import Summary
from pitloom.messages._types import ASK_FIRST, Line, Message

#: What ``loom env`` runs, as its lines name it.
_PIPDEPTREE: Final = "pipdeptree"

#: ``pipdeptree`` exited with an error: its last line of output.
EXITED_LINE: Final = Line(
    level="ERROR",
    template=f"{_PIPDEPTREE} exited with code %(exit_code)s; last output: %(output)s",
)
#: The interpreter Pitloom runs in has no ``pipdeptree``.
NOT_INSTALLED_LINE: Final = Line(
    level="ERROR",
    template=f"{_PIPDEPTREE} is not installed in the Python that runs Pitloom; "
    f"install it there (pip install {_PIPDEPTREE})",
    since="0.26.0",
)
#: ``pipdeptree`` could not be started (no interpreter at the path).
NOT_RUN_LINE: Final = Line(
    level="ERROR", template=f"could not run {_PIPDEPTREE}; %(failure)s"
)
#: ``pipdeptree`` printed what is not JSON.
NOT_JSON_LINE: Final = Line(
    level="ERROR", template=f"{_PIPDEPTREE} output is not JSON; %(failure)s"
)
#: ``pipdeptree`` printed what is over a limit of the parser.
NOT_PARSED_LINE: Final = Line(
    level="ERROR",
    template=f"{_PIPDEPTREE} output not parsed; %(failure)s",
    since="0.26.0",
)
#: ``pipdeptree`` printed JSON that is not its flat ``--json`` list.
SHAPE_LINE: Final = Line(
    level="ERROR",
    template=f"{_PIPDEPTREE} output is not its --json list: %(why)s",
)

#: ``pipdeptree``, or the described interpreter asked where its packages are,
#: ran past the time limit and was killed. ``FILE=`` is the Python asked.
TIMED_OUT_LINE: Final = Line(
    level="ERROR",
    template="FILE=%(file)s: no answer within %(duration)s, the "
    "environment-listing limit; no environment described",
    since="0.26.1",
)

#: Why a JSON output is not the flat list (:data:`SHAPE_LINE`'s ``why``):
#: a closed table, one per check.
NOT_A_LIST: Final = "expected a JSON list"
NO_PACKAGE_KEY: Final = "expected 'package' with a string 'key' per node"
NO_DEPENDENCY_KEY: Final = "expected 'dependencies' entries with a string 'key'"
SHAPE_PROBLEMS: Final = (NOT_A_LIST, NO_PACKAGE_KEY, NO_DEPENDENCY_KEY)

#: What :data:`EXITED_LINE` says when ``pipdeptree`` printed nothing.
NO_OUTPUT: Final = "(no output)"

#: The directory a variable names as the active environment cannot be used, by
#: the variable and why.
GONE_LINES: Final = {
    variable: Line(
        level="ERROR",
        template=f"DIR=%(dir)s: {variable} names it as the active environment, but "
        "%(why)s; no environment described",
        since="0.26.0",
    )
    for variable in ("VIRTUAL_ENV", "CONDA_PREFIX")
}

ENVIRONMENT_UNREADABLE: Final = Message(
    code="environment-unreadable",
    condition="unreadable",
    lines=(
        EXITED_LINE,
        NOT_INSTALLED_LINE,
        NOT_RUN_LINE,
        NOT_JSON_LINE,
        NOT_PARSED_LINE,
        SHAPE_LINE,
        TIMED_OUT_LINE,
        *GONE_LINES.values(),
    ),
    summary="'loom env' (the library: generate_env_sbom) could not read the "
    "installed environment: pipdeptree, which lists it, is not installed "
    "in the interpreter Pitloom runs under, exited with an error (the line "
    "shows its last line of output), could not be started, or printed what "
    "is not its flat --json "
    "list (a pipdeptree too old or too new, or a wrapper printing other "
    "text); or it did not answer in time. Or the directory VIRTUAL_ENV, else "
    "CONDA_PREFIX, names cannot be used: it is not there (an environment "
    "deleted while active), is not a directory, or cannot be looked at.",
    did="Wrote no SBOM: the command exits 1; the library raises RuntimeError "
    "carrying the code. No other environment is described in place of one that "
    "cannot be used.",
    effect="not-written",
    actor="user",
    advice="Tell the user what the line says. Where pipdeptree is not "
    "installed where Pitloom runs, they install it there (pip install "
    "pipdeptree) and run again. Where the environment cannot be used, they "
    "activate the right one, or none (deactivate), and run again. Past the "
    "time limit, they check that Python and its disk. Do not "
    "install or make anything for them; ask first, and with nobody to ask, "
    "report it only.",
    since="0.25.0",
)

#: One package listed under no usable name, no metadata file saying why.
PACKAGE_NAME_LINE: Final = Line(
    level="WARNING",
    template=f"PACKAGE=%(package)s: {_PIPDEPTREE} gives no usable name; "
    "the package is left out",
)
#: One whose version holds U+FFFD, no other line saying it.
PACKAGE_VERSION_LINE: Final = Line(
    level="WARNING",
    template=f"PACKAGE=%(package)s: {_PIPDEPTREE} gives a version that holds "
    "U+FFFD; taken as not stated",
)

ENVIRONMENT_UNREADABLE_PACKAGE: Final = Message(
    code="environment-unreadable/package",
    condition="unreadable",
    lines=(PACKAGE_NAME_LINE, PACKAGE_VERSION_LINE),
    summary="pipdeptree lists a package of the environment 'loom env' describes "
    "with a blank name, or with U+FFFD, the replacement character, in its name "
    "or version, which none can hold. It writes a NUL or another control "
    "character so. Said when no other line names the cause.",
    did="Left out a package without a usable name, with its dependency "
    "relationships, and recorded a source outcome (failed) in the root "
    "package's provenance. Kept one without a usable version, with none stated. "
    "The run goes on.",
    effect="thinner",
    actor="user",
    advice="Tell the user which package is not in the SBOM, or has no version "
    "there. Its installed metadata is damaged: they reinstall it and run again. "
    f"Do not reinstall it for them; {ASK_FIRST}",
    since="0.26.0",
)

#: The environment described is not Pitloom's own.
ACTIVE_ENVIRONMENT_LINE: Final = Line(
    level="INFO",
    template="FILE=%(file)s: Python of the active environment, not the one "
    "Pitloom runs in; the active environment is described",
)

ENVIRONMENT_AMBIGUOUS: Final = Message(
    code="environment-ambiguous",
    condition="ambiguous",
    lines=(ACTIVE_ENVIRONMENT_LINE,),
    summary="A virtual or conda environment is active (VIRTUAL_ENV, else "
    "CONDA_PREFIX) and Pitloom runs in another one, so 'loom env' could "
    "describe either. pipdeptree, which lists the packages, takes the active "
    "one.",
    did="Described the active environment: the list of packages, and the "
    "licence, author, files and other details of each, are read there. Nothing "
    "is read from the environment Pitloom runs in.",
    effect="none",
    actor="none",
    advice="Nothing to fix when the active environment is the one to describe. "
    "Else run 'loom env' with that one active, or with none active for the one "
    "Pitloom runs in.",
    subject_key="FILE",
    since="0.26.0",
)

#: The interpreter of the active environment gives no search path.
SEARCH_PATH_LINE: Final = Line(
    level="WARNING",
    template="FILE=%(file)s: Python of the active environment does not say where "
    "its packages are; their licence, author and files are not read there",
)

ENVIRONMENT_UNREADABLE_SEARCH_PATH: Final = Message(
    code="environment-unreadable/search-path",
    condition="unreadable",
    lines=(SEARCH_PATH_LINE,),
    summary="pipdeptree listed the packages of the active environment, but its "
    "Python, asked for sys.path, failed or answered with something else.",
    did="Wrote each package with its name, version and dependencies, and what "
    "PyPI states of it, unless offline. Nothing was taken from the environment "
    "Pitloom runs in instead.",
    effect="thinner",
    actor="user",
    advice="Tell the user that no installed metadata or licence file of the "
    "packages was read, and which Python did not answer: they check that it runs, "
    "and run again. Do not repair the environment for them; "
    f"{ASK_FIRST}",
    subject_key="FILE",
    since="0.26.0",
)

#: The directory a variable names as the active environment holds no Python, by
#: the variable.
PASSED_OVER_LINES: Final = {
    variable: Line(
        level="WARNING",
        template=f"DIR=%(dir)s: {variable} names it as the active environment, but "
        "it holds no Python; passed over",
    )
    for variable in ("VIRTUAL_ENV", "CONDA_PREFIX")
}

ENVIRONMENT_UNREADABLE_NO_PYTHON: Final = Message(
    code="environment-unreadable/no-python",
    condition="unreadable",
    lines=tuple(PASSED_OVER_LINES.values()),
    summary="VIRTUAL_ENV or CONDA_PREFIX names the active environment of 'loom "
    "env', and that directory holds no Python: a damaged environment, or a conda "
    "one made without Python. One that cannot be used is environment-unreadable.",
    did="Passed it over: described the one the other variable names, else the one "
    "Pitloom runs in. An INFO line names the Python of the one described.",
    effect="weaker",
    actor="user",
    advice="Tell the user which directory was passed over and which environment the "
    "SBOM describes instead: it may not be the one they meant. They activate the "
    "right one, or none (deactivate), and run again. Do not make an environment "
    f"for them; {ASK_FIRST}",
    subject_key="DIR",
    since="0.26.0",
)

#: The environment described is Pitloom's own.
OWN_ENVIRONMENT: Final = Summary(
    template="FILE=%(file)s: the Python Pitloom runs in; its environment is "
    "described; to describe another, activate that one alone and run again",
    meaning="Which environment 'loom env' describes, when it is Pitloom's own: "
    "under uvx or pipx it holds Pitloom and what Pitloom needs, not the user's "
    "packages. If the user's was meant, activate it, with no other active, and "
    "run again. No code, as nothing is undecided. For another active environment "
    "the line is environment-ambiguous.",
    topic="dependencies",
)

ENTRIES: Final = (
    ENVIRONMENT_UNREADABLE_NO_PYTHON,
    ENVIRONMENT_UNREADABLE_SEARCH_PATH,
    ENVIRONMENT_UNREADABLE,
    ENVIRONMENT_UNREADABLE_PACKAGE,
    ENVIRONMENT_AMBIGUOUS,
)
SUMMARIES: Final = (OWN_ENVIRONMENT,)
