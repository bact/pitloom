# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Project metadata Pitloom reads but cannot complete or settle, each a
``WARNING`` the read goes on past: a dynamic field only a build computes
(``dynamic-field-needs-build``) or whose backend's resolver failed
(``dynamic-field-unusable``); installed metadata that is not the project's
(``installed-metadata-unusable``) or one of several
(``installed-metadata-ambiguous``); two sources that disagree
(``metadata-conflict``); and a table or line the backend does not read
(``metadata-no-effect``).

See also: :mod:`pitloom.messages.metadata` (the public names),
:mod:`pitloom.messages._metadata_read` (what stops the read).
"""

from __future__ import annotations

from typing import Final

from pitloom.messages._build import ALLOW_BUILD_NAMES
from pitloom.messages._surface import SURFACE_CLI, SURFACE_LIBRARY, Twins
from pitloom.messages._types import ASK_FIRST, Line, Message

_SINCE: Final = "0.25.0"
#: What the user does not let an agent do.
_NO_EDIT: Final = f"Do not edit the project for them; {ASK_FIRST}"
#: What a build-only field leaves.
_BUILD_ONLY: Final = (
    "Where the project builds, its wheel or sdist states the value: an SBOM "
    "of it (loom wheel, an sdist with PKG-INFO) records it."
)

#: A PDM version source only running project code resolves.
PDM_SOURCE_LINE: Final = Line(
    level="WARNING",
    template="FILE=%(file)s: PDM version source %(value)s is not resolvable "
    "without running project code; version not recorded",
)


def _pdm_source_build(surface: str) -> Line:
    return Line(
        level="WARNING",
        template="FILE=%(file)s: PDM version source %(value)s is not resolved "
        f"without {ALLOW_BUILD_NAMES[surface]}, as it runs code of the project; "
        "version not recorded",
        since="0.26.0",
    )


#: One that is resolved where the user allows a build.
PDM_SOURCE_BUILD_LINES: Final = Twins.no_hook(
    cli=_pdm_source_build(SURFACE_CLI), library=_pdm_source_build(SURFACE_LIBRARY)
)

#: A version source that has a regular expression of the project's own run
#: (no code of it, but nothing stops one), not offered a build.
PDM_PATTERN_LINE: Final = Line(
    level="WARNING",
    template="FILE=%(file)s: PDM version source %(value)s is not resolved, as "
    "it can take time without end; version not recorded",
    since="0.26.1",
)


def _pdm_pattern_build(surface: str) -> Line:
    return Line(
        level="WARNING",
        template="FILE=%(file)s: PDM version source %(value)s is not resolved "
        f"without {ALLOW_BUILD_NAMES[surface]}, as it can take time without "
        "end; version not recorded",
        since="0.26.1",
    )


#: One that is resolved where the user allows a build.
PDM_PATTERN_BUILD_LINES: Final = Twins.no_hook(
    cli=_pdm_pattern_build(SURFACE_CLI), library=_pdm_pattern_build(SURFACE_LIBRARY)
)


def _hatch_pattern_build(surface: str) -> Line:
    return Line(
        level="WARNING",
        template="FILE=%(file)s: Hatchling version source %(value)s is not "
        f"resolved without {ALLOW_BUILD_NAMES[surface]}; version not recorded",
        since="0.26.1",
    )


#: ``[tool.hatch.version]`` with a ``pattern`` of the project's own, applied
#: where the user allows a build.
HATCH_PATTERN_BUILD_LINES: Final = Twins.no_hook(
    cli=_hatch_pattern_build(SURFACE_CLI),
    library=_hatch_pattern_build(SURFACE_LIBRARY),
)
#: An sdist's dynamic fields with no PKG-INFO to state them.
SDIST_DYNAMIC_LINE: Final = Line(
    level="WARNING",
    template="FILE=%(file)s: dynamic %(metadata_fields)s not resolved without "
    "PKG-INFO; skipped",
)

#: A version no reader finds without a build.
VERSION_LINE: Final = Line(
    level="WARNING",
    template="FILE=%(file)s: dynamic version (%(field)s) not read without a "
    "build; the SBOM states none, the SBOM of a built wheel may",
    since="0.26.1",
)

DYNAMIC_FIELD_NEEDS_BUILD: Final = Message(
    code="dynamic-field-needs-build",
    condition="needs-build",
    lines=(
        PDM_SOURCE_LINE,
        *PDM_SOURCE_BUILD_LINES.members,
        PDM_PATTERN_LINE,
        *PDM_PATTERN_BUILD_LINES.members,
        *HATCH_PATTERN_BUILD_LINES.members,
        SDIST_DYNAMIC_LINE,
        VERSION_LINE,
    ),
    summary="A [project] field is dynamic and only a build computes it: a "
    "PDM version source other than a file or SCM tag (a call into the "
    "project's code, a version_format, a version pattern or tag_regex of the "
    "project's own, a filter in the repository's own Git settings), a "
    "Hatchling version pattern of the project's own, an "
    "sdist's dynamic fields when the archive holds no "
    "PKG-INFO to state them, or a version of an SCM tag (hatch-vcs, "
    "uv-dynamic-versioning, setuptools-scm, poetry-dynamic-versioning), an "
    "environment variable, a file or attribute that holds no plain one, or a "
    "setuptools attribute whose package directory only running the project tells. "
    "A version that the build itself refuses, such as one that is not PEP 440, "
    "gives the same line. "
    "Pitloom runs project code to read metadata only where the line names "
    "--allow-build (a PDM version with a version_format or such a filter, or "
    "such a pattern of either); "
    "otherwise --allow-build builds for the file list only.",
    did="Read the project without the value: the SBOM records no version "
    "(or no such field) for it.",
    effect="thinner",
    actor="user",
    advice="Tell the user which field is not recorded and why, as the line "
    f"says. {_BUILD_ONLY} Where the line names --allow-build, a run with it "
    "takes the version as a build does, by the project's own code or "
    "pattern: only for a project they "
    "trust. Do not build or run it for them; "
    f"{ASK_FIRST}",
    subject_key="FILE",
    since=_SINCE,
)

#: PDM's version resolver raised.
PDM_FAILED_LINE: Final = Line(
    level="WARNING",
    template="FILE=%(file)s: PDM dynamic version not resolved; %(failure)s",
)
#: Hatchling would find no version with the project's own ``pattern``.
HATCH_FAILED_LINE: Final = Line(
    level="WARNING",
    template="FILE=%(file)s: Hatchling dynamic version not resolved; %(failure)s",
    since="0.26.1",
)
#: Flit's static reading of the module raised.
FLIT_FAILED_LINE: Final = Line(
    level="WARNING",
    template="FILE=%(file)s: Flit dynamic metadata not resolved; %(failure)s",
)

DYNAMIC_FIELD_UNUSABLE: Final = Message(
    code="dynamic-field-unusable",
    condition="unusable",
    lines=(PDM_FAILED_LINE, FLIT_FAILED_LINE, HATCH_FAILED_LINE),
    summary="A dynamic [project] field's backend resolver failed: pdm-backend "
    "reading the version from a file or SCM tag, flit-core reading the "
    "version and description from the module without importing it, or "
    "Hatchling's version pattern of the project's own, applied as Hatchling "
    "does, which finds no version in its file or is not a string. The "
    "failure is the resolver's.",
    did="Read the project without the value: the SBOM records no version "
    "(Flit: no version and no description) from the resolver.",
    effect="thinner",
    actor="user",
    advice="Tell the user which resolver failed and its failure, as the line "
    "says. The file the backend reads is often missing or malformed (a "
    "version file, a module docstring); they fix it and generate again. "
    f"{_NO_EDIT}",
    subject_key="FILE",
    since=_SINCE,
)

#: An installed-metadata directory with no METADATA or PKG-INFO.
NO_MARKER_LINE: Final = Line(
    level="WARNING", template="DIR=%(dir)s: %(entry)s has no %(file)s; ignored"
)
#: An installed-metadata directory naming another project.
OTHER_NAME_LINE: Final = Line(
    level="WARNING",
    template="DIR=%(dir)s: %(entry)s declares name %(name)s, not the "
    "project's; ignored",
)
#: An installed-metadata directory naming no project.
INSTALLED_NO_NAME_LINE: Final = Line(
    level="WARNING", template="DIR=%(dir)s: %(entry)s declares no name; ignored"
)
#: An installed-metadata directory whose name cannot be read.
INSTALLED_NAME_UNREAD_LINE: Final = Line(
    level="WARNING",
    template="DIR=%(dir)s: %(entry)s is damaged, its name cannot be read; ignored",
    since="0.26.0",
)

INSTALLED_METADATA_UNUSABLE: Final = Message(
    code="installed-metadata-unusable",
    condition="unusable",
    lines=(
        NO_MARKER_LINE,
        OTHER_NAME_LINE,
        INSTALLED_NO_NAME_LINE,
        INSTALLED_NAME_UNREAD_LINE,
    ),
    summary="A .dist-info or .egg-info directory in the project directory, "
    "read to complete the declared metadata, is not this project's: it has "
    "no METADATA (or PKG-INFO), or its metadata names no project, names "
    "another one (a renamed project, a stale install), or is damaged, so its "
    "name cannot be read (not UTF-8, no headers). One whose file cannot be "
    "opened says file-unreadable, for the project metadata.",
    did="Ignored that directory: the SBOM takes nothing from it.",
    effect="thinner",
    actor="user",
    advice="Tell the user which directory was ignored and why, as the line "
    "says. A stale one is removed, or the project reinstalled (pip install "
    "-e .), and the SBOM generated again. Do not delete or "
    f"install anything for them; {ASK_FIRST}",
    subject_key="DIR",
    since=_SINCE,
)

#: Several installed-metadata directories name the project.
CANDIDATES_LINE: Final = Line(
    level="WARNING",
    template="DIR=%(dir)s: several installed-metadata candidates (%(files)s); "
    "used %(entry)s",
)

INSTALLED_METADATA_AMBIGUOUS: Final = Message(
    code="installed-metadata-ambiguous",
    condition="ambiguous",
    lines=(CANDIDATES_LINE,),
    summary="More than one .dist-info or .egg-info directory in the project "
    "directory names the project (an old install left beside a new one).",
    did="Used the one the line names: a .dist-info before an .egg-info, "
    "then by name, so the same directories give the same choice. A version "
    "that another one states, when it differs from the one that stands, is in "
    "the conflict record of the version.",
    effect="weaker",
    actor="user",
    advice="Tell the user which directories were found and which was used, "
    "as the line says. They remove the stale ones and generate again. Do not "
    f"delete anything for them; {ASK_FIRST}",
    subject_key="DIR",
    since=_SINCE,
)

#: setup.py and setup.cfg give one field two values; setup.py wins.
SETUP_PY_KEPT_LINE: Final = Line(
    level="WARNING",
    template="DIR=%(dir)s: %(field)s: setup.py and setup.cfg disagree; kept "
    "setup.py's %(kept)s, dropped setup.cfg's %(dropped)s",
)
#: The same; setup.cfg wins.
SETUP_CFG_KEPT_LINE: Final = Line(
    level="WARNING",
    template="DIR=%(dir)s: %(field)s: setup.py and setup.cfg disagree; kept "
    "setup.cfg's %(kept)s, dropped setup.py's %(dropped)s",
)
#: The declared metadata and the installed one give one field two values.
INSTALLED_LINE: Final = Line(
    level="WARNING",
    template="DIR=%(dir)s: %(field)s: declared and installed metadata "
    "disagree; kept the declared %(kept)s, dropped the installed %(dropped)s",
)

#: An sdist's ``PKG-INFO`` and its archived ``pyproject.toml`` give one
#: field two values.
SDIST_MANIFEST_LINE: Final = Line(
    level="WARNING",
    template="ARCHIVE=%(archive)s: %(field)s: PKG-INFO and pyproject.toml "
    "disagree; kept %(kept)s of PKG-INFO, dropped %(dropped)s of pyproject.toml",
    since="0.26.0",
)

#: One file of metadata states two licences: a ``License`` field and a
#: classifier.
TWO_STATEMENTS_LINE: Final = Line(
    level="WARNING",
    template="FILE=%(file)s: %(field)s: the metadata states licences that differ; "
    "kept %(kept)s, dropped %(dropped)s",
    since="0.26.0",
)

#: The same for a dependency, *package*.
PACKAGE_TWO_STATEMENTS_LINE: Final = Line(
    level="WARNING",
    template="PACKAGE=%(package)s: %(field)s: the metadata states licences that "
    "differ; kept %(kept)s, dropped %(dropped)s",
    since="0.26.0",
)

#: ``embed-wheel --project-dir``: the project directory is another project
#: than the wheel, so its declared authors are not used.
EMBED_PROJECT_LINE: Final = Line(
    level="WARNING",
    template="DIR=%(dir)s: names project %(project_value)s, not the wheel's "
    "%(wheel_value)s; authors from the wheel METADATA",
)

METADATA_CONFLICT: Final = Message(
    code="metadata-conflict",
    condition="conflict",
    lines=(
        SETUP_PY_KEPT_LINE,
        SETUP_CFG_KEPT_LINE,
        INSTALLED_LINE,
        SDIST_MANIFEST_LINE,
        TWO_STATEMENTS_LINE,
        PACKAGE_TWO_STATEMENTS_LINE,
        EMBED_PROJECT_LINE,
    ),
    summary="Two sources of the project's metadata give one field two real "
    "values: setup.py and setup.cfg (a setup() keyword overrides the "
    "setup.cfg option, as setuptools does), the declared metadata and an "
    "installed .dist-info or .egg-info (a stale install), an sdist's "
    "PKG-INFO and its pyproject.toml (the ARCHIVE= line), or one source's "
    "licence field and its License :: classifiers (the FILE= line; PACKAGE= "
    "for a dependency's metadata). The DIR= line with 'names project' is an "
    "embed with a project directory (embed-wheel --project-dir) whose project "
    "is not the wheel's, by PEP 503 name; it prints since 0.25.0.",
    did="Recorded the value the line keeps and both values as a conflict in "
    "the field's provenance. For an embed's project directory, took the "
    "authors from the wheel's METADATA, not from the project.",
    effect="weaker",
    actor="user",
    advice="Tell the user which field disagrees, what was kept and what "
    "dropped, as the line says. They make the sources agree (or reinstall "
    f"the project) and generate again. {_NO_EDIT} For a dependency they can "
    "only check its licence and tell its maintainers.",
    subject_key="DIR",
    since=_SINCE,
)

#: A [tool.poetry] table (``field``: ``[tool.poetry.extras]``,
#: ``[tool.poetry.dependencies]``) Poetry does not read because [project]
#: declares the keys it reads instead (``metadata_fields``).
POETRY_TABLE_LINE: Final = Line(
    level="WARNING",
    template="FILE=%(file)s: %(field)s not read: Poetry reads [project] "
    "%(metadata_fields)s instead; ignored",
)
#: [tool.poetry] keys a backend other than Poetry's does not read.
POETRY_BACKEND_LINE: Final = Line(
    level="WARNING",
    template="FILE=%(file)s: [tool.poetry] %(entries)s not read: build-backend "
    "%(backend)s does not read them; ignored",
)
#: pip option lines in a requirements file setuptools reads.
PIP_OPTIONS_LINE: Final = Line(
    level="WARNING",
    template="FILE=%(file)s: %(field)s: pip option lines %(entries)s, which "
    "setuptools does not accept; skipped",
)

METADATA_NO_EFFECT: Final = Message(
    code="metadata-no-effect",
    condition="no-effect",
    lines=(
        POETRY_TABLE_LINE,
        POETRY_BACKEND_LINE,
        PIP_OPTIONS_LINE,
    ),
    summary="A project declares something its build backend does not read: a "
    "[tool.poetry] table or keys Poetry ignores because [project] declares "
    "the same, [tool.poetry] keys under another build backend, or pip option "
    "lines (-r, --index-url) in a requirements file setuptools reads for "
    "tool.setuptools.dynamic.",
    did="Read the project as its build backend does, without them.",
    effect="none",
    actor="user",
    advice="Tell the user which declaration has no effect and why, as the "
    "line says; the SBOM states what a build would. They move or remove it "
    f"if it was meant to apply. {_NO_EDIT}",
    subject_key="FILE",
    since=_SINCE,
)

#: ``[project] license`` declared empty, so the installed metadata's
#: licence is used.
DECLARED_EMPTY_LINE: Final = Line(
    level="INFO",
    template="DIR=%(dir)s: %(field)s: declared empty, which states nothing; "
    "used the installed value %(license)s",
)

METADATA_NO_EFFECT_EMPTY: Final = Message(
    code="metadata-no-effect/empty",
    condition="no-effect",
    lines=(DECLARED_EMPTY_LINE,),
    summary="pyproject.toml states project.license, or its "
    "project.license.text, as an empty or blank text, which states nothing, "
    "and an installed .dist-info or .egg-info beside the project states a "
    "licence.",
    did="Wrote the installed metadata's licence (NONE too) as the declared "
    "licence, as for a licence not declared at all; no conflict is "
    "recorded. Said once per field. An installed placeholder states "
    "nothing either: no line, and a licence file that replaces it says so "
    "(metadata-no-effect/placeholder).",
    effect="weaker",
    actor="none",
    advice="Nothing to do: the installed metadata can be stale, so the "
    "licence is less sure. Set a value in the declared metadata to use it "
    "in place of the installed one.",
    subject_key="DIR",
    since="0.26.0",
)

ENTRIES: Final = (
    DYNAMIC_FIELD_NEEDS_BUILD,
    DYNAMIC_FIELD_UNUSABLE,
    INSTALLED_METADATA_UNUSABLE,
    INSTALLED_METADATA_AMBIGUOUS,
    METADATA_CONFLICT,
    METADATA_NO_EFFECT,
    METADATA_NO_EFFECT_EMPTY,
)
