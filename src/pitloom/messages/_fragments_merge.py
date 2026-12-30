# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What folding SBOM fragments into one document says, each line after
:data:`~pitloom.messages._fragments.MERGE_PREFIX` and the element it is
about (``ELEMENT=<spdxId>``): two values of one property
(``fragment-conflict``), an id held by another element
(``fragment-id-conflict``), a reference to an id of two
(``fragment-id-conflict/reference``), one name with two SHA-256 digests
(``fragment-hash-conflict``) and a value Pitloom generated that a fragment
replaces (``generated-value-conflict``), one relationship stated twice
(``relationship-conflict``); and the summaries of the fragment
commands.

The values of a conflict are the merged ones: a text in quotes, any other
value as the caller described it
(:class:`~pitloom.messages._field_writers.DescribedValue`), each cut to
:data:`~pitloom.logging_config.EXCERPT_CHARS` characters.

See also: :mod:`pitloom.messages._fragments` (a fragment left out, a
reference to nothing) and :mod:`pitloom.messages._fragments_say` (the
helpers).
"""

from __future__ import annotations

from typing import Final

from pitloom.messages._fragments import MERGE_PREFIX
from pitloom.messages._summary import Summary
from pitloom.messages._types import ASK_FIRST, Line, Message

_SINCE: Final = "0.25.0"
_TOPIC: Final = "fragments"
#: Every merge line's start: the prefix and the element.
_ELEMENT: Final = f"{MERGE_PREFIX}ELEMENT=%(spdx_id)s: "
#: The end of a line that kept one value and dropped another.
_KEPT_DROPPED: Final = "kept %(kept)s, dropped %(dropped)s"
#: The end of a line that kept both elements and renamed the later.
_BOTH_KEPT_RENAMED: Final = "both kept, the later is now %(new_id)s"


def _merge_line(level: str, text: str, since: str | None = None) -> Line:
    """A line at *level* about one merged element: the prefix, the
    element, then *text*."""
    return Line(level=level, template=f"{_ELEMENT}{text}", since=since)


#: Two values of a single-valued property.
PROPERTY_CONFLICT_LINE: Final = _merge_line(
    "WARNING", f"%(property)s differs; {_KEPT_DROPPED}"
)
#: Two values of one key of a dictionary property.
ENTRY_CONFLICT_LINE: Final = _merge_line(
    "WARNING", f"%(property)s key %(entry_key)s differs; {_KEPT_DROPPED}"
)
#: SWHIDs of several commits on one element, and no location that tells which
#: one is meant.
COMMITS_KEPT_LINE: Final = _merge_line(
    "WARNING",
    "%(property)s does not tell which of %(number)s commits is meant; the swhid of "
    "each kept, the first %(kept)s",
    since="0.26.1",
)

FRAGMENT_CONFLICT: Final = Message(
    code="fragment-conflict",
    condition="conflict",
    lines=(PROPERTY_CONFLICT_LINE, ENTRY_CONFLICT_LINE, COMMITS_KEPT_LINE),
    summary="Two sources of one merged element state different values for "
    "a property that holds one value, or for one key of a dictionary "
    "property: the project's own element in a project build, or an earlier "
    "fragment in the merge order, against a later fragment. Neither value "
    "is a respelling of the other (the same JSON, or a path ending in the "
    "other). A relationship restated under its own id is one element: two "
    "stated completeness values or two times conflict here (a completeness "
    "of no assertion gives way to a stated one). Or the sources name different "
    "commits of it, each in an external identifier of type swhid.",
    did="Kept the value merged first (the project's, else the earlier "
    "fragment's) and dropped the other: the SBOM states the kept value, and a "
    "conflict record (an Annotation of the element) lists each value and "
    "where it is from. A placeholder such as UNKNOWN is not listed; when only "
    "one other value was stated there is no record, and only this line names "
    "the dropped value. Of two commits, kept the swhid of the one the kept "
    "software_downloadLocation names, whichever came first, and dropped the other, "
    "which this line names. When the location names none of them or several, or "
    "there is none, kept each swhid.",
    effect="thinner",
    actor="user",
    advice="Tell the user the SBOM states the kept value and lists the "
    "dropped one, if at all, in the element's conflict record only. If the "
    "kept value is the wrong one, they fix whichever source is wrong (the "
    "project metadata or the fragment) and generate again. Where each swhid "
    "was kept, tell them the SBOM names several commits and does not say which "
    "one it is of; they merge SBOMs of one commit. Do not edit either "
    f"for them; {ASK_FIRST}",
    subject_key="ELEMENT",
    since=_SINCE,
)

#: An element of another type holds the id.
ID_OTHER_TYPE_LINE: Final = _merge_line(
    "WARNING",
    "id held by a %(holder_type)s, also wanted by a %(element_type)s; "
    f"{_BOTH_KEPT_RENAMED}",
)
#: An element of the same type holds the id, with digests of one algorithm
#: that share no value.
ID_OTHER_CONTENT_LINE: Final = _merge_line(
    "WARNING",
    "id held by two %(element_type)s elements of different %(hash_algorithm)s "
    f"digests; {_BOTH_KEPT_RENAMED}",
)

#: A licence element of another licence holds the id.
ID_OTHER_LICENCE_LINE: Final = Line(
    level="WARNING",
    template=f"{_ELEMENT}id held by two %(element_type)s elements of different "
    f"licences; {_BOTH_KEPT_RENAMED}",
    since="0.26.0",
)

#: A package holds the id, and nothing the two state digests of tells more: they
#: are of two releases, or one with packages that are.
ID_NO_COMMON_DIGEST_LINE: Final = _merge_line(
    "WARNING",
    "id held by two %(element_type)s elements with no digest algorithm in common; "
    f"{_BOTH_KEPT_RENAMED}",
    since="0.26.0",
)

#: Another input refers to an id two inputs give two elements.
AMBIGUOUS_REFERENCE_LINE: Final = Line(
    level="WARNING",
    template=f"{_ELEMENT}id of %(number)s elements; a reference to it from "
    "another input now names %(reference)s, not %(other_id)s; check it is "
    "the right one",
    since="0.26.0",
)

#: The same, when the references to it name two of them, by file order.
AMBIGUOUS_REFERENCES_LINE: Final = Line(
    level="WARNING",
    template=f"{_ELEMENT}id of %(number)s elements; references to it from "
    "other inputs now name %(reference)s or %(other_id)s, by file order; "
    "check each is the right one",
    since="0.26.0",
)

FRAGMENT_ID_CONFLICT_REFERENCE: Final = Message(
    code="fragment-id-conflict/reference",
    condition="conflict",
    lines=(AMBIGUOUS_REFERENCE_LINE, AMBIGUOUS_REFERENCES_LINE),
    summary="Two inputs of a merge (the project's SBOM, or a fragment) give "
    "one spdxId to two different elements, and another input, which holds "
    "neither, refers to that id: which of the two it means cannot be told. "
    "Not said when nothing refers to the id, or when the two ended as one "
    "element.",
    did="Took each such reference as the element the id stood for when the "
    "input that refers to it was merged; if none had it yet, as the one that "
    "keeps the id, else the first. The line names that element and another it "
    "may mean, or two that references of different files were taken as. A "
    "reference inside an input that holds an element of that id names that "
    "element.",
    effect="weaker",
    actor="user",
    advice="Tell the user which id is ambiguous and which element the "
    "reference was taken as, as the line says. They look at the relationships "
    "and annotations of the element named: if one is about the other element, "
    "they give the two elements ids of their own (generate one of the SBOMs "
    "again with a document id of its own, then the input that refers to it) "
    f"and merge again. Do not edit the files for them; {ASK_FIRST}",
    subject_key="ELEMENT",
    since="0.26.0",
)

FRAGMENT_ID_CONFLICT: Final = Message(
    code="fragment-id-conflict",
    condition="conflict",
    lines=(
        ID_OTHER_TYPE_LINE,
        ID_OTHER_CONTENT_LINE,
        ID_NO_COMMON_DIGEST_LINE,
        ID_OTHER_LICENCE_LINE,
    ),
    summary="An element a fragment brings has the spdxId of an element "
    "already merged but is not that element: one of another type holds the "
    "id, or one of the same type whose digests of one algorithm and kind (see "
    "fragment-hash-conflict) share no value (two artefacts), or a package of "
    "another version or package URL, or one with packages that are, both with "
    "digests and none shared (two releases), or a licence element that states "
    "another licence (two runs of Pitloom can number their licences differently).",
    did="Kept both: the later element gets a new id in the document's "
    "namespace (the line names it), and every reference to it follows. The "
    "SBOM states both, but the later one's id is not the one its fragment "
    "stated.",
    effect="weaker",
    actor="user",
    advice="Tell the user a fragment reuses the id of another element, as "
    "the line says. They give the fragment's element an id of its own "
    "(write the fragment again against the current base SBOM), so the id "
    "is stable across runs. Two Pitloom SBOMs can each number their "
    "own licences alike: then nothing needs fixing. Do not edit the fragment for "
    f"them; {ASK_FIRST}",
    subject_key="ELEMENT",
    since=_SINCE,
)

#: Two elements of one type and name with different SHA-256 digests.
HASH_CONFLICT_LINE: Final = _merge_line(
    "WARNING",
    "a %(element_type)s named %(name)s has SHA-256 %(digest)s, another of "
    "that name %(other_digest)s; both kept",
)

FRAGMENT_HASH_CONFLICT: Final = Message(
    code="fragment-hash-conflict",
    condition="conflict",
    lines=(HASH_CONFLICT_LINE,),
    summary="Two elements of one type in the merged document share a name "
    "but state different SHA-256 digests of one kind: two files of one name "
    "with different content, or one artefact whose digest in one source is "
    "stale. A package's digest is of its payload files, of its archive or of "
    "no stated kind; two of different kinds are not compared.",
    did="Kept both as separate elements, each with its own digest.",
    effect="none",
    actor="user",
    advice="Tell the user two elements share a name with different SHA-256 "
    "digests, as the line says. If they are one artefact, one source's "
    "digest is stale and they generate that source again; if they are two, "
    f"nothing needs fixing. Do not edit the sources for them; {ASK_FIRST}",
    subject_key="ELEMENT",
    since=_SINCE,
)

#: A value generated from the model file that a fragment replaces.
GENERATED_REPLACED_LINE: Final = _merge_line(
    "INFO",
    "%(property)s generated from the model file replaced by a fragment's; "
    f"{_KEPT_DROPPED}",
)
#: A base model's name replaced by the one the fragments agree on.
MODEL_NAME_REPLACED_LINE: Final = _merge_line(
    "INFO", f"name replaced by the one the fragments agree on; {_KEPT_DROPPED}"
)
#: A ``not-measured`` provenance entry of a property that now holds a value
#: (the claim form's word since 0.26.0; ``not_measured`` before).
NOT_MEASURED_DROPPED_LINE: Final = Line(
    level="INFO",
    template=f"{_ELEMENT}%(property)s now holds a value; dropped its "
    "not-measured provenance of %(provenance_field)s",
    since="0.26.0",
)

#: A licence Pitloom concluded, replaced by the one a fragment concludes.
CONCLUSION_REPLACED_LINE: Final = Line(
    level="INFO",
    template=f"{_ELEMENT}licence concluded by Pitloom replaced by a "
    f"fragment's; {_KEPT_DROPPED}",
    since="0.26.0",
)

#: A licence Pitloom concluded for a model, dropped for a fragment that
#: declares one that differs.
CONCLUSION_DROPPED_LINE: Final = Line(
    level="INFO",
    template=f"{_ELEMENT}licence concluded by Pitloom dropped, as a fragment "
    "states one that differs; dropped %(dropped)s, none concluded",
    since="0.26.1",
)

GENERATED_VALUE_CONFLICT: Final = Message(
    code="generated-value-conflict",
    condition="conflict",
    lines=(
        GENERATED_REPLACED_LINE,
        MODEL_NAME_REPLACED_LINE,
        NOT_MEASURED_DROPPED_LINE,
        CONCLUSION_REPLACED_LINE,
        CONCLUSION_DROPPED_LINE,
    ),
    summary="A fragment states a value Pitloom generated itself, and the "
    "fragment's statement wins, by design: in a project build, a base "
    "model's value generated from the model file, or its name, replaced by "
    "the one the fragments agree on; a merged element now holds a value "
    "its not-measured provenance entry says was not measured; a fragment "
    "concludes another licence for a package than Pitloom did; or a fragment "
    "of a model, such as that of `loom enrich`, declares a licence that "
    "differs from the one Pitloom concluded.",
    did="Kept the fragment's value or conclusion and dropped Pitloom's, or "
    "dropped the not-measured provenance entry that no longer holds; for a "
    "model's licence that differs, declared both and concluded none. The "
    "SBOM states what the fragments state.",
    effect="none",
    actor="none",
    advice="Nothing to fix: a fragment is how a user states what Pitloom "
    "cannot read, and the line reports the replacement. Mention it only "
    "when the user asks where a value came from.",
    subject_key="ELEMENT",
    since=_SINCE,
)

#: What a relationship line says once its element is named: comments joined
#: on the one kept, or both kept for a property that differs (for the type
#: ``other``, the comment too).
_COMMENTS_JOINED: Final = (
    "relationship also stated as %(reference)s with another comment; "
    "one kept, both comments on it"
)
_BOTH_KEPT: Final = (
    "relationship also stated as %(reference)s with another %(property)s; both kept"
)
#: Why two relationships of the type ``other`` are both kept, when no
#: property of theirs differs: neither says what it is, or the
#: ``Annotation``\\ s of the two differ.
RELATIONSHIP_UNSAID: Final = "neither says what it is"
RELATIONSHIP_NOTES: Final = "the Annotations of the two differ"
_BOTH_KEPT_WHY: Final = {
    why: f"relationship of the type other also stated as %(reference)s; {why}; "
    "both kept"
    for why in (RELATIONSHIP_UNSAID, RELATIONSHIP_NOTES)
}
#: One relationship stated twice in a merge with two comments.
RELATIONSHIP_COMMENTS_JOINED_LINE: Final = _merge_line("INFO", _COMMENTS_JOINED)
#: One relationship stated twice in a merge with two values of another
#: property.
RELATIONSHIP_BOTH_KEPT_LINE: Final = _merge_line("INFO", _BOTH_KEPT)
#: The same, stated twice by one build (no merge: no ``Merge:`` prefix).
RELATIONSHIP_COMMENTS_JOINED_BUILT_LINE: Final = Line(
    level="INFO", template=f"ELEMENT=%(spdx_id)s: {_COMMENTS_JOINED}"
)
RELATIONSHIP_BOTH_KEPT_BUILT_LINE: Final = Line(
    level="INFO", template=f"ELEMENT=%(spdx_id)s: {_BOTH_KEPT}"
)
#: The lines of :data:`_BOTH_KEPT_WHY`, by whether in a merge, then by why.
RELATIONSHIP_OTHER_LINES: Final = {
    True: {why: _merge_line("INFO", text) for why, text in _BOTH_KEPT_WHY.items()},
    False: {
        why: Line(level="INFO", template=f"ELEMENT=%(spdx_id)s: {text}")
        for why, text in _BOTH_KEPT_WHY.items()
    },
}

RELATIONSHIP_CONFLICT: Final = Message(
    code="relationship-conflict",
    condition="conflict",
    lines=(
        RELATIONSHIP_COMMENTS_JOINED_LINE,
        RELATIONSHIP_BOTH_KEPT_LINE,
        RELATIONSHIP_COMMENTS_JOINED_BUILT_LINE,
        RELATIONSHIP_BOTH_KEPT_BUILT_LINE,
        *RELATIONSHIP_OTHER_LINES[True].values(),
        *RELATIONSHIP_OTHER_LINES[False].values(),
    ),
    summary="Two sources state one relationship (the same class, from, "
    "type, to and scope; for a dependency, a scope that only one states too) "
    "under two ids: the project's own and a fragment's, "
    "two fragments', or two parts of one build (a library caller's model "
    "listing one member file under two roles, or using one file with two "
    "accesses). Their comments differ, or another property "
    "(such as completeness, startTime or endTime) holds two values. For the "
    "type other, a comment, name, description, summary, extension or list "
    "of external references, identifiers or integrity methods that differs, "
    "or is stated by one only, is such a property; two that state none of "
    "these nor have an Annotation of their own, and two whose Annotations "
    "differ (where a fact comes from apart), are two as well. Or a fragment relates "
    "a model to a base model that two of the model's own base models are, "
    "or that a model the document describes is while the fragment states "
    "another value of a property of it. Or a fragment gives another "
    "relationship (another type; for a dependency, a base model or a licence "
    "also another end or scope) the same id, so it gets a new one. Or two "
    "sources give one id to two elements (packages, files), and one id to a "
    "relationship of each: the later one gets a new id, as its element does "
    "(the property from).",
    did="Kept one relationship, the project's own, else the lowest id (a "
    "trailing number compared as a number), with the scope stated and "
    "the other's comment joined to its own (a part already there not again) "
    "and every reference to the other id pointing at it; the other's "
    "creationInfo (who stated it, and when) is not kept. When another "
    "property differs, or for the type other the comment or an Annotation, "
    "or nothing says what the two are, kept both "
    "relationships as two statements; the comments of two relationships of "
    "the type other under two ids are never joined. No statement either "
    "source made is dropped.",
    effect="none",
    actor="none",
    advice="Nothing to fix: a fragment amends a relationship of the base "
    "SBOM by stating the same relationship with its own comment, and the line "
    "reports the amendment; two relationships of the type other are "
    "one only when both say what they are, and say the same. Mention it only "
    "when the user asks why a relationship holds two comments or is stated "
    "twice.",
    subject_key="ELEMENT",
    since="0.26.0",
)

#: Elements in the scopes of run records that differ. Said once per merge,
#: naming the first element (by id) and how many there are.
RUN_RECORDS_DIFFER_LINE: Final = Line(
    level="INFO",
    template=f"{_ELEMENT}one of %(number)s element(s) in the scopes of run "
    "records that differ, or taken out of a scope by an earlier merge; now in "
    "no scope, any value a default stood for has an entry of its own",
    since="0.26.0",
)

#: As :data:`RUN_RECORDS_DIFFER_LINE`, for the elements with a value that
#: gets no entry.
RUN_RECORDS_UNWRITTEN_LINE: Final = Line(
    level="INFO",
    template=f"{_ELEMENT}one of %(number)s element(s) in the scopes of run "
    "records that differ; now in no scope, no entry written for some of their "
    "values: their defaults hold words this version does not know",
    since="0.26.0",
)

FRAGMENT_CONFLICT_RUN_RECORD: Final = Message(
    code="fragment-conflict/run-record",
    condition="conflict",
    lines=(RUN_RECORDS_DIFFER_LINE, RUN_RECORDS_UNWRITTEN_LINE),
    summary="Two runs of Pitloom with different settings, defaults or requests "
    "wrote one element of the merged document (one file in two fragments, or in "
    "a project and a fragment), so the run record of neither says how the "
    "element was made. Or an earlier merge found that, or found other "
    "hashes for it, or none, in another fragment, and a run record of this "
    "merge reaches the element again.",
    did="Took the element out of the scope of each record. The provenance entry "
    "of each value the records' defaults stood for (its hashes, its package "
    "URL, its Hugging Face Hub page) is written on it unless it had one, or "
    "only a default holding a word this version does not know stood for it. "
    "Every run record is kept.",
    effect="none",
    actor="none",
    advice="Nothing to fix. Where settings differ, one run record reaches the "
    "element once the SBOMs are generated with the same settings and merged "
    "again.",
    subject_key="ELEMENT",
    since="0.26.0",
)

#: ``loom merge``: the number of fragments merged.
MERGE_MERGED: Final = Summary(
    template="merge: merged %(number)s fragment(s)",
    meaning="'loom merge' wrote the SBOM from this many fragments of the "
    "directory; one it could not merge is not counted (its WARNING line "
    "says why).",
    topic=_TOPIC,
)
#: ``loom fragment validate``: every document passed.
FRAGMENT_VALIDATE_VALID: Final = Summary(
    template="fragment validate: %(number)s document(s) valid",
    meaning="'loom fragment validate' found every document it was given "
    "valid against the SPDX 3 schema and SHACL shapes.",
    topic=_TOPIC,
)
#: ``loom fragment list``: no ``[tool.pitloom.fragment]`` entry.
FRAGMENT_LIST_NONE: Final = Summary(
    template="fragment list: no fragments configured",
    meaning="'loom fragment list' found no [tool.pitloom.fragment] entry in "
    "the project's pyproject.toml (none, or an empty list), so it lists "
    "nothing.",
    topic=_TOPIC,
)
#: ``loom enrich``: how to merge the fragment it wrote.
ENRICH_REGISTER_HINT: Final = Summary(
    template="enrich: register the fragment under [tool.pitloom.fragment] "
    "and re-run 'loom project'/'loom generate' to merge it into a base SBOM",
    meaning="'loom enrich' wrote a fragment, not an SBOM of the project: "
    "to merge it, the user adds it to [tool.pitloom.fragment] and builds "
    "the project's SBOM again.",
    topic=_TOPIC,
)

ENTRIES: Final = (
    FRAGMENT_CONFLICT,
    FRAGMENT_ID_CONFLICT,
    FRAGMENT_ID_CONFLICT_REFERENCE,
    FRAGMENT_HASH_CONFLICT,
    GENERATED_VALUE_CONFLICT,
    RELATIONSHIP_CONFLICT,
    FRAGMENT_CONFLICT_RUN_RECORD,
)

SUMMARIES: Final = (
    MERGE_MERGED,
    FRAGMENT_VALIDATE_VALID,
    FRAGMENT_LIST_NONE,
    ENRICH_REGISTER_HINT,
)
