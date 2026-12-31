# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A file Pitloom could not read and a directory it could not list:
``file-unreadable``, its variants ``file-unreadable/not-utf8``,
``file-unreadable/not-declared-encoding``,
``file-unreadable/outside-project``,
``file-unreadable/outside-repository``,
``file-unreadable/outside-model`` and ``file-unreadable/linked-hub-repo``,
and ``dir-unlistable``. A file or
directory that is absent is none of them: absent data is quiet.

The codes equal the evidence reasons of the same names
(:data:`pitloom.core.evidence.REASON_CODES`), which stay literals there, as
``over-cap`` does; ``tests/messages/test_drift_sources.py`` holds them equal.

See also: :mod:`pitloom.messages._file_unreadable_warning` (the helpers
every site warns through) and :data:`pitloom.messages._field_tables.READ_USES`
(what a file is read for).
"""

from __future__ import annotations

from typing import Final

from pitloom.messages._field_tables import NO_LICENCE, OUTSIDE, SCAN_USE
from pitloom.messages._file_unreadable_licence import (
    LICENSE_LINE,
    OUTSIDE_LICENSE_LINE,
)
from pitloom.messages._types import ASK_FIRST, Line, Message

#: The release that first prints an ``ERROR`` line for an SBOM given to read
#: (``file-unreadable`` and ``file-unreadable/not-utf8``: to import into an
#: ID registry or to embed); the entries' other lines print since their own
#: ``since``.
_SINCE_SBOM: Final = "0.25.0"

#: A file read for a purpose of the closed table.
FILE_LINE: Final = Line(
    level="WARNING", template="FILE=%(file)s: could not read %(use)s; %(failure)s"
)
#: A file of a package whose hash is over all its files.
PAYLOAD_LINE: Final = Line(
    level="WARNING",
    template=f"FILE=%(file)s: could not read {SCAN_USE}; %(failure)s; "
    "the package gets no hash",
    since="0.26.0",
)
#: A file read for a purpose of the closed table, where the read raises (a
#: Croissant document a dataset declaration names, an SBOM to import into an
#: ID registry or to embed).
FILE_ERROR_LINE: Final = Line(level="ERROR", template=FILE_LINE.template)
#: A file a project setting lists, read for that setting.
FIELD_LINE: Final = Line(
    level="WARNING",
    template="FILE=%(file)s: could not read for %(field)s; %(failure)s",
)
#: A model candidate whose header could not be read to confirm its format.
HEADER_LINE: Final = Line(
    level="WARNING",
    template="FORMAT=%(format)s FILE=%(file)s: could not read header; %(failure)s",
)
#: The same, where the read raises: the only model file of a folder named as
#: a model.
HEADER_ERROR_LINE: Final = Line(level="ERROR", template=HEADER_LINE.template)
#: A loom dataset directory whose card could not be read for a reason that
#: names no file of it (the current directory gone while the run lasts).
DIR_READ_LINE: Final = Line(
    level="WARNING",
    template="DIR=%(dir)s: could not read %(use)s; %(failure)s",
    since=_SINCE_SBOM,
)
#: The current directory gone (or not readable) where a path is resolved
#: against it: ``DIR=.``.
DIR_READ_ERROR_LINE: Final = Line(
    level="ERROR", template=DIR_READ_LINE.template, since="0.25.0"
)

FILE_UNREADABLE: Final = Message(
    code="file-unreadable",
    condition="unreadable",
    lines=(
        FILE_LINE,
        PAYLOAD_LINE,
        LICENSE_LINE,
        FIELD_LINE,
        HEADER_LINE,
        DIR_READ_LINE,
        FILE_ERROR_LINE,
        HEADER_ERROR_LINE,
        DIR_READ_ERROR_LINE,
    ),
    summary="A file Pitloom found or was named could not be read: the "
    "operating system refused it (no read permission, a directory above it "
    "without search permission, a file another program holds open on "
    "Windows) or the read failed (an I/O error, a file that is no regular "
    "file once opened). So is a licence file that is a link to nothing, in a "
    "loop, or with an overlong target (symbolic, or hard in an archive), or "
    "that lies in a ZIP archive Python imports from. A path named for Pitloom "
    "to read under a directory without search permission says so 'for the "
    "input check', not that it is not found. A refused wheel or sdist is said "
    "'for the SBOM', a project's own metadata file 'for the project "
    "metadata', a model file by its header. The DIR= line is a loom "
    "dataset directory whose card could not be read for a reason that names "
    "no file; as an ERROR, DIR=. is the current directory, gone or not "
    "readable.",
    did="Read nothing more of it and went on without what it holds, as the "
    "line says what it was read for: a file scan leaves the file out of the "
    "SBOM (loom embed-wheel keeps it, with the wheel's own hash), and a "
    "project's package, whose hash is over all its files, then has none and "
    "records the file as a source outcome; a hash "
    "leaves no verifiedUsing (a model's ID registry lookup is then not gated, "
    "and the ids of its own SBOM come from its name and version alone; "
    "a dataset's provenance says Basis: not-measured | Reason: "
    "file-unreadable); a licence file of the project, sdist or wheel leaves no "
    "licence concluded, as the line then ends, for it may state another; a "
    "project setting's field is not set from the file; "
    "the usage scan records no model reference from it; ID registry indexing "
    "leaves it out of the index; an ID registry file read again to save the "
    "ids a run added is not saved; no dependency pins are read from a lock "
    "file; a model whose header could not be read is not listed as an AI "
    "model; a model or dataset card (the DIR= line too) or a config or "
    "tokenizer file beside a model sets none of the fields it states; "
    "installed project metadata is ignored, and a setup.cfg or setup.py read "
    "beside a source that names the project leaves it read without it. As an "
    "ERROR, the command writes nothing and exits 1, and the library raises "
    "the error with its code: a Croissant document (the dataset declaration "
    "fails), an SBOM to import or embed, an ID registry file, a 'loom id "
    "generate' PATH, a configuration or project metadata file, a wheel, an "
    "sdist or a model file named for its SBOM, the only possible model file, "
    "or model directory's marker, of a directory named for a model SBOM, the "
    "input check, the current directory. A wheel of verify-wheel, "
    "validate-wheel or embed-wheel fails alone; the others go on.",
    effect="thinner",
    actor="user",
    advice="Tell the user which file could not be read and what the system "
    "reported, as the line says. They give the account Pitloom runs as read "
    "access to it (or close the program that holds it), or restore a damaged "
    "copy, and generate again. For a link, they restore the file it leads to or "
    "correct the link (in a published package, its maintainers do). Do not "
    "change permissions or ownership, or copy, move or replace the file, for "
    f"them; {ASK_FIRST}",
    subject_key="FILE",
)

#: A file that must be UTF-8 where the read raises (an ID registry file, a
#: configuration file, a setup.py).
NOT_UTF8_ERROR_LINE: Final = Line(
    level="ERROR",
    template="FILE=%(file)s: could not read %(use)s; not UTF-8: %(failure)s",
    since=_SINCE_SBOM,
)

#: The release that first prints the two lines of an SBOM.
_SINCE_SBOM_ENCODING: Final = "0.26.0"
_SAVE_AS_UTF8: Final = "save it as UTF-8 and %(again)s it again"
#: An SBOM whose first bytes prove the encoding it is in.
SBOM_ENCODING_LINE: Final = Line(
    level="ERROR",
    template="FILE=%(file)s: SBOM is %(text_encoding)s, not UTF-8 as JSON requires; "
    + _SAVE_AS_UTF8,
    since=_SINCE_SBOM_ENCODING,
)
#: An SBOM in an encoding its bytes do not prove.
SBOM_NOT_UTF8_LINE: Final = Line(
    level="ERROR",
    template="FILE=%(file)s: SBOM is not UTF-8 as JSON requires; " + _SAVE_AS_UTF8,
    since=_SINCE_SBOM_ENCODING,
)

FILE_UNREADABLE_NOT_UTF8: Final = Message(
    code="file-unreadable/not-utf8",
    condition="unreadable",
    lines=(
        Line(
            level="WARNING",
            template="FILE=%(file)s: could not read %(use)s; not UTF-8: %(failure)s",
        ),
        Line(
            level="WARNING",
            template="FILE=%(file)s: could not read for %(field)s; not UTF-8: "
            "%(failure)s",
        ),
        NOT_UTF8_ERROR_LINE,
        SBOM_ENCODING_LINE,
        SBOM_NOT_UTF8_LINE,
    ),
    summary="A text file Pitloom read is not UTF-8, the encoding it must be "
    "in: a requirements file or a file a setup.cfg directive lists, a "
    "Python file read for the model usage scan whose coding cookie names "
    "no other encoding, or names no usable codec (that cookie is "
    "ignored without a message), a file read for its "
    "file header whose line opening (after a comment marker) with an SPDX- "
    "tag or the word copyright, in its first 30 non-blank lines, is not "
    "UTF-8 (a Python file read as for the usage scan) "
    "(a WARNING:), or an SBOM "
    "given to embed or to import into an ID registry, an ID registry file "
    f"(an ERROR:, which prints since {_SINCE_SBOM}), or a configuration file "
    f"(an ERROR:); since {_SINCE_SBOM_ENCODING}, also a local Croissant "
    "document (an ERROR:), a config or tokenizer file beside a model (a "
    "WARNING:; a config file in UTF-16 or UTF-32 is read), and a JSON "
    "SBOM embedded in a wheel. An SBOM's line names UTF-16 or UTF-32 when "
    "its first bytes prove it.",
    did="Went on without what the file holds: the field is not set from it, "
    "the usage scan records no model reference from it, or no copyright, "
    "contributor, file type or licence is read from its header; a file beside "
    "a model sets none of the fields it states; an sdist's "
    "pyproject.toml read only for its declared authors gives them from "
    "PKG-INFO, without their declared order. For an SBOM, "
    "wrote nothing: to embed, no wheel; to import, no ID registry; for one "
    "embedded in a wheel, the wheel is reported STATUS=failed and the next is "
    "checked. For an ID registry or configuration file, wrote neither registry "
    "nor SBOM. For a Croissant document, the dataset declaration fails.",
    effect="thinner",
    actor="user",
    advice="Tell the user which file is not UTF-8 and what the line says of "
    "its encoding. They save it as UTF-8 (an SBOM: then embed or import it "
    "again) and run again. Do not convert, "
    f"edit or replace the file for them; {ASK_FIRST}",
    subject_key="FILE",
)

FILE_UNREADABLE_NOT_DECLARED_ENCODING: Final = Message(
    code="file-unreadable/not-declared-encoding",
    condition="unreadable",
    lines=(
        Line(
            level="WARNING",
            template="FILE=%(file)s: could not read %(use)s; not text of the "
            "encoding its coding cookie names: %(failure)s",
        ),
    ),
    summary="A Python file read for the model usage scan, or for its file "
    "header (for its file header), is not text of the "
    "encoding its coding cookie (a '# coding: <name>' comment in its first "
    "two lines) names, so Python could not run it either. The failure names "
    "the decoder that failed, which may be a family name such as charmap "
    "(for cp1252), not the name in the cookie. A file whose cookie names "
    "UTF-8, that has none, or that names no usable codec (ignored, and the "
    "file read as UTF-8, though Python would refuse it) says "
    "file-unreadable/not-utf8.",
    did="Went on without what the file holds: the usage scan records no "
    "model reference from it, or no copyright, contributor, file type or "
    "licence is read from its header.",
    effect="thinner",
    actor="user",
    advice="Tell the user which file is not text of the encoding it declares "
    "and what the decoder reported, as the line says. They correct the "
    "coding cookie, or save the file in the encoding it names, and generate "
    "again; for an installed dependency, only its maintainers can fix it. "
    f"Do not convert or edit the file for them; {ASK_FIRST}",
    subject_key="FILE",
    since="0.25.2",
)

FILE_UNREADABLE_OUTSIDE: Final = Message(
    code="file-unreadable/outside-project",
    condition="unreadable",
    lines=(
        Line(
            level="WARNING",
            template=f"FILE=%(file)s: could not read %(use)s; {OUTSIDE}",
        ),
        Line(
            level="WARNING",
            template=f"FILE=%(file)s: could not read for %(field)s; {OUTSIDE}",
        ),
        OUTSIDE_LICENSE_LINE,
    ),
    summary="A file a project setting names, or a licence file, leads outside "
    "the project directory (a .. or absolute path, or a symbolic link out), "
    "and Pitloom reads no file outside it: its content is no part of the "
    "project. For an installed dependency, the directory is its .dist-info.",
    did="Did not read it and went on without what it holds: the field is not "
    "set from it, or its licence text and copyright notices are not used. When "
    "the line ends so, no licence is concluded: the file may state another than "
    "the one declared.",
    effect="thinner",
    actor="user",
    advice="Tell the user which file lies outside the project and which "
    "setting or licence file names it, as the line says. They move or copy "
    "the file into the project, or point the setting at a file inside it, "
    "and generate again; for an installed dependency, only its maintainers "
    "can fix it. Do not move, copy or link files, or edit the setting, for "
    f"them; {ASK_FIRST}",
    subject_key="FILE",
)

#: A setting entry, named as written, and listed files, only counted.
OUTSIDE_REPOSITORY_LINE: Final = Line(
    level="WARNING",
    template="FILE=%(file)s: outside the downloaded repository; not read",
)
OUTSIDE_REPOSITORY_COUNT_LINE: Final = Line(
    level="WARNING",
    template="listed files outside the downloaded repository%(count)s; not read",
)
#: The same, of files that a package whose hash is over all
#: its files would have held.
PAYLOAD_OUTSIDE_LINE: Final = Line(
    level="WARNING",
    template="FILE=%(file)s: outside the downloaded repository; not read; "
    "the package gets no hash",
    since="0.26.0",
)
PAYLOAD_OUTSIDE_COUNT_LINE: Final = Line(
    level="WARNING",
    template="listed files outside the downloaded repository%(count)s; "
    "not read; the package gets no hash",
    since="0.26.0",
)
FILE_UNREADABLE_OUTSIDE_REPOSITORY: Final = Message(
    code="file-unreadable/outside-repository",
    condition="unreadable",
    lines=(
        OUTSIDE_REPOSITORY_LINE,
        OUTSIDE_REPOSITORY_COUNT_LINE,
        PAYLOAD_OUTSIDE_LINE,
        PAYLOAD_OUTSIDE_COUNT_LINE,
    ),
    summary="The build configuration of a project fetched from a Git URL lists "
    "files outside the downloaded repository (an absolute or .. path, as in "
    "a Hatchling force-include, or its .git directory), and Pitloom "
    "reads no file outside it: the repository is untrusted, and such a file "
    "is the host's (for a link: git-link-unsafe). A setting entry left "
    "out before the files are listed is named as the configuration writes it, "
    "one line each; files left out once listed are only counted, never named.",
    did="Did not read them and left them out of the SBOM: no hash, no "
    "copyright or licence text from their headers, no AI model metadata.",
    effect="thinner",
    actor="user",
    advice="Tell the user that the repository's build configuration names "
    "files outside it, which were left out, as the line says. To have them in "
    "the SBOM, they clone the repository, check what those paths name, and "
    "generate from the local copy. Do not clone or run on a local copy for "
    f"them; {ASK_FIRST}",
    subject_key="FILE",
    since="0.23.4",
)

#: A file of a model (in a model directory, beside a model file, a marker or
#: a card) that links out of the model's directory.
OUTSIDE_MODEL_LINE: Final = Line(
    level="WARNING",
    template="FILE=%(file)s: a link out of the model's directory; not read",
)
#: A licence file of a model's directory that is one: it may state a licence.
OUTSIDE_MODEL_LICENSE_LINE: Final = Line(
    level="WARNING",
    template=f"{OUTSIDE_MODEL_LINE.template}, {NO_LICENCE}",
    since="0.26.1",
)
#: A model file or model directory found in a directory or project scanned
#: that links out of it.
OUTSIDE_SCANNED_LINE: Final = Line(
    level="WARNING",
    template="FILE=%(file)s: a link out of the directory scanned; not read as a model",
)
#: The same two, where the link left out is why the folder named for a model
#: SBOM holds none.
OUTSIDE_MODEL_ERROR_LINE: Final = Line(
    level="ERROR", template=OUTSIDE_MODEL_LINE.template
)
OUTSIDE_SCANNED_ERROR_LINE: Final = Line(
    level="ERROR", template=OUTSIDE_SCANNED_LINE.template
)

FILE_UNREADABLE_OUTSIDE_MODEL: Final = Message(
    code="file-unreadable/outside-model",
    condition="unreadable",
    lines=(
        OUTSIDE_MODEL_LINE,
        OUTSIDE_MODEL_LICENSE_LINE,
        OUTSIDE_SCANNED_LINE,
        OUTSIDE_MODEL_ERROR_LINE,
        OUTSIDE_SCANNED_ERROR_LINE,
    ),
    summary="A file of a model is a link (symbolic, or a junction) out of "
    "the model's directory, and not into the blobs/ of the Hugging Face hub "
    "cache the directory is a snapshot of; or a model file or model "
    "directory found in a directory or project scanned is one out of it. "
    "Hashing or reading it would confirm the content of any file the user "
    "can read.",
    did="Listed the file with no hash and why, whatever digests a build "
    "holds of it, also when the file opened left the directory after the "
    "check, or a path leaves it by no reported link; in a project the model "
    "does not contain it, and the project's own file element of it keeps "
    "the digest its build reads (the build ships those bytes). A model file "
    "or directory scanned is not read as a model, nor a directory "
    "recognised by such a marker. Beside a licence file that is such a link, "
    "concluded no licence for the model. A link named as the model is read. As an "
    "ERROR, a directory named for a model SBOM holds no other model: no SBOM is "
    "written.",
    effect="thinner",
    actor="user",
    advice="Tell the user which link leads out, as the line says. To have it "
    "read, they replace the link with its file, point it inside, or name "
    "the model file itself. Do not copy, move or relink files for them; "
    f"{ASK_FIRST}",
    subject_key="FILE",
    since="0.26.0",
)

#: A hub cache snapshot reached through a link.
LINKED_HUB_LINE: Final = Line(
    level="WARNING",
    template="DIR=%(dir)s: in a Hugging Face cache whose repository "
    "directory or blobs/ is a link; its cache files not hashed; scan the "
    "model by its real path",
)
#: The same, where the directory named for a model SBOM holds no model
#: without those files.
LINKED_HUB_ERROR_LINE: Final = Line(level="ERROR", template=LINKED_HUB_LINE.template)

FILE_UNREADABLE_LINKED_HUB_REPO: Final = Message(
    code="file-unreadable/linked-hub-repo",
    condition="unreadable",
    lines=(LINKED_HUB_LINE, LINKED_HUB_ERROR_LINE),
    summary="A model's directory is a snapshot of a Hugging Face hub cache "
    "repository whose directory (models--org--name) or blobs/ is itself a "
    "link, so its snapshot links could reach any file: the cache's own "
    "exception for them does not hold. Said once per model, in place of a "
    "file-unreadable/outside-model line per file.",
    did="Listed each file of the model that links into that blobs/ with no "
    "hash and why, and read no fact from it; such a model file of a directory "
    "scanned is not read as a model. As an ERROR, the directory named for a "
    "model SBOM holds no other model: no SBOM is written.",
    effect="thinner",
    actor="user",
    advice="Tell the user the model was reached through a linked cache "
    "directory, as the line says. They scan the model by its real path and "
    "generate again; a linked cache root above the repository directory (a "
    "linked ~/.cache or HF_HOME) is fine. Do not move, copy or relink files "
    f"for them; {ASK_FIRST}",
    subject_key="DIR",
    since="0.26.0",
)

#: A directory listed for a purpose of the closed table.
DIR_LINE: Final = Line(
    level="WARNING", template="DIR=%(dir)s: could not list %(use)s; %(failure)s"
)
#: A directory that may hold files of a package whose hash is over them all.
PAYLOAD_DIR_LINE: Final = Line(
    level="WARNING",
    template="DIR=%(dir)s: could not list for file discovery; %(failure)s; "
    "the package gets no hash",
    since="0.26.0",
)
#: The same, where the listing raises (a directory named as a 'loom id
#: generate' PATH).
DIR_ERROR_LINE: Final = Line(
    level="ERROR", template=DIR_LINE.template, since=_SINCE_SBOM
)

DIR_UNLISTABLE: Final = Message(
    code="dir-unlistable",
    condition="unlistable",
    lines=(DIR_LINE, PAYLOAD_DIR_LINE, DIR_ERROR_LINE),
    summary="A directory could not be listed (no read or search permission): "
    "the files under it were not seen. The ERROR line, for a directory named "
    f"as a 'loom id generate' PATH, prints since {_SINCE_SBOM}; since 0.26.0 "
    "also for a project directory, a directory named for its model and the "
    "directory given to 'loom merge'.",
    did="Went on without them: file discovery leaves them out of the SBOM (a "
    "build backend that lists before it excludes can name a directory it "
    "would leave out anyway); a dataset directory gets no hash (Basis: "
    "not-measured | Reason: dir-unlistable); ID registry indexing leaves them "
    "out of the index; a model or dataset card in it is not found. As an "
    "ERROR, 'loom id generate' (a PATH to index) writes no registry and exits "
    "1, and the library raises ValueError with the code; for the others, no "
    "SBOM is written, and the library raises OSError or ValueError with the "
    "code.",
    effect="thinner",
    actor="user",
    advice="Tell the user which directory could not be listed and what the "
    "system reported, as the line says. They give the account Pitloom runs "
    "as read and search access to it and generate again. Do not change "
    f"permissions or ownership, or copy or move files, for them; {ASK_FIRST}",
    subject_key="DIR",
)

ENTRIES: Final = (
    FILE_UNREADABLE,
    FILE_UNREADABLE_NOT_UTF8,
    FILE_UNREADABLE_NOT_DECLARED_ENCODING,
    FILE_UNREADABLE_OUTSIDE,
    FILE_UNREADABLE_OUTSIDE_REPOSITORY,
    FILE_UNREADABLE_OUTSIDE_MODEL,
    FILE_UNREADABLE_LINKED_HUB_REPO,
    DIR_UNLISTABLE,
)
