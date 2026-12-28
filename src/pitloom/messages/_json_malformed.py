# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""``json-malformed``: a JSON document Pitloom was given to read (a
Croissant document, PyPI's release metadata, an SBOM to embed or import, an
ID registry file) does not parse, or its top level is no object. The read
raises; an ID registry file re-read to save a run's ids says the same as a
``WARNING`` (:func:`~pitloom.messages._registry_save_say.say_save_failure`),
and so does a Hugging Face config or tokenizer file beside a local model
(:mod:`pitloom.extract._model_sidecars`) and a project's ``codemeta.json``
(:mod:`pitloom.extract._license_codemeta`).
An SBOM given to read that starts with a byte order mark, which JSON text
must not have, is read without it, with a ``WARNING``
(``json-malformed/bom``).

See also: :func:`pitloom.extract._extract_utils.fetch_json` (a Croissant
document), :mod:`pitloom.extract.remote._http_fetch` (PyPI's JSON API),
:func:`pitloom._sbom_format.refuse_unusable_given_sbom` (an SBOM to embed
or to import into an ID registry),
:func:`pitloom._sbom_document.refuse_broken_member` (one embedded in a
wheel), :mod:`pitloom.id_registry._format` (an
ID registry file).
"""

from __future__ import annotations

from typing import Final, TypedDict

from pitloom.core.json_encoding import parser_limit
from pitloom.messages._types import ASK_FIRST, Line, Message

#: The release that first prints the entry, for a Croissant document.
_SINCE: Final = "0.23.0"
#: The release that first prints it for PyPI's release metadata.
_SINCE_PYPI: Final = "0.24.0"
#: The release that first prints it for an SBOM to embed or import, and for
#: an ID registry file.
_SINCE_SBOM: Final = "0.25.0"
#: The release that first prints it for a file beside a local model.
_SINCE_SIDECAR: Final = "0.26.0"
#: The release that first prints it for an SBOM embedded in a wheel.
_SINCE_BROKEN: Final = "0.26.0"

#: The release that first tells a limit of the parser from invalid JSON.
_SINCE_LIMIT: Final = "0.26.0"

#: A document the JSON parser refused.
NOT_JSON_LINE: Final = Line(
    level="ERROR", template="FILE=%(file)s: not valid JSON %(use)s; %(failure)s"
)
#: A document a limit of the parser stopped (nesting, the digits of an
#: integer), which may be valid JSON.
NOT_PARSED_LINE: Final = Line(
    level="ERROR",
    template="FILE=%(file)s: JSON not parsed %(use)s; %(failure)s",
    since=_SINCE_LIMIT,
)
#: A document whose top level is an array, a string, a number or a literal.
NOT_OBJECT_LINE: Final = Line(
    level="ERROR", template="FILE=%(file)s: not a JSON object %(use)s"
)

JSON_MALFORMED: Final = Message(
    code="json-malformed",
    condition="malformed",
    lines=(
        NOT_JSON_LINE,
        NOT_PARSED_LINE,
        NOT_OBJECT_LINE,
        Line(level="WARNING", template=NOT_JSON_LINE.template, since=_SINCE_SBOM),
        Line(level="WARNING", template=NOT_PARSED_LINE.template, since=_SINCE_LIMIT),
        Line(level="WARNING", template=NOT_OBJECT_LINE.template, since=_SINCE_SBOM),
    ),
    summary="A JSON document Pitloom was given to read does not parse, or "
    "its top level is not an object; the line says which document by what it "
    "was read for: a Croissant document, PyPI's release metadata, or an SBOM "
    "given to embed or to import into an ID registry, or an ID registry file; "
    f"since {_SINCE_BROKEN}, also an SBOM embedded in a wheel under a name that "
    "says SPDX 3 (.spdx3.json), which 'loom verify-wheel' and 'loom "
    "validate-wheel' check, and a file given to 'loom fragment validate'; "
    f"as a WARNING (since {_SINCE_SIDECAR}), also a Hugging Face config file "
    "(config.json, generation_config.json, tokenizer_config.json) beside a "
    "local model or of a Hugging Face model, said 'for the model config', or a "
    "local model's tokenizer.json, said "
    "'for the tokenizer', which is not parsed but walked for the count of "
    "its vocabulary: the line names what the walk could not follow (a "
    "string never closed, an escape JSON does not have, a "
    "bracket that closes nothing); and a project's codemeta.json, read for "
    "its licence. A file that is not UTF-8 is "
    "file-unreadable/not-utf8. The 'JSON not parsed' line is for a document "
    "over a limit of the parser (arrays and objects nested too deeply, an "
    "integer of too many digits), which may be valid JSON. "
    f"The lines print since {_SINCE} for a Croissant document, {_SINCE_PYPI} "
    f"for PyPI's release metadata and {_SINCE_SBOM} for an SBOM and an ID "
    "registry file.",
    did="Read nothing of it: the call raises ValueError carrying the code "
    "(for PyPI's release metadata, RemoteSourceError, code "
    "pypi.response-invalid), and a command exits 1. For a Croissant "
    "document, the dataset declaration (loom.add_dataset with croissant=, or "
    "read_croissant) fails; for PyPI's release metadata of a PyPI URL, no "
    "SBOM is written; for an SBOM to embed, no wheel is changed; for one to "
    "import, the ID registry is not written; for one embedded in a wheel, the "
    "wheel is reported failed (STATUS=failed) and the next one is checked; for "
    "files given to 'loom fragment validate', each such file is named and none is "
    "checked; for "
    "an ID registry file, no registry and no SBOM is written, and the file is "
    "left as it is. As a "
    "WARNING (an ID registry file read again to save the ids a run added, "
    "after its SBOM is built), nothing is saved and the SBOM stands; a model "
    "config file sets none of the fields it states, and a tokenizer.json "
    "gives no vocabulary size (the model is still listed, with what its own "
    "file and the other files beside it state, and the file with its hash; "
    "the SBOM records the file: Outcome failed, Reason source-malformed); a "
    "codemeta.json gives no licence, and the project's other licence sources "
    "are read.",
    effect="not-written",
    actor="user",
    advice="Tell the user which document is not valid JSON, was not parsed, "
    "or is not a JSON object, and what the parser reported, as the line "
    "says. They fix or replace a local file (for an SBOM, generate it again; "
    "for an ID "
    "registry, restore it from version control: deleting it loses every id "
    "it pins) and run again; "
    "PyPI's answer is not theirs to fix, so they retry later. Do not edit, "
    f"regenerate or replace the document for them; {ASK_FIRST}",
    subject_key="FILE",
    since=_SINCE,
)

#: An SBOM given to read (``embed-wheel --sbom``, ``loom id import``) that
#: starts with a UTF-8 byte order mark.
BOM_DROPPED_LINE: Final = Line(
    level="WARNING",
    template="FILE=%(file)s: SBOM starts with a byte order mark, which JSON "
    "text must not have; dropped",
)

JSON_MALFORMED_BOM: Final = Message(
    code="json-malformed/bom",
    condition="malformed",
    lines=(BOM_DROPPED_LINE,),
    summary="An SBOM given to read ('embed-wheel --sbom', 'loom id import') "
    "starts with a UTF-8 byte order mark (U+FEFF): RFC 8259 section 8.1 "
    "says JSON text must not, and a reader that does not drop it fails.",
    did="Read the SBOM without the mark; embed-wheel embeds it without the "
    "mark. The exit status does not change.",
    effect="none",
    actor="user",
    advice="Tell the user the SBOM file starts with a byte order mark, as the "
    "line says, only if they asked about it: Pitloom read it without one. "
    "They save the file as UTF-8 without a byte order mark for other "
    f"readers. Do not edit the file for them; {ASK_FIRST}",
    subject_key="FILE",
    since=_SINCE_SBOM,
)


class JsonFailure(TypedDict):
    """What :func:`json_failure` gives ``emit`` or an error."""

    line: Line
    failure: BaseException


def json_failure(exc: BaseException, level: str = "ERROR") -> JsonFailure:
    """The ``line`` and ``failure`` of a :data:`JSON_MALFORMED` at *level* for
    *exc*, what :func:`json.loads` raised: :data:`NOT_PARSED_LINE` for a limit
    of the parser (:func:`~pitloom.core.json_encoding.parser_limit`), else
    :data:`NOT_JSON_LINE`."""
    limit = parser_limit(exc)
    said, failure = (NOT_JSON_LINE, exc) if limit is None else (NOT_PARSED_LINE, limit)
    line = next(
        ln
        for ln in JSON_MALFORMED.lines
        if (ln.level, ln.template) == (level, said.template)
    )
    return {"line": line, "failure": failure}


ENTRIES: Final = (JSON_MALFORMED, JSON_MALFORMED_BOM)
