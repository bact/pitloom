# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""An installed package whose own metadata file cannot be used:
``installed-metadata-unusable/package``, its line and the problems it names,
and one of a package installed twice (``installed-metadata-ambiguous/package``).

See also: :mod:`pitloom.messages._installed_package_say` (the helpers),
:mod:`pitloom.messages._metadata_dynamic` (the family's entry for the
``.dist-info`` in a project directory) and
:mod:`pitloom.extract.env_left_out` (``loom env``, which says it) and
:mod:`pitloom.assemble.spdx3.deps_installed` (a project's dependency).
"""

from __future__ import annotations

from typing import Final

from pitloom.messages._types import ASK_FIRST, Line, Message

#: Why an installed package is not in ``pipdeptree``'s list
#: (:data:`PACKAGE_LEFT_OUT_LINE`'s ``why``): a closed table.
METADATA_NOT_UTF8: Final = "not UTF-8"
METADATA_REFUSED: Final = "could not be opened"
METADATA_ABSENT: Final = "no such file"
METADATA_NO_NAME: Final = "names no package"
METADATA_HEADERS_OVER_CAP: Final = "headers over the cap"
METADATA_OVER_CAP: Final = "cause not known, headers read up to the cap only"
PACKAGE_PROBLEMS: Final = (
    METADATA_NOT_UTF8,
    METADATA_REFUSED,
    METADATA_ABSENT,
    METADATA_NO_NAME,
    METADATA_OVER_CAP,
)

#: One installed package ``pipdeptree`` left out for its metadata file.
PACKAGE_LEFT_OUT_LINE: Final = Line(
    level="WARNING",
    template="FILE=%(file)s: metadata of an installed package: %(why)s; "
    "the package is left out",
)

#: One dependency whose metadata file was not read, by whether something else
#: (a pin, the lock) gives its version.
DEPENDENCY_NO_VERSION_LINE: Final = Line(
    level="WARNING",
    template="FILE=%(file)s: metadata of an installed package: %(why)s; "
    "the package is kept without a version, licence or authors from it",
)
DEPENDENCY_VERSION_ONLY_LINE: Final = Line(
    level="WARNING",
    template="FILE=%(file)s: metadata of an installed package: %(why)s; "
    "the package is kept without a licence or authors from it",
)
#: One dependency whose list of installed files the system refuses, so that
#: its licence files are not found.
DEPENDENCY_RECORD_LINE: Final = Line(
    level="WARNING",
    template="FILE=%(file)s: list of installed files: %(why)s; "
    "the package is kept without its licence files",
)
#: What :data:`DEPENDENCY_NO_VERSION_LINE` and
#: :data:`DEPENDENCY_VERSION_ONLY_LINE` say of a file.
UNREAD_PROBLEMS: Final = (
    METADATA_REFUSED,
    METADATA_ABSENT,
    METADATA_NO_NAME,
    METADATA_HEADERS_OVER_CAP,
)

INSTALLED_METADATA_UNUSABLE_PACKAGE: Final = Message(
    code="installed-metadata-unusable/package",
    condition="unusable",
    lines=(
        PACKAGE_LEFT_OUT_LINE,
        DEPENDENCY_NO_VERSION_LINE,
        DEPENDENCY_VERSION_ONLY_LINE,
        DEPENDENCY_RECORD_LINE,
    ),
    summary="The metadata file of a package installed in the environment "
    "'loom env' describes (METADATA of its .dist-info, PKG-INFO of its "
    ".egg-info) could not be opened, is not there, or has headers that are not "
    "UTF-8 or name no package; pipdeptree omits it silently. One with "
    "headers over Pitloom's cap is named too, its cause not always known. Or "
    "the file of a "
    "dependency installed where Pitloom runs could not be opened, is not there, "
    "is empty or has headers over the cap, or its RECORD could not be opened.",
    did="Left the package and its dependency relationships out of the SBOM, and "
    "went on: a package that only it requires is listed under the root. The "
    "root's provenance has a source outcome (failed) for each such file. A "
    "project's dependency stays, without what only that file gives.",
    effect="thinner",
    actor="user",
    advice="Tell the user which installed package (the directory in the line "
    "names it) is not in the SBOM, or is in it without what the line says. They "
    "make the file readable or reinstall the package, or remove one left "
    "from an uninstall, and run again. Do not reinstall or delete "
    f"it for them; {ASK_FIRST}",
    subject_key="FILE",
    since="0.26.0",
)

#: One installed copy of a package that ``pipdeptree`` lists from another.
OTHER_COPY_LINE: Final = Line(
    level="WARNING",
    template="FILE=%(file)s: metadata of another installed copy of %(package)s; "
    "%(entry)s in %(dir)s is described, this copy is left out",
)

INSTALLED_METADATA_AMBIGUOUS_PACKAGE: Final = Message(
    code="installed-metadata-ambiguous/package",
    condition="ambiguous",
    lines=(OTHER_COPY_LINE,),
    summary="A package is installed more than once in the environment 'loom env' "
    "describes: in two directories of its search path (a user's and the "
    "system's), or twice in one (an old .dist-info an interrupted upgrade "
    "left). pipdeptree lists one of them, silently.",
    did="Described the copy pipdeptree lists, the first Python finds, and left "
    "each other one, named by the line, out of the SBOM. The .egg-info of a "
    "source tree (its name has no version), as an editable install leaves "
    "beside its .dist-info, is not said.",
    effect="thinner",
    actor="user",
    advice="Tell the user which package is installed more than once, which copy "
    "the SBOM describes and which it leaves out, as the line says. They "
    "uninstall the one they do not mean and run again. Do not uninstall or "
    f"delete it for them; {ASK_FIRST}",
    subject_key="FILE",
    since="0.26.0",
)

_TWO_NAMES: Final = (
    "DIR=%(dir)s: named for %(in_folder)s, its metadata states %(in_metadata)s"
)
#: An installed directory that fits a project's dependency by one of its two names.
MISNAMED_VERSION_LINE: Final = Line(
    level="WARNING",
    template=f"{_TWO_NAMES}; only the version is taken, for %(package)s",
)
MISNAMED_NOTHING_LINE: Final = Line(
    level="WARNING", template=f"{_TWO_NAMES}; nothing is taken for %(package)s"
)
#: One in the environment ``loom env`` describes.
MISNAMED_LISTED_LINE: Final = Line(
    level="WARNING",
    template=f"{_TWO_NAMES}; which of the two is installed is not known",
)

INSTALLED_METADATA_UNUSABLE_NAME: Final = Message(
    code="installed-metadata-unusable/name",
    condition="unusable",
    lines=(MISNAMED_VERSION_LINE, MISNAMED_NOTHING_LINE, MISNAMED_LISTED_LINE),
    summary="An installed .dist-info or .egg-info directory is named for one "
    "package while the METADATA (PKG-INFO) in it states the name of another, so "
    "which of the two is installed is not known. pip and uv refuse a wheel that "
    "would leave such a directory; another installer, or a directory renamed or "
    "edited by hand, can.",
    did="Chose neither name. A project's dependency that one of the two names "
    "fits, and no copy installed under its own name, no pin and no lock gives a "
    "version, has the version when the directory and its metadata give the same "
    "one, and nothing else from it: no licence, author or URL. It has none "
    "when the two differ, one is missing or not read, when a requirement of "
    "the project pins the dependency (for another environment, say), when the "
    "project names both, or when several such directories do not agree; its "
    "provenance has a source outcome (failed) that says which. 'loom env' lists "
    "the package as pipdeptree does, by the name and version its metadata states.",
    effect="weaker",
    actor="user",
    advice="Tell the user which directory it is, the two names, and what the SBOM "
    "takes from it: what a line on a dependency says, or for 'loom env' the name "
    "and version of the metadata. They find out which package it is and "
    "reinstall that one, or remove the directory, and generate again. Do not "
    f"reinstall or delete it for them; {ASK_FIRST}",
    subject_key="DIR",
    since="0.26.1",
)

ENTRIES: Final = (
    INSTALLED_METADATA_AMBIGUOUS_PACKAGE,
    INSTALLED_METADATA_UNUSABLE_PACKAGE,
    INSTALLED_METADATA_UNUSABLE_NAME,
)
