# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The lines for a package whose metadata and licence file, or two of whose
licence files, state licences that differ, and for a model file and the card
beside it (``license-conflict/license-file``).

See also: :mod:`pitloom.messages.licence_conflicts` (the public names) and
:mod:`pitloom.extract._license_root_file_conflict` (what says it).
"""

from __future__ import annotations

from typing import Final

from pitloom.messages._types import Line, Message

#: The project: *file* is the licence file, *source* the metadata; a model:
#: *file* is its card, *source* the model file.
FILE_DIFFERS_LINE: Final = Line(
    level="WARNING",
    template="FILE=%(file)s: %(field)s: the file states "
    "%(file_license)s, %(source)s states %(license)s; each is declared",
)
#: The same for a dependency, *package*; *path* is the file.
PACKAGE_FILE_DIFFERS_LINE: Final = Line(
    level="WARNING",
    template="PACKAGE=%(package)s: %(field)s: %(path)s states "
    "%(file_license)s, the metadata states %(license)s; each is declared",
)
#: Two files of the project that differ, its metadata with neither.
FILES_DIFFER_LINE: Final = Line(
    level="WARNING",
    template="FILE=%(file)s: %(field)s: the file states "
    "%(file_license)s, %(other_path)s states %(license)s; each is declared",
)
#: The same for a dependency, *package*.
PACKAGE_FILES_DIFFER_LINE: Final = Line(
    level="WARNING",
    template="PACKAGE=%(package)s: %(field)s: %(path)s states "
    "%(file_license)s, %(other_path)s states %(license)s; each is declared",
)

LICENSE_FILE_CONFLICT: Final = Message(
    code="license-conflict/license-file",
    condition="conflict",
    lines=(
        FILE_DIFFERS_LINE,
        PACKAGE_FILE_DIFFERS_LINE,
        FILES_DIFFER_LINE,
        PACKAGE_FILES_DIFFER_LINE,
    ),
    summary="The metadata of a project, or of a dependency (the PACKAGE= line), states "
    "one licence and a file of the package (LICENSE, COPYING, CITATION.cff, "
    "codemeta.json) another, neither a more precise form of the other: "
    "Proprietary or Apache-2.0 beside the MIT text. The line names the first "
    "such file. When the metadata differs from none, it names the first two "
    "files that differ from each other (LICENSE-GPL, LICENSE-MIT); not the "
    "COPYING.LESSER (LGPL) and COPYING (GPL) of one package, as the LGPL adds "
    "to the GPL, nor files that all state licences a license-ambiguous line "
    "named. Or a model file states one licence and a licence file of the "
    "model's own directory another, or the model card beside it, read with "
    "--enrich or loom enrich: FILE= is that file or card. With "
    "--no-read-dependency-license-files the files of a dependency are read only"
    " when its metadata names no SPDX licence, or a list of which one name is "
    "only a family's.",
    did="Declared each licence and recorded a conflict in the provenance (loom "
    "enrich: in the fragment); "
    "concluded none, unless a library caller concludes one. Two sources of "
    "the metadata that differ have a line of their own (metadata-conflict). "
    "Said once per package.",
    effect="weaker",
    actor="user",
    advice="Tell the user which licence each of the two named states: "
    "one is out of date, the package has parts under each, its user may choose "
    "one (LICENSE-MIT, LICENSE-APACHE), or the file holds the text the licence "
    "builds on (the GPL's beside the LGPL, the plain text beside an "
    "exception, the GPL-3.0 text beside GPL-2.0-or-later), which needs no "
    "change, though the line stays. In the other cases they make the two "
    "agree, or state the licence of the whole project in project.license as an "
    "SPDX license expression that names each: MIT AND Apache-2.0 when both "
    "apply, MIT OR Apache-2.0 when the user may choose. Then generate again. Do "
    "not choose one or edit the SBOM. For a dependency they can only check its "
    "licence and tell its maintainers. For a model, only its publisher can say "
    "which is right.",
    subject_key="FILE",
    since="0.26.0",
)

#: A licence that a merge drops from a model, as a document of it declares
#: another.
CONCLUSION_DROPPED_LINE: Final = Line(
    level="WARNING",
    template="Merge: ELEMENT=%(spdx_id)s: licence concluded by Pitloom dropped, as "
    "another document states one that differs; each is declared, none concluded; "
    "dropped %(dropped)s",
)

#: The same, as a document of it read what leaves the licence open.
CONCLUSION_REFUSED_LINE: Final = Line(
    level="WARNING",
    template="Merge: ELEMENT=%(spdx_id)s: licence concluded by Pitloom dropped, as "
    "another document concludes none and says why; dropped %(dropped)s",
    since="0.26.1",
)

LICENSE_FRAGMENT_CONFLICT: Final = Message(
    code="license-conflict/fragment",
    condition="conflict",
    lines=(CONCLUSION_DROPPED_LINE, CONCLUSION_REFUSED_LINE),
    summary="In a merge, one document concludes a licence for a model, by "
    "Pitloom's own rules, and another, such as the fragment of loom enrich, "
    "declares a licence for it that differs, or one whose text or element is in no "
    "document merged. Or another is Pitloom's SBOM of the model with its licence "
    "files, which declares the licence and concludes none, for a text that it "
    "could not read as a licence. A document whose author concludes a "
    "licence has a line of its own (generated-value-conflict).",
    did="Kept each declared licence and dropped Pitloom's conclusion with its "
    "provenance, as loom model --enrich concludes none there. Said once per "
    "model.",
    effect="weaker",
    actor="user",
    advice="Tell the user which licence was dropped and which the model declares "
    "in the merged SBOM. Only the publisher of the model can say which is right. "
    "Do not choose one or edit the SBOM.",
    subject_key="ELEMENT",
    since="0.26.1",
)

ENTRIES: Final = (LICENSE_FILE_CONFLICT, LICENSE_FRAGMENT_CONFLICT)
