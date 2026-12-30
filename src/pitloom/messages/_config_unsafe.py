# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""``config-unsafe``: the ``[tool.pitloom]`` settings of a project fetched
from a Git URL, or of an sdist downloaded from a PyPI URL, which Pitloom does
not apply: the project is untrusted;
``config-unsafe/build-code``: the settings of its build configuration that
would have a file discovery run the repository's own code;
``config-unsafe/project-code``: the same of a local project, scanned without
``--allow-build``.

See also: :func:`pitloom.assemble.generate_git_project_sbom` and
:mod:`pitloom.cli.commands._remote` (the two routes that say the first),
:mod:`pitloom.assemble._generators_pypi` (its PyPI line),
:func:`pitloom.core._models_wheel_clone.warn_build_code_ignored` (the others).
"""

from __future__ import annotations

from typing import Final

from pitloom.messages._build import ALLOW_BUILD_NAMES
from pitloom.messages._surface import SURFACE_CLI, SURFACE_LIBRARY, Twins
from pitloom.messages._types import ASK_FIRST, Line, Message

#: Said when no ``--config`` (``pitloom_config=``) is given, after
#: :data:`~pitloom.messages.GIT_FRAME`.
CONFIG_UNSAFE_REMOTE_LINE: Final = Line(
    level="INFO",
    template="the repository's own [tool.pitloom] settings are ignored "
    "(untrusted); --config or pitloom_config= applies",
    since="0.25.0",
)

#: The same for an sdist downloaded from a PyPI URL, named by its file (so
#: a call naming no file says the Git line).
CONFIG_UNSAFE_PYPI_LINE: Final = Line(
    level="INFO",
    template="FILE=%(file)s: the downloaded sdist's own [tool.pitloom] settings "
    "are ignored (untrusted); --config or pitloom_config= applies",
)

CONFIG_UNSAFE: Final = Message(
    code="config-unsafe",
    condition="unsafe",
    lines=(CONFIG_UNSAFE_REMOTE_LINE, CONFIG_UNSAFE_PYPI_LINE),
    summary="The [tool.pitloom] settings of a project fetched from a Git URL, "
    "or of an sdist downloaded from a PyPI URL, if it has any, are not "
    "applied: they could point Pitloom at files, a registry or the network "
    "as the project chooses, and the project is untrusted.",
    did="Did not apply them: the run uses Pitloom's defaults, or the settings "
    "of --config (pitloom_config= in the library) when given, which also "
    "silences this line.",
    effect="none",
    actor="none",
    advice="the SBOM is generated with the defaults; settings the user trusts "
    "go in a file they pass with --config.",
    since="0.23.4",
)

CONFIG_UNSAFE_BUILD_CODE: Final = Message(
    code="config-unsafe/build-code",
    condition="unsafe",
    lines=(
        Line(
            level="WARNING",
            template="FILE=%(file)s: build-time code of the downloaded "
            "repository is not run; %(settings)s ignored",
        ),
    ),
    summary="The build configuration of a project fetched from a Git URL "
    "names Python code of the repository that listing the wheel's files "
    "would run: a Hatchling metadata hook, a setuptools cmdclass, "
    "a PDM build hook (pdm_build.py or custom-hook) or "
    "run-setuptools; or a setup.cfg [global] section, which sets "
    "setuptools' own options (where it reads files from, which command code "
    "it loads). The repository is untrusted, so that code is not run and "
    "those options are not set. The line names the file that holds the "
    "settings and the settings ignored.",
    did="Ignored those settings: no code of the repository ran, and the "
    "wheel's files were listed from the rest of the build configuration, "
    "which may miss a file that code would add.",
    effect="weaker",
    actor="user",
    advice="Tell the user that the repository's build configuration names "
    "code that Pitloom does not run on a downloaded repository, so the file "
    "list may miss what it would add. To have it, they clone the repository, "
    "review that code, and generate from the local copy. Do not clone or run "
    f"that code for them; {ASK_FIRST}",
    subject_key="FILE",
    since="0.23.4",
)


def _project_code(surface: str) -> Line:
    """The ``config-unsafe/project-code`` line on *surface*."""
    return Line(
        level="WARNING",
        template="FILE=%(file)s: the project's own build code is not run without "
        f"{ALLOW_BUILD_NAMES[surface]}; %(settings)s ignored, file list may miss "
        "what it adds",
    )


#: The hook runs in a build the user started, whose code runs anyway.
PROJECT_CODE_LINES: Final = Twins.no_hook(
    cli=_project_code(SURFACE_CLI), library=_project_code(SURFACE_LIBRARY)
)

#: The settings left out after the discovery that kept them failed.
PROJECT_CODE_FAILED_LINE: Final = Line(
    level="WARNING",
    template="FILE=%(file)s: files listed without the project's own build code, as "
    "listing them with it failed; %(settings)s ignored, file list may miss what "
    "it adds",
)
#: The same from ``loom enrich --project-dir``, with no option to run them.
PROJECT_CODE_NOT_OFFERED_LINE: Final = Line(
    level="WARNING",
    template="FILE=%(file)s: the project's own build code is not run; "
    "%(settings)s ignored, file list may miss what it adds",
)

CONFIG_UNSAFE_PROJECT_CODE: Final = Message(
    code="config-unsafe/project-code",
    condition="unsafe",
    lines=(
        *PROJECT_CODE_LINES.members,
        PROJECT_CODE_FAILED_LINE,
        PROJECT_CODE_NOT_OFFERED_LINE,
    ),
    summary="The build configuration of a local project names Python code of "
    "the project that listing the wheel's files would run: a custom Hatchling "
    "metadata hook, a setuptools cmdclass or command_packages, a PDM build "
    "hook (pdm_build.py or custom-hook) or run-setuptools. Code of a scanned "
    "project runs only with --allow-build. The line names the file that holds "
    "the settings and the settings ignored; one line is for a "
    "listing that failed with that code, --allow-build given, one for a "
    "command with no such option (loom enrich --project-dir, "
    "loom fragment list).",
    did="Ignored those settings: the wheel's files were listed from the rest "
    "of the build configuration, which may miss a file that code would add. "
    "The name and other metadata are read without running that code; with "
    "--allow-build a PDM version may come from it.",
    effect="weaker",
    actor="user",
    advice="Tell the user that the project's build configuration names code "
    "that Pitloom did not use, so the file list may miss what it would add. "
    "When the line names --allow-build, that runs it: only for a project they "
    "trust. Do not pass --allow-build or edit the project for them; "
    f"{ASK_FIRST}",
    subject_key="FILE",
    since="0.26.0",
)

ENTRIES: Final = (
    CONFIG_UNSAFE,
    CONFIG_UNSAFE_BUILD_CODE,
    CONFIG_UNSAFE_PROJECT_CODE,
)
