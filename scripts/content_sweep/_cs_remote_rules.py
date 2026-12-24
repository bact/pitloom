# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The classes of the remote-route sweep (``--remote``) and the rulings
they rest on, in one table (:data:`RULINGS`), with the tables each class
reads: where a base entry's source is found in the claim form
(:data:`SOURCES`), which entries a ruling dropped (:data:`DROPPED_FIELDS`),
what the run record gained (:data:`RUN_RECORD_KEYS`), the claim of a value
taken from the invocation (:data:`INVOCATION_CLAIM`) and the new refusals
(:data:`REFUSALS`).

``step 6`` is ``working-docs/design/provenance-taxonomy/wiring-step-6/``
(``questions.md``, ``pull-requests.md``); ``step 4`` and ``step 5`` are
its sibling folders.

See also: ``_cs_remote_classify.py`` (the compare),
``working-docs/implementation/remote-routes-sweep.md``.
"""

from __future__ import annotations

import json
import re
from decimal import Decimal
from typing import Any, NamedTuple

from _cs_project_rules import UNEXPLAINED, as_text, claim_of_text, transparent
from _cs_remote_conflict import CONFLICT_RULINGS
from _cs_remote_git_rules import GIT_RULINGS

__all__ = [
    "CLASSES",
    "RULINGS",
    "at_pointer",
    "claims_of_text",
    "invocation_place",
    "is_complete",
    "is_invocation",
    "is_refusal",
    "is_transparent",
    "note_form_changed",
    "part_source",
    "place_of",
    "reader_settings_new",
    "replaces",
    "same_source",
]

CLAIM_FORM = "claim-form"
DROPPED = "dropped-by-ruling"
OUTCOME = "source-outcome"
RUN_RECORD = "run-record"
SINGULAR = "key-singular"
INVOCATION = "invocation-claim"
REFUSAL = "refusal"
TABLE_PART = "table-part"
OMITTED = "transparent-omitted"
KEPT = "kept-at-minimal"
LOCATION = "download-location"
STATEMENT = "statement-added"
HUB_SETTINGS = "hub-settings"
READER_SETTINGS = "reader-settings"
NOTE_FORM = "limit-note-form"
RENAMED = "key-renamed"
#: Each class -> the ruling or the plan row it rests on.
RULINGS = {
    CLAIM_FORM: "step 6 plan, PR 6.2 examples (a), (b), (d), (e) and (j): each "
    "entry of the Hub and of the PyPI address route in the claim form, its "
    "source kept",
    DROPPED: "step 4 Q8 point 2 (an entry for a value the SBOM does not hold "
    "is dropped), plan example (j); with step 6 Q6 C for the PyPI "
    "`project_url`; a Hub dataset's `keywords`: step 6 questions.md, "
    '"Later rulings of 2026-12-09" (follow-up R4 of PR 701: "drop for now")',
    OUTCOME: "step 6 plan, PR 6.2 examples (g) and (i), with Q4 A "
    "(`address-refused`) and Q5 B (`over-hub-fetch-limit`)",
    RUN_RECORD: "step 6 Q9 (`asked`); the Hub's settings are :data:`HUB_SETTINGS`",
    SINGULAR: 'step 5 "Names are singular" (`extra_lists.hf.*` is `extra_list.hf.*`)',
    INVOCATION: 'owner ruling "D" of 2026-12-09, which supersedes step 6 Q1 B '
    "(a value taken from the invocation gets a claim): built for the `name` of "
    "a Hub model only (`core/invocation.py`, `_hub_claims.name_entry`)",
    REFUSAL: "step 6 Q9 as GitHub PR 715 builds it (`asked.target` holds at "
    "most 2,048 characters, so a longer PyPI address is refused); the refusal "
    "of an invisible or control character is on no ruling page",
    TABLE_PART: "step 6 plan, PR 6.2 example (c): one entry for each part of "
    "the `extra_data` table, today's entry for the table kept",
    OMITTED: "step 6 Q7 A (`card` and `repository` are transparent kinds) with "
    "step 4 R-2s (a comment line leaves a transparent claim out)",
    KEPT: "step 6 Q7 A (`minimal` keeps more than today: a registry's claim, "
    "and a card's or a file's that says how it was read)",
    LOCATION: "step 6 Q6 C, plan example (k) (on the PyPI address route the "
    "download location is the URL of the file fetched)",
    STATEMENT: "follows from the classes above: a fields statement the base "
    "did not write holds the entries they explain",
    HUB_SETTINGS: 'owner, 2026-12-09, "A: only Hub runs" '
    "(wiring-step-6/rulings-after-build.md, section "
    '"The Hub\'s settings in the run record"): '
    "`hub_fetch_limit` (`fixed`) and `hub_timeout` (the limit in force) in a "
    "run that asks the Hub, and in no other",
    RENAMED: 'step 5 "Names are singular" (owner, 2026-12-09), the shared keys '
    "of GitHub PR 717 (`core/model_keys.py`), which the Hub route writes since "
    "PR 715 merged it: `datasets` is `dataset`, `hyperparameters.<key>` is "
    "`hyperparameter.<key>`, each claim of the base entry's source",
    READER_SETTINGS: "step 3, row 3.4 item 1, built in GitHub PR 728: "
    "every run record lists `reader_field_limit` and `reader_model_limit`, "
    "each `fixed`",
    NOTE_FORM: "step 3, GitHub PR 728: a limit's `Note` has one writer (`Cap.note`), "
    "`<what>, <unit> limit <n>`, for the Hub's too (was `limit <n> <units>`): "
    "the same outcome, the same number, only the note's words",
    **CONFLICT_RULINGS,
    **GIT_RULINGS,
}
CLASSES = (UNEXPLAINED, *RULINGS)

HUB = "Hugging Face Hub"
HUB_API = "Hugging Face Hub API"
PYPI_API = "PyPI JSON API"
CARD = "README.md"


class Source(NamedTuple):
    """Where a base entry's source is found on the head: the base's
    source label and a pattern its location (``Field:``) matches whole;
    the head claim's kind, source label and JSON pointer (a ``{}`` takes
    the pattern's last group; ``""``: the claim has no location, as a
    card's description, step 6 Q2 A)."""

    label: str
    location: str
    kind: str
    source: str
    pointer: str


#: Tried in order; the first whose label and location match decides.
SOURCES = (
    Source(HUB, r"model card YAML \((\w+)\)", "card", CARD, "#/{}"),
    Source(HUB, r"(?:model|dataset) card", "card", CARD, ""),
    Source(HUB, r"model_info tags \(.*\)", "registry", HUB_API, "#/tags"),
    Source(HUB, r"(?:model|dataset)_info author", "registry", HUB_API, "#/author"),
    Source(HUB, r"(?:model|dataset)_info sha", "registry", HUB_API, "#/sha"),
    Source(HUB, r"model_info last_modified", "registry", HUB_API, "#/lastModified"),
    Source(HUB, r"model_info safetensors\.total", "registry", HUB_API, "#/safetensors"),
    Source(HUB, r"model_info gguf\.total", "registry", HUB_API, "#/gguf"),
    Source(HUB, r"model_id", "registry", HUB_API, "#/id"),
    Source(HUB, r"config\.json \((\w+)\)", "repository", "config.json", "#/{}"),
    Source(HUB, r"generation\.(\w+)", "repository", "generation_config.json", "#/{}"),
    Source(HUB, r"(\w+)", "repository", "config.json", "#/{}"),
    Source("PyPI", r"", "registry", PYPI_API, "#/urls"),
    Source(PYPI_API, r"", "registry", PYPI_API, "#/info/version"),
)
#: A base entry's key -> the key of its claim, where the two differ.
CLAIM_KEYS = {"release_version": "version"}
#: The entries a ruling dropped, by element type: the SBOM holds no value
#: of them (step 4 Q8 point 2; ``project_url``: with step 6 Q6 C). A Hub
#: dataset's ``keywords``: step 6 ``questions.md#later-rulings-of-2026-12-09``
#: (on GitHub PR 715's branch; follow-up R4 of ``pr-701-follow-ups.md``).
DROPPED_FIELDS = {
    "software_Package": (
        "project_url",
        "sha256",
        "sha256_declared",
        "release_status",
        "wheel_tags",
        "compatible_wheels_skipped",
    ),
    "dataset_DatasetPackage": ("keywords",),
}
#: The run record's new keys, by its map (the Hub's settings: their own
#: class, :data:`HUB_SETTINGS`).
RUN_RECORD_KEYS = {
    "run.asked": ("target", "version"),
}
#: The map of the run record's settings.
RUN_SETTING_MAP = "run.setting"
#: The Hub's settings: a Hub run writes both, no other run either.
HUB_SETTING_NAMES = ("hub_fetch_limit", "hub_timeout")
#: The model readers' settings: every run writes both, ``fixed``.
READER_SETTING_NAMES = ("reader_field_limit", "reader_model_limit")
#: The default socket time limit, as the run record writes it.
DEFAULT_HUB_TIMEOUT = "30"


def seconds_text(seconds: float) -> str:
    """A time as Pitloom's run record writes it
    (``pitloom.core.run_settings.seconds_text``): the shortest decimal of
    the float, no exponent, no trailing zero, then `` s``."""
    return f"{format(Decimal(repr(seconds)).normalize(), 'f')} s"


def hub_setting(name: str, timeout: str | None) -> str | None:
    """The value a run that asks the Hub with the socket time limit
    *timeout* (``""``: the default; ``None``: not a Hub run) writes for
    the Hub setting *name* (one of :data:`HUB_SETTING_NAMES`); ``None``
    where it writes none."""
    if timeout is None:
        return None
    if name == "hub_fetch_limit":
        return "fixed"
    return seconds_text(float(timeout or DEFAULT_HUB_TIMEOUT))


#: A key the Hub route writes singular since PR 717's shared keys, by its
#: element type: the base's key (or key prefix) -> the head's.
RENAMED_KEYS = {"ai_AIPackage": {"datasets": "dataset"}}
RENAMED_PREFIXES = {"ai_AIPackage": {"hyperparameters.": "hyperparameter."}}


def renamed_key(element_type: str, fld: str) -> str | None:
    """The head's key of the base key *fld* on an element of
    *element_type*, where PR 717's singular keys renamed it; else ``None``."""
    found = RENAMED_KEYS.get(element_type, {}).get(fld)
    if found is not None:
        return found
    for old, new in RENAMED_PREFIXES.get(element_type, {}).items():
        if fld.startswith(old):
            return new + fld[len(old) :]
    return None


#: The claim of a value taken from the command line, every facet of it.
INVOCATION_CLAIM = {
    "source": "command line",
    "kind": "config",
    "location": "target",
    "asserter": "sbom-author",
    "basis": "declared",
}
#: Where GitHub PR 715 writes the invocation's claim, and nowhere else:
#: the ``name`` of a Hub model (``_hub_claims.name_entry``), on a run of
#: the Hub route; the entry it replaces is the Hub's ``model_id`` entry.
INVOCATION_FIELD = "name"
INVOCATION_TYPE = "ai_AIPackage"
INVOCATION_ROUTE = "hub-"
INVOCATION_REPLACES = {"source": HUB, "location": "model_id"}
#: The claim that says the Hub answered with the id asked for.
HUB_ID_FIELD = "extra_data.hf.model_id"
#: The table whose parts each get an entry, and the list table renamed.
TABLE = "extra_data"
TABLE_PARTS = "extra_data.hf."
LIST_TABLE = "extra_lists"
LIST_PARTS = "extra_list.hf."
#: Each part's source, as GitHub PR 715's reader writes it
#: (``_hub_part_claims.py``; the parts that repeat a field of the model:
#: ``huggingface_field.py``): kind, label and JSON pointer.
PARTS = {
    TABLE_PARTS + "model_id": ("registry", HUB_API, "#/id"),
    TABLE_PARTS + "base_model": ("card", CARD, "#/base_model"),
    TABLE_PARTS + "base_model_relation": ("registry", HUB_API, "#/tags"),
    TABLE_PARTS + "doi": ("registry", HUB_API, "#/tags"),
    TABLE_PARTS + "author": ("registry", HUB_API, "#/author"),
    TABLE_PARTS + "sha": ("registry", HUB_API, "#/sha"),
    TABLE_PARTS + "created_at": ("registry", HUB_API, "#/createdAt"),
    TABLE_PARTS + "last_modified": ("registry", HUB_API, "#/lastModified"),
    TABLE_PARTS + "library_name": ("card", CARD, "#/library_name"),
    TABLE_PARTS + "model_index": ("card", CARD, "#/model-index"),
    TABLE_PARTS + "tokenizer_class": (
        "repository",
        "tokenizer_config.json",
        "#/tokenizer_class",
    ),
    TABLE_PARTS + "tokenizer_max_length": (
        "repository",
        "tokenizer_config.json",
        "#/model_max_length",
    ),
    LIST_PARTS + "arxiv": ("registry", HUB_API, "#/tags"),
    LIST_PARTS + "language": ("card", CARD, "#/language"),
    LIST_PARTS + "tags": ("card", CARD, "#/tags"),
}
#: A part's other source: the card's ``base_model_relation``, which the
#: reader takes over a Hub tag when the card states its base models.
PARTS_ALSO = {
    TABLE_PARTS + "base_model_relation": ("card", CARD, "#/base_model_relation"),
}
#: The kinds a ``minimal`` SBOM and a comment line leave a plain read of out.
TRANSPARENT_KINDS = ("card", "repository")
#: The new refusals: what the head's ``ERROR:`` line holds.
REFUSALS = (
    re.compile(
        r"^ERROR: .*URL=.*: holds an invisible or control character; .*"
        r"\[pypi-url-invalid\]$"
    ),
    re.compile(
        r"^ERROR: .*URL=.*: longer than 2048 characters, .*\[pypi-url-invalid\]$"
    ),
)
#: The line each source outcome is written on in a comment.
OUTCOME_LINE = "Source outcome/1: "
_OUTCOME_FACETS = ("source", "kind", "outcome", "reason")
_OUTCOMES = ("failed", "refused")


def claims_of_text(text: str) -> list[dict[str, Any]]:
    """The claim records *text* holds: a statement's JSON record or list
    of them, else a claim string (``Source: x | Kind: y | ...``); a base
    entry's ``Field:`` is read as its ``location``."""
    try:
        loaded = json.loads(text)
    except ValueError:
        loaded = None
    if isinstance(loaded, dict):
        return [loaded]
    if isinstance(loaded, list):
        return [item for item in loaded if isinstance(item, dict)]
    claim = claim_of_text(text)
    if "field" in claim:
        claim.setdefault("location", claim["field"])
    return [claim]


def same_source(base: dict[str, Any], head: dict[str, Any]) -> bool:
    """Whether the claim *head* names the source the base entry *base*
    names: the first row of :data:`SOURCES` that takes the base entry
    gives the head's kind, label and pointer (stated in the claim's
    location). Asserter, basis and the facets that say how a value was
    got are not looked at."""
    for source in SOURCES:
        found = re.fullmatch(source.location, as_text(base.get("location", "")))
        if base.get("source") == source.label and found is not None:
            pointer = source.pointer.format(*found.groups()[-1:])
            return (
                head.get("kind") == source.kind
                and head.get("source") == source.source
                and at_pointer(head.get("location"), pointer)
            )
    return False


def _pointers(location: Any) -> list[str]:
    """The pointers of a claim's *location*: a list's items, or a
    comment's text split where it joins several."""
    if location is None or location == "":
        return []
    if isinstance(location, list):
        return [str(item) for item in location]
    return str(location).split(", ")


def at_pointer(location: Any, pointer: str) -> bool:
    """Whether a claim's *location* is at *pointer*: one of its pointers
    is *pointer* or lies below it (``#/tags`` takes ``#/tags/3``, never
    ``#/tagsx``); ``""``: the claim has no location."""
    found = _pointers(location)
    if not pointer:
        return not found
    return any(item == pointer or item.startswith(pointer + "/") for item in found)


def place_of(claim: dict[str, Any]) -> tuple[str, str, str]:
    """Where *claim* says its value is from; a location of several
    pointers as a comment writes it."""
    location = claim.get("location", "")
    if isinstance(location, list):
        location = ", ".join(str(item) for item in location)
    return str(claim.get("source")), str(claim.get("kind")), str(location)


def is_complete(claim: dict[str, Any]) -> bool:
    """Whether *claim* says who asserts it and on what basis."""
    return bool(claim.get("asserter")) and bool(claim.get("basis"))


def part_source(fld: str, claim: dict[str, Any]) -> bool:
    """Whether the claim of the table part *fld* names the source
    :data:`PARTS` or :data:`PARTS_ALSO` gives that part (a part in
    neither: never) and is :func:`is_complete`."""
    sources = [PARTS[fld]] if fld in PARTS else []
    if fld in PARTS_ALSO:
        sources.append(PARTS_ALSO[fld])
    return is_complete(claim) and any(
        claim.get("kind") == kind
        and claim.get("source") == label
        and at_pointer(claim.get("location"), pointer)
        for kind, label, pointer in sources
    )


def is_invocation(claim: dict[str, Any]) -> bool:
    """Whether *claim* is :data:`INVOCATION_CLAIM`, with no other facet."""
    return claim == INVOCATION_CLAIM


def invocation_place(
    run: str, element: str, entry: dict[str, Any] | None, target: str | None
) -> bool:
    """Whether the run *run* (``<case>/<config>``) and *element* are where
    GitHub PR 715 writes the invocation's claim, in place of *entry* (the
    base entry; ``None``: the base wrote none): the model the case names
    by *target* (the id typed; ``None``: the case names none)."""
    named = f"{INVOCATION_TYPE} {target}"
    return (
        target is not None
        and run.startswith(INVOCATION_ROUTE)
        and (element == named or element.startswith(named + " ("))
        and (
            entry is None
            or all(entry.get(k) == v for k, v in INVOCATION_REPLACES.items())
        )
    )


def is_transparent(claim: dict[str, Any]) -> bool:
    """Whether *claim* is a plain read of a card or a repository file."""
    return transparent(claim, TRANSPARENT_KINDS)


def is_refusal(line: str) -> bool:
    """Whether the stderr *line* is one of the new refusals."""
    return any(pattern.search(line) for pattern in REFUSALS)


_CODE = re.compile(r" \[([\w/.-]+)\]$")
_URL = re.compile(r"URL=(.*?): ")
_PROJECT = re.compile(r"PYPI=(.*?): ")


def replaces(line: str, refusal: str) -> bool:
    """Whether the base's ``ERROR:`` *line* is about what the head's
    *refusal* is: the same message code, the same URL, or the project
    (``PYPI=``) of the PyPI page the refusal's URL names."""
    code, said = _CODE.search(line), _CODE.search(refusal)
    if code and said and code.group(1) == said.group(1):
        return True
    url, project = _URL.search(refusal), _PROJECT.search(line)
    if url is None:
        return False
    page = url.group(1).strip("'")
    if (found := _URL.search(line)) is not None:
        return found.group(1).strip("'") == page
    return project is not None and f"/project/{project.group(1)}/" in page


_OLD_NOTE = re.compile(r"limit ([0-9]+) ([A-Za-z]+)[\w ]*")
_NEW_NOTE = re.compile(r"[^,;|]+, ([A-Za-z]+) limit ([0-9]+)")


def note_form_changed(base: str, head: str) -> bool:
    """Whether the source outcomes *base* and *head* (an item or a comment
    line) differ only in the form of a limit's ``Note`` (:data:`NOTE_FORM`):
    every other segment equal, a reason ``over-...``, the old form
    ``limit <n> <units>`` on the base, the new on the head, one number and
    one unit (the old one plural)."""
    old = claims_of_text(base.removeprefix(OUTCOME_LINE))[0]
    new = claims_of_text(head.removeprefix(OUTCOME_LINE))[0]
    notes = old.pop("note", ""), new.pop("note", "")
    if old != new or not str(old.get("reason", "")).startswith("over-"):
        return False
    before = _OLD_NOTE.fullmatch(as_text(notes[0]))
    after = _NEW_NOTE.fullmatch(as_text(notes[1]))
    if before is None or after is None:
        return False
    unit = before.group(2).removesuffix("s")
    return before.group(1) == after.group(2) and unit == after.group(1)


def reader_settings_new(base: Any, head: Any, key: tuple[str, str, str]) -> bool:
    """Whether *key* names a reader setting (:data:`READER_SETTING_NAMES`)
    and its run record in *head* gained both, each ``fixed``, where *base*
    held neither: one alone is not the ruled change."""
    if key[2] not in READER_SETTING_NAMES:
        return False
    keys = [(key[0], RUN_SETTING_MAP, name) for name in READER_SETTING_NAMES]
    return all(one not in base and head.get(one) == "fixed" for one in keys)


def is_outcome(text: str) -> bool:
    """Whether *text* (a statement's item or a comment line) is a source
    outcome: a source and its kind, ``failed`` or ``refused``, a reason."""
    claim = claims_of_text(text.removeprefix(OUTCOME_LINE))[0]
    return (
        all(facet in claim for facet in _OUTCOME_FACETS)
        and claim["outcome"] in _OUTCOMES
    )
