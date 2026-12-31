# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A project whose version is stated only as the placeholder ``UNKNOWN``
(``project-version-missing``): an ``INFO`` decision, said once when no
other source gives a version; a licence stated as a placeholder that gave
way to the project's own licence file (``metadata-no-effect/placeholder``);
one that names no licence, passed over for another statement that does
(``metadata-no-effect/no-license-named``), and the one a library caller set and
Pitloom did not use (``metadata-no-effect/caller-license``).

See also: :mod:`pitloom.messages.metadata` (the public names),
:mod:`pitloom.core.placeholder_words` (the placeholder words).
"""

from __future__ import annotations

from typing import Final

from pitloom.messages._types import ASK_FIRST, Line, Message

_NO_EDIT: Final = f"Do not edit the project for them; {ASK_FIRST}"

#: The version stated only as the placeholder, in the first file named.
VERSION_PLACEHOLDER_LINE: Final = Line(
    level="INFO",
    template="FILE=%(file)s: version stated as the placeholder UNKNOWN; "
    "the SBOM states no version",
)

PROJECT_VERSION_MISSING: Final = Message(
    code="project-version-missing",
    condition="missing",
    lines=(VERSION_PLACEHOLDER_LINE,),
    summary="The project states its version only as UNKNOWN, the word "
    "legacy setuptools writes for a missing one, in setup.py, setup.cfg, "
    "[tool.poetry], an sdist's PKG-INFO or pyproject.toml, a wheel's "
    "METADATA or a .dist-info or .egg-info beside the project, and no other "
    "source gives a version. The line names the first such file.",
    did="Wrote no version, and so no PURL, for the package: UNKNOWN is no "
    "version. Another source's version, when one is read, is written "
    "instead, with no line.",
    effect="none",
    actor="none",
    advice="Nothing to do: the SBOM states what the project holds, no "
    "version, and a check that needs a component version reports it "
    "missing. A real version set in the project is written in the next SBOM.",
    subject_key="FILE",
    since="0.26.0",
)

#: The project at *dir* states its licence as a placeholder (*license* as
#: written) in *source*, which gave way to the licence *expression* its
#: licence file *file* states.
LICENCE_PLACEHOLDER_LINE: Final = Line(
    level="INFO",
    template="DIR=%(dir)s: %(field)s: stated as the placeholder %(license)s "
    "in %(source)s, which states nothing; used %(expression)s, read from "
    "%(file)s",
)
#: The same in an sdist, *archive*.
LICENCE_PLACEHOLDER_SDIST_LINE: Final = Line(
    level="INFO",
    template=LICENCE_PLACEHOLDER_LINE.template.replace(
        "DIR=%(dir)s", "ARCHIVE=%(archive)s"
    ),
)
#: The same, given way to a licence file's own words, *expression*.
LICENCE_PLACEHOLDER_FOR_TEXT_LINE: Final = Line(
    level="INFO",
    template="FILE=%(file)s: %(field)s: stated as the placeholder %(license)s, "
    "which states nothing; used %(expression)s",
)

METADATA_NO_EFFECT_PLACEHOLDER: Final = Message(
    code="metadata-no-effect/placeholder",
    condition="no-effect",
    lines=(
        LICENCE_PLACEHOLDER_LINE,
        LICENCE_PLACEHOLDER_SDIST_LINE,
        LICENCE_PLACEHOLDER_FOR_TEXT_LINE,
    ),
    summary="The project states its licence only as a placeholder, UNKNOWN "
    "or NOASSERTION (any case), the words legacy setuptools and SPDX write "
    "for a licence not given, in setup.py, setup.cfg, pyproject.toml, "
    "[tool.poetry], an sdist's PKG-INFO or a .dist-info or .egg-info beside "
    "the project, no other source states one, and a licence file at the "
    "project root (COPYING, a CITATION.cff, a codemeta.json) or an sdist's "
    "pyproject.toml states a licence. The line names the file that states "
    "the placeholder and the one that states the licence, or the licence "
    "file's own words (LicenseRef-) that are declared.",
    did="Wrote the file's licence as the declared licence, and no "
    "NOASSERTION: a placeholder is no claim, so it gives way, as a "
    "dependency's does to its own licence files. NONE is a statement and "
    "stays. A file that states only a placeholder is passed over for a "
    "later one, and never gives way. Said once per project, file and value.",
    effect="none",
    actor="none",
    advice="Nothing to do: the SBOM states the licence the project's own "
    "file gives. A real licence set in the project metadata is written in "
    "the next SBOM, the file's then a second opinion.",
    subject_key="DIR",
    since="0.26.0",
)

#: A stated licence *license* that names none, read from *file*, passed over
#: for the licence *expression* another statement of the project declares.
LICENCE_PASSED_OVER_LINE: Final = Line(
    level="INFO",
    template="FILE=%(file)s: %(field)s: %(license)s names no SPDX licence; "
    "passed over for %(expression)s",
)
#: The same for a dependency, *package*, by its metadata.
PACKAGE_LICENCE_PASSED_OVER_LINE: Final = Line(
    level="INFO",
    template="PACKAGE=%(package)s: %(field)s: %(license)s names no SPDX "
    "licence; passed over for %(expression)s",
    since="0.26.0",
)

METADATA_NO_EFFECT_NO_LICENSE_NAMED: Final = Message(
    code="metadata-no-effect/no-license-named",
    condition="no-effect",
    lines=(LICENCE_PASSED_OVER_LINE, PACKAGE_LICENCE_PASSED_OVER_LINE),
    summary="The project, or a dependency's metadata, states a licence "
    "that is no SPDX licence and no family of licences (Dual, see "
    "LICENSE), and another statement of it, such as its LICENSE file or its "
    "License :: classifiers, declares one or several; or a model file states a "
    "placeholder (other, unknown) and a licence file of its directory a licence. "
    "The line names the file that states the value (PACKAGE= for a "
    "dependency), the value, and what is declared.",
    did="Left the value out of the declared licences; what is concluded, if "
    "anything, comes from the statements that name a licence. One that speaks of "
    "later versions of a GNU licence in words that are not read (GPL v3 or later, "
    "see the site) leaves none concluded. With nothing "
    "beside it, the value is the declared licence, as text, with no line. "
    "Said once per project, file and value.",
    effect="thinner",
    actor="user",
    advice="Tell the user which value was passed over and which licence the "
    "SBOM states: when the value restricts the licence, the "
    "file or the value is wrong. They state an SPDX expression, or a "
    f"LicenseRef- of their own, in the project metadata. {_NO_EDIT} For a "
    "dependency they can only check its licence and tell its maintainers.",
    subject_key="FILE",
    since="0.26.0",
)

#: The licence *license* a library caller in *file* set on metadata it read,
#: whose provenance is still of what *source* states, the licences *expression*.
CALLER_LICENCE_LINE: Final = Line(
    level="WARNING",
    template="FILE=%(file)s: %(field)s: %(license)s, set on metadata whose "
    "provenance still names %(source)s, does not replace the licence read; "
    "used %(expression)s",
)

METADATA_NO_EFFECT_CALLER_LICENSE: Final = Message(
    code="metadata-no-effect/caller-license",
    condition="no-effect",
    lines=(CALLER_LICENCE_LINE,),
    summary="A script that uses Pitloom as a library read a project's metadata "
    "and set another license_name on it, but kept the provenance of the "
    "licence Pitloom had read: that of several License :: classifiers, of a "
    "licence file, or of a value that names no licence (Dual). The line names "
    "the script, its value, the file the provenance is of, and the licence used.",
    did="Declared what that file states, as if license_name were not set. "
    "Said once per project and value.",
    effect="weaker",
    actor="caller",
    advice="Remove the entry of the licence in the metadata's provenance, or "
    "replace it with one of the new value, when setting license_name: the "
    "value is then declared as the script's. When the licence used is the "
    "right one, do not set license_name.",
    subject_key="FILE",
    since="0.26.0",
)

ENTRIES: Final = (
    PROJECT_VERSION_MISSING,
    METADATA_NO_EFFECT_PLACEHOLDER,
    METADATA_NO_EFFECT_NO_LICENSE_NAMED,
    METADATA_NO_EFFECT_CALLER_LICENSE,
)
