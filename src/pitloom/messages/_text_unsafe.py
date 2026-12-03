# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""``text-unsafe``: the display text of the elements a model, a loom
dataset or a merged fragment brings into the SBOM held invisible or bidi
control characters, written as ``\\uXXXX``.

See also: :mod:`pitloom.messages._text_unsafe_say` (the helper),
:mod:`pitloom.assemble.spdx3._display_text` (the escape),
:mod:`pitloom.assemble.spdx3._ai_package`,
:mod:`pitloom._loom_dataset_meta` and
:mod:`pitloom.assemble.spdx3._fragments_display_text` (where it is said).
"""

from __future__ import annotations

from typing import Final

from pitloom.messages._fragments import MERGE_PREFIX
from pitloom.messages._loom_sdk import LOOM_SDK_PREFIX
from pitloom.messages._types import Line, Message

#: What follows the subject of each line.
_ESCAPED: Final = (
    "invisible or bidi control characters written as \\uXXXX in %(properties)s"
)

#: A model's elements, named by its format and file.
MODEL_TEXT_LINE: Final = Line(
    level="WARNING", template=f"FORMAT=%(format)s FILE=%(file)s: {_ESCAPED}"
)
#: A loom dataset's elements, named by the dataset.
DATASET_TEXT_LINE: Final = Line(
    level="WARNING", template=f"{LOOM_SDK_PREFIX}DATASET=%(dataset)s: {_ESCAPED}"
)

#: An element of a fragment a merge read, named by the fragment and the
#: id the fragment gives it.
MERGED_TEXT_LINE: Final = Line(
    level="WARNING",
    template=f"{MERGE_PREFIX}FILE=%(file)s ELEMENT=%(spdx_id)s: {_ESCAPED}",
    since="0.25.2",
)

TEXT_UNSAFE: Final = Message(
    code="text-unsafe",
    condition="unsafe",
    lines=(MODEL_TEXT_LINE, DATASET_TEXT_LINE, MERGED_TEXT_LINE),
    summary="The display text of a model's elements (its package, base "
    "model, datasets and their creators, licence, originators and the "
    "relationships between them), of a model's provenance or enrichment "
    "Annotation statements and provenance comment (a field, key or file "
    "name it records; for enrichment, text read from a README or model "
    "card), of a loom dataset's (when it has a Croissant document or "
    "dataset card), or of an element of those kinds that a fragment "
    "being merged states (a model or dataset package, an agent, a tool, "
    "a licence, a relationship) held invisible or bidi control characters "
    "(U+202E can make txt.exe read exe.txt), or a control character. Said "
    "once per model, dataset or fragment element; a statement written "
    "outside the model routes (the project, a dependency, a file, a `loom "
    "fragment`) is escaped with no line. A file or key name that holds "
    "the six characters of such an escape as its own text is named too: "
    "the statement reads the same.",
    did="Wrote each such character as \\uXXXX in the properties the line "
    "names (a URL percent-encoded); the spdxId and the artifact-metadata "
    "annotation keep the text as read. A merge does so in each fragment "
    "before it compares or folds anything, so the same text raw in one "
    "fragment and escaped in another is one value. The rest of the SBOM "
    "is unchanged.",
    effect="weaker",
    actor="user",
    advice="Tell the user which model or dataset and which properties held "
    "such characters: text that reads one way and is stored another is a "
    "spoofing risk. The escape is not reversible on its own (a \\u202e the "
    "file held as text looks the same): they check the model file or the "
    "artifact-metadata annotation, for a statement of an enrichment "
    "run the README or model card it read, or, for a `Merge:` line, the "
    "fragment file it names (ELEMENT= is the id that file gives the "
    "element, which the merged SBOM may hold under another id). Do not "
    "edit the source for them.",
    since="0.25.0",
)

ENTRIES: Final = (TEXT_UNSAFE,)
