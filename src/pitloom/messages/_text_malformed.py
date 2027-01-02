# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""``text-malformed``: text Pitloom read holds lone surrogates, which no
UTF-8 output can hold (in a licence value, each is replaced with U+FFFD).
``text-malformed/not-utf8``: Core Metadata Pitloom read is not UTF-8.
``text-malformed/no-headers``: no header can be read in it.
``text-malformed/record``: an installed ``RECORD`` is damaged.
``text-malformed/registry``: a name the ID registry is to hold does, so it
is left out (``WARNING``) or refused (``ERROR``).

See also: :mod:`pitloom.messages._text_malformed_warning` (the one helper
every site says it through) and
:func:`pitloom.core.untrusted_text.escape_lone_surrogates` (how each is
written).
"""

from __future__ import annotations

from typing import Final

from pitloom.messages._registry_file import REGISTRY_PREFIX, UNENCODABLE
from pitloom.messages._types import ASK_FIRST, Line, Message

#: What every line says was done.
_WRITTEN: Final = "lone surrogates written as \\uXXXX"

#: Text read from a file, or an SBOM file element named by its name.
FILE_LINE: Final = Line(level="WARNING", template=f"FILE=%(file)s: {_WRITTEN}")
#: An SBOM element other than a file, named by its ``spdxId`` (else the
#: ``@id`` of a blank node, else its type).
ELEMENT_LINE: Final = Line(
    level="WARNING", template=f"ELEMENT=%(spdx_id)s: {_WRITTEN}", since="0.25.0"
)
#: Text read from the report of a run of the Model Provenance Kit.
RUN_LINE: Final = Line(
    level="WARNING", template=f"RUN=%(run)s: {_WRITTEN}", since="0.26.0"
)
#: Text read from a model file, its format named first.
MODEL_LINE: Final = Line(
    level="WARNING", template=f"FORMAT=%(format)s FILE=%(file)s: {_WRITTEN}"
)

#: A file whose name, written as text, is that of another in the SBOM.
SAME_SPELLING_LINE: Final = Line(
    level="WARNING",
    template="FILE=%(file)s ELEMENT=%(spdx_id)s: written as another element's "
    "name; both listed",
    since="0.26.0",
)

#: A licence value, its lone surrogates replaced (the value is all the line
#: can name: a licence is read from many sources).
LICENSE_LINE: Final = Line(
    level="WARNING",
    template="LICENSE=%(license)s: lone surrogates replaced with U+FFFD",
    since="0.25.0",
)

TEXT_MALFORMED: Final = Message(
    code="text-malformed",
    condition="malformed",
    lines=(
        FILE_LINE,
        ELEMENT_LINE,
        MODEL_LINE,
        RUN_LINE,
        SAME_SPELLING_LINE,
        LICENSE_LINE,
    ),
    summary="Text Pitloom read holds lone surrogates (U+D800 to U+DFFF), which "
    "UTF-8 cannot hold: a JSON or YAML \\ud800 escape in a file (a model's "
    "metadata, a model or dataset card, a Croissant document, an SBOM "
    "fragment, a licence value, the report of a Model Provenance Kit run), or a "
    "file name that is not UTF-8. For the SBOM itself, the line names the first "
    "element holding one: a file by its name (FILE=), any other "
    "element by its spdxId (ELEMENT=; a blank node by its @id "
    "as read, else its type); for a licence value, the "
    "value (LICENSE=); for a report, the run (RUN=). A second line says that a "
    "name written so is also the name of another element "
    "of the SBOM (a file literally named \\udcXX).",
    did="Wrote each lone surrogate as the six characters \\udXXX, in the SBOM "
    "and in its provenance, and went on; said once per file (once per SBOM "
    "for element names). In a licence value (the LICENSE= line), replaced "
    "each with U+FFFD instead, said once per value. Two elements whose names "
    "read alike stay two elements, each with its own spdxId and digests.",
    effect="weaker",
    actor="user",
    advice="Tell the user which file (or element, licence value or run) holds "
    "lone surrogates, as the line says, and that the SBOM shows each as "
    "\\udXXX (U+FFFD in a licence value), not as the character the source "
    "meant. If the exact text matters, they correct the "
    "source (a proper escape, a UTF-8 file name) and generate again. Do not "
    f"rename or edit files for them; {ASK_FIRST}",
    subject_key="FILE",
    since="0.23.0",
)

#: What each line of a Core Metadata file that is not UTF-8 says was done.
_REPLACED: Final = "not UTF-8; what does not decode was read as U+FFFD"
#: The Core Metadata of a project, wheel or sdist.
METADATA_FILE_LINE: Final = Line(
    level="WARNING", template=f"FILE=%(file)s: {_REPLACED}"
)
#: The installed Core Metadata of a dependency, or of a package of ``loom env``
#: that a second folder installs too.
METADATA_PACKAGE_LINE: Final = Line(
    level="WARNING", template=f"PACKAGE=%(package)s: installed metadata: {_REPLACED}"
)
#: What is added when a ``Name`` or a ``Version`` did not decode.
_UNSTATED: Final = "; %(identity)s taken as not stated"
METADATA_FILE_UNSTATED_LINE: Final = Line(
    level="WARNING", template=METADATA_FILE_LINE.template + _UNSTATED
)
METADATA_PACKAGE_UNSTATED_LINE: Final = Line(
    level="WARNING", template=METADATA_PACKAGE_LINE.template + _UNSTATED
)
#: A file that is UTF-8, its ``Name`` or ``Version`` replaced before.
_REPLACED_BEFORE: Final = "%(identity)s holds U+FFFD; taken as not stated"
IDENTITY_FILE_LINE: Final = Line(
    level="WARNING", template=f"FILE=%(file)s: {_REPLACED_BEFORE}"
)
IDENTITY_PACKAGE_LINE: Final = Line(
    level="WARNING",
    template=f"PACKAGE=%(package)s: installed metadata: {_REPLACED_BEFORE}",
)
TEXT_MALFORMED_NOT_UTF8: Final = Message(
    code="text-malformed/not-utf8",
    condition="malformed",
    lines=(
        METADATA_FILE_LINE,
        METADATA_PACKAGE_LINE,
        METADATA_FILE_UNSTATED_LINE,
        METADATA_PACKAGE_UNSTATED_LINE,
        IDENTITY_FILE_LINE,
        IDENTITY_PACKAGE_LINE,
    ),
    summary="The Core Metadata Pitloom read is not UTF-8, the encoding it must "
    "be in: a wheel's METADATA, an sdist's PKG-INFO or that of a .dist-info or "
    ".egg-info beside the project (FILE=), or the installed metadata of a "
    "dependency (PACKAGE=). Most often an old build wrote it as Latin-1. The "
    "long description is not counted: no SBOM holds it. A line that says "
    "U+FFFD is held is of a file that is UTF-8 (an sdist's pyproject.toml, too): "
    "an earlier tool replaced a byte of the name or version that was not.",
    did="Read what is not UTF-8 as U+FFFD, the replacement character, and "
    "went on: a value that held it (a summary, an author's name) is in the "
    "SBOM with U+FFFD in its place, and its claim does not say so. A name or a "
    "version that held it is taken as not stated, and the line says which: a "
    "wheel without a name is 'unknown' in the SBOM and has no package URL, and so "
    "is an sdist whose pyproject.toml states none; a dependency keeps the name the "
    "project declares. The "
    "other values are as the file states them.",
    effect="weaker",
    actor="user",
    advice="Tell the user which file or package it is, and that a U+FFFD in "
    "its values stands for a character Pitloom could not read. If the exact "
    "text matters, the project that built it builds it again with UTF-8 "
    f"metadata, or they install a release that is. Do not edit it for "
    f"them; {ASK_FIRST}",
    subject_key="FILE",
    since="0.26.0",
)

#: What each line of a Core Metadata file without headers says.
_NO_HEADERS: Final = "no header can be read; Pitloom takes no value from it"
NO_HEADERS_FILE_LINE: Final = Line(
    level="WARNING", template=f"FILE=%(file)s: {_NO_HEADERS}"
)
NO_HEADERS_PACKAGE_LINE: Final = Line(
    level="WARNING",
    template=f"PACKAGE=%(package)s: installed metadata: {_NO_HEADERS}",
)

TEXT_MALFORMED_NO_HEADERS: Final = Message(
    code="text-malformed/no-headers",
    condition="malformed",
    lines=(NO_HEADERS_FILE_LINE, NO_HEADERS_PACKAGE_LINE),
    summary="The first line of the Core Metadata Pitloom read is no header "
    "(Name: value), so none can be read in it: a wheel's METADATA or an "
    "sdist's PKG-INFO (FILE=), or the installed metadata of a dependency "
    "(PACKAGE=). It is damaged, in another encoding (UTF-16), or not Core "
    "Metadata; that of a dependency in a ZIP archive on sys.path may also be "
    "a damaged member, empty, not there, or have headers over the cap. A UTF-8 "
    "byte-order mark alone does not cause it.",
    did="Took no value from it and went on: a wheel is 'unknown' in the SBOM, "
    "without a version or package URL, and so is an sdist whose pyproject.toml "
    "states neither; a dependency has what the project declares of it, and the "
    "licence files it installed. In 'loom env' a package has the name and "
    "version pipdeptree gives it, which may read past what stopped Pitloom.",
    effect="weaker",
    actor="user",
    advice="Tell the user which file or package it is, and that the SBOM states "
    "nothing from its metadata. The project that built it builds it again, or "
    f"they install the package again. Do not edit it for them; {ASK_FIRST}",
    subject_key="FILE",
    since="0.26.0",
)

#: The ``RECORD`` of a dependency, some of its rows not read.
RECORD_LINE: Final = Line(
    level="WARNING",
    template="PACKAGE=%(package)s: installed RECORD: could not be read in full; "
    "a licence file it lists may be left out",
)

TEXT_MALFORMED_RECORD: Final = Message(
    code="text-malformed/record",
    condition="malformed",
    lines=(RECORD_LINE,),
    summary="The RECORD of an installed dependency, the list of its files, is "
    "damaged where its licence files may be: a path in its .dist-info is not "
    "UTF-8 or holds a comma and is not in quotes, the file is in another "
    "encoding (UTF-16), a quote that is never closed takes in the rows after it, "
    "or the file is a damaged member of a ZIP archive on sys.path.",
    did="Read the licence files whose rows can be read, and no other, and went "
    "on: the licence and copyright of the package may be stated from fewer "
    "files than it has, or not at all.",
    effect="weaker",
    actor="user",
    advice="Tell the user which package it is, and that a licence file of it may "
    "not be in the SBOM. They install the package again. Do not edit its RECORD "
    f"for them; {ASK_FIRST}",
    since="0.26.0",
)

#: A name ``IdRegistry.register`` is given (a ``-e`` NAME, a library call).
REGISTRY_NAME_LINE: Final = Line(
    level="ERROR",
    template=f"{REGISTRY_PREFIX}%(registry_part)s %(value)s {UNENCODABLE}",
)
#: An SBOM element whose key or ``spdxId`` an import or harvest leaves out.
REGISTRY_NAME_SKIPPED_LINE: Final = Line(
    level="WARNING", template=f"{REGISTRY_NAME_LINE.template}; skipped"
)
#: A file ``loom id generate`` leaves out of the index for its name.
REGISTRY_FILE_NAME_LINE: Final = Line(
    level="WARNING",
    template=f"{REGISTRY_PREFIX}PATH %(path)s: name {UNENCODABLE}; not indexed",
)

TEXT_MALFORMED_REGISTRY: Final = Message(
    code="text-malformed/registry",
    condition="malformed",
    lines=(REGISTRY_NAME_LINE, REGISTRY_NAME_SKIPPED_LINE, REGISTRY_FILE_NAME_LINE),
    summary="A name the ID registry is to hold holds lone surrogates (U+D800 "
    "to U+DFFF), which its UTF-8 file cannot hold: a file name that is not "
    "UTF-8 (loom id generate), the name or spdxId of an SBOM element (a "
    "\\ud800 escape; loom id import, or the registry update of a run), or "
    "a name given to IdRegistry.register (a -e NAME). The value is shown "
    "escaped.",
    did="Left it out: the file is not indexed, the element's id is not "
    "recorded, and the run goes on. As an ERROR (a name given to register "
    "it), nothing is registered: 'loom id generate' exits 1 and writes no "
    "registry; the library raises ValueError carrying the code.",
    effect="thinner",
    actor="user",
    advice="Tell the user which name the ID registry cannot hold, as the line "
    "shows it escaped, and that it has no pinned id. They rename the file to "
    "a UTF-8 name, or correct the SBOM or the name given, and run again. Do "
    f"not rename or edit files for them; {ASK_FIRST}",
    since="0.25.0",
)

ENTRIES: Final = (
    TEXT_MALFORMED,
    TEXT_MALFORMED_NOT_UTF8,
    TEXT_MALFORMED_NO_HEADERS,
    TEXT_MALFORMED_RECORD,
    TEXT_MALFORMED_REGISTRY,
)
