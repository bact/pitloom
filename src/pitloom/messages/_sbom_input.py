# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""An SBOM Pitloom was given to read (``embed-wheel --sbom``, ``loom id
import``) that it cannot use: one named as SPDX 3 that is another format
(``sbom-wrong-format``), or one whose content fails a check
(``sbom-invalid``). ``ERROR``: nothing is written (``sbom-invalid`` also
has a ``WARNING`` line for an SBOM namespace the registry does not take).

An SBOM that is not UTF-8, not valid JSON or not a JSON object says
``file-unreadable/not-utf8`` and ``json-malformed``, read ``for the SBOM``.

``spdx3-validate``'s own findings are relayed before the ``sbom-invalid``
line of each document (``spdx3-validate: `` and its text, no code:
:mod:`pitloom.messages._sbom_validation_say`).

See also: :mod:`pitloom.messages._validation_network` (a check that could not
run), :mod:`pitloom._sbom_format` and :mod:`pitloom._embed_generate`
(the ``--sbom`` reader), :mod:`pitloom.id_registry._sbom_read`.
"""

from __future__ import annotations

from typing import Final

from pitloom.messages._types import ASK_FIRST, Line, Message

_SINCE: Final = "0.25.0"

#: A file named ``.spdx3.json`` whose content is not SPDX 3 JSON-LD.
NOT_SPDX3_LINE: Final = Line(
    level="ERROR",
    template="FILE=%(file)s: named .spdx3.json but not SPDX 3 JSON-LD",
)

SBOM_WRONG_FORMAT: Final = Message(
    code="sbom-wrong-format",
    condition="wrong-format",
    lines=(NOT_SPDX3_LINE,),
    summary="An SBOM given to embed or to import into an ID registry is named "
    "as SPDX 3 JSON-LD (.spdx3.json) but holds another format (a CycloneDX "
    "document, say).",
    did="Wrote nothing: no wheel is changed and no ID registry written; the "
    "command exits 1, the library raises ValueError carrying the code.",
    effect="not-written",
    actor="user",
    advice="Tell the user which file is named as SPDX 3 but is not, as the "
    "line names it. They give the right file, or rename it to match its "
    f"format, and run again. Do not rename or convert the file for them; {ASK_FIRST}",
    subject_key="FILE",
    since=_SINCE,
)

#: An SBOM that fails ``spdx3-validate`` before it is embedded.
SBOM_NOT_VALID_LINE: Final = Line(
    level="ERROR",
    template="FILE=%(file)s: SBOM is not valid; no wheel was written",
)
#: An SBOM whose ``@graph`` is not a list.
SBOM_GRAPH_NOT_LIST_LINE: Final = Line(
    level="ERROR", template="FILE=%(file)s: SBOM @graph is not a list"
)
#: An SBOM whose ``@graph`` holds something that is not an object.
SBOM_GRAPH_ELEMENT_LINE: Final = Line(
    level="ERROR",
    template="FILE=%(file)s: SBOM @graph holds an element that is not an object",
)
#: An SBOM with an object that names one key twice: readers disagree on
#: which value counts (Python's last, others the first), so a check on one
#: reading leaves the other in the bytes embedded.
SBOM_DUPLICATE_KEY_LINE: Final = Line(
    level="ERROR",
    template="FILE=%(file)s: SBOM holds an object with a key given twice",
)

#: An SBOM the SPDX 3 reader refuses (an object with no type, a property
#: of the wrong kind) when it is imported into an ID registry.
SBOM_UNREADABLE_LINE: Final = Line(
    level="ERROR",
    template="FILE=%(file)s: SBOM cannot be read as SPDX 3; %(failure)s",
)

#: An SBOM imported into an empty ID registry, whose namespace cannot be
#: the registry's.
SBOM_NAMESPACE_LINE: Final = Line(
    level="WARNING",
    template="FILE=%(file)s: SBOM namespace %(namespace_problem)s; the ID "
    "registry keeps its own, not %(namespace)s",
)

#: The prefix of each line of ``spdx3-validate``'s own text relayed.
VALIDATOR_PREFIX: Final = "spdx3-validate: "
#: Where a validation line sends a reader for the validator's words.
VALIDATOR_ABOVE: Final = "spdx3-validate says why above"

#: A document ``spdx3-validate`` found findings in, relayed before it.
DOCUMENT_INVALID_LINE: Final = Line(
    level="ERROR",
    template="FILE=%(file)s: not valid SPDX 3 (%(number)s finding(s) above)",
)
#: Findings of the documents merged (``loom fragment validate`` of several).
MERGED_INVALID_LINE: Final = Line(
    level="ERROR",
    template="the SBOMs together are not valid SPDX 3 (%(number)s finding(s) above)",
)
#: A document ``spdx3-validate`` could not load (bad JSON, an unknown
#: ``@context``).
NOT_VALIDATED_LINE: Final = Line(
    level="ERROR",
    template=f"FILE=%(file)s: could not be validated; {VALIDATOR_ABOVE}",
)
#: Documents ``spdx3-validate`` could not load together (versions that differ).
NONE_VALIDATED_LINE: Final = Line(
    level="ERROR",
    template=f"the SBOMs could not be validated; {VALIDATOR_ABOVE}",
)

SBOM_INVALID: Final = Message(
    code="sbom-invalid",
    condition="invalid",
    lines=(
        SBOM_NOT_VALID_LINE,
        SBOM_GRAPH_NOT_LIST_LINE,
        SBOM_GRAPH_ELEMENT_LINE,
        SBOM_DUPLICATE_KEY_LINE,
        SBOM_UNREADABLE_LINE,
        SBOM_NAMESPACE_LINE,
        DOCUMENT_INVALID_LINE,
        MERGED_INVALID_LINE,
        NOT_VALIDATED_LINE,
        NONE_VALIDATED_LINE,
    ),
    summary="An SBOM given to read is JSON but not a valid SPDX 3 document: "
    "its @graph is not a list of objects ('embed-wheel --sbom', 'loom id "
    "import'; checked before the format, whatever the file is named), an "
    "object of it names one key twice (JSON readers disagree on which value "
    "counts, so what was checked may not be what is embedded), the SPDX 3 "
    "reader refuses it ('loom id import': an object with no type, a property "
    "of the wrong kind; the reader's text after the line's ';'), or "
    "spdx3-validate refuses it ('embed-wheel --sbom --validate', 'loom "
    "validate-wheel', 'loom fragment validate': its findings come before, "
    "each line after spdx3-validate: , then one line per document, or for "
    "the documents merged; a document it could not load says why the same "
    "way). As a WARNING: 'loom id import' into an empty "
    "registry finds a document id that cannot be a namespace: not an "
    "absolute IRI, holding '#', or holding a character an IRI cannot hold "
    "(a space).",
    did="Embedded no SBOM given (--sbom) and imported no ID; the wheel with "
    "an SBOM that 'embed-wheel --validate' generated is already written. The "
    "command exits 1 ('loom validate-wheel' reports the wheel failed and goes on "
    "with the next); the library (embed_wheel_sbom with sbom_path, "
    "IdRegistry.import_sbom) raises ValueError carrying the code for an "
    "@graph that is not a list of objects, a key given twice or an SBOM the "
    "SPDX 3 reader refuses. As a "
    "WARNING, the import goes on and the registry keeps the namespace it was "
    "created with.",
    effect="not-written",
    actor="user",
    advice="Tell the user which SBOM is not valid, and what the validator "
    "reported. They fix or regenerate it and run again. Do not edit the SBOM "
    f"for them; {ASK_FIRST}",
    subject_key="FILE",
    since=_SINCE,
)

ENTRIES: Final = (SBOM_WRONG_FORMAT, SBOM_INVALID)
