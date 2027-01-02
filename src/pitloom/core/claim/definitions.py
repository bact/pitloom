# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""One sentence for every word of every closed vocabulary of the claim
model (a released word has a definition; step 9, Q6).

A technique defines itself
(:attr:`pitloom.core.claim.Technique.definition`), so the two technique
vocabularies are not here. A definition says what the word means, not
how it is spelt or who may write it: the published page of a term is
made from it.

See also: ``scripts/claim_schemas/terms.py`` (which reads them) and
``docs/metadata-provenance-terms.md`` (whose rows start with the same
sentence, held by a test).
"""

from __future__ import annotations

from collections.abc import Mapping
from types import MappingProxyType
from typing import Final

__all__ = ["DEFINITIONS"]

_ASSERTER: Final = {
    "originator": "Whoever made the package, model or file the claim is about.",
    "sbom-tool": "Pitloom: it counted, matched, computed or concluded the value.",
    "other-party": "Someone else, such as a registry that computed the value itself.",
    "ai-agent": "An AI agent that worked the value out from text.",
    "sbom-author": "The user who runs Pitloom and states the value.",
}

_BASIS: Final = {
    "declared": (
        "Somebody states the value, and nobody checked it; or Pitloom computed "
        "it from such a statement."
    ),
    "measured": (
        "Pitloom read or counted the thing itself, such as its bytes, its "
        "entries or its size on disk."
    ),
    "detected": (
        "A procedure found the value, and the result can depend on the tool: a "
        "best match, or a value another party's service computed."
    ),
    "inferred": (
        "The value was concluded from something else, such as a file's type "
        "from its name, or a model's relation to another from a Hub tag."
    ),
    "lower-bound": 'A read stopped at its limit: "at least this many".',
    "not-measured": "There is no value, and `Reason` says why.",
}

_BASIS_RESERVED: Final = {
    "withheld": "A value left out on purpose.",
}

_METHOD_CLASS: Final = {
    "read": "The source states the value, and Pitloom took it as it is.",
    "parsed": (
        "The source states the value inside a longer text, and Pitloom picked it out."
    ),
    "matched": (
        "Pitloom compared what the source holds with a set of known things "
        "(file types, licence texts, installed packages) and took the best "
        "match."
    ),
    "derived": (
        "Pitloom counted, measured or computed the value; there is one right answer."
    ),
    "synthesized": (
        "Pitloom concluded or composed the value; another tool could give another one."
    ),
}

_SOURCE_KIND: Final = {
    "manifest": (
        "A project file that a person writes to describe the package, such as "
        "`pyproject.toml`."
    ),
    "build-backend": "The metadata as the project's build tool gave it to Pitloom.",
    "core-metadata": "The metadata file of a built package: `METADATA`, `PKG-INFO`.",
    "lock-file": (
        "A file of exact versions that a package manager wrote, such as `uv.lock`."
    ),
    "pin-file": "A `requirements.txt` with an exact version for each package.",
    "package-file": (
        "Any other file of the project or package, such as the one that holds "
        "its version."
    ),
    "artifact-content": "The content of the very file or model the claim is about.",
    "artifact-name": (
        "The name of the very file or model the claim is about, not its content."
    ),
    "pointer": "A small file that stands in for content stored elsewhere (Git LFS).",
    "card": (
        "A model card, a dataset card or a Croissant file (a description of a dataset)."
    ),
    "repository": (
        "The repository that hosts the thing: another file in it, or a tag or branch."
    ),
    "companion-file": "A file beside a local model, not part of it.",
    "linked-document": "A document elsewhere that a source links to.",
    "registry": (
        "A package index or model hub, asked through its API: PyPI, Hugging Face Hub."
    ),
    "environment": "An installed Python environment.",
    "config": "What the user told Pitloom: a setting or a command-line argument.",
    "caller": "The script that called Pitloom's Python library.",
    "session": "An answer the user gave in a conversation.",
    "fragment": "An SBOM file that was merged into this one.",
}

_CHANGE_KIND: Final = {
    "form": (
        "The same value by the format's own rules, only written another way, "
        "such as `PyYAML` as `pyyaml`."
    ),
    "respelled": "An unusual spelling read as the one value it can mean.",
    "expanded": "Something the value left out was added.",
    "cut": (
        "Only the start of a long value or list is recorded; for a list, the "
        "item that carries this word can itself be whole."
    ),
    "escaped": "Characters the output cannot hold were replaced.",
    "split": "One value of the source became several, such as a list of authors.",
}

_VALUE_STRENGTH: Final = {
    "absent": "The source has no value: the key is missing, empty or blank.",
    "placeholder": (
        'The source has text that says "no information" and is not a value.'
    ),
    "none": "The source states that there is no value.",
    "real": (
        "The source has a value, one that is not blank, a placeholder or a "
        "statement that there is none."
    ),
}

_CANDIDATE_STATUS: Final = {
    "selected": (
        "The value fills a slot that takes one value, or, by a rule, the declared one."
    ),
    "coexisting": (
        "The value stands beside others in the declared licence slot, or in a "
        "list field, and no rule chose between them."
    ),
    "passed-over": (
        "The value fills no slot and is kept in the record only, which does "
        "not say that it is wrong."
    ),
}

_GRADE: Final = {
    "compatible": (
        "The two values are not equal, and both can be true of the one element."
    ),
    "incompatible": (
        "Each of the two statements, as precisely as its vocabulary allows, "
        "excludes the other."
    ),
}

_SELECTION_RULE: Final = {
    "strength": (
        "A placeholder gave way to a real value or to a stated none, or a "
        "stated none gave way to a real value."
    ),
    "synthesized-yields": "A synthesized value gave way to another claim.",
    "basis-order": (
        "The claim whose basis ranks first for the fact stands, such as a "
        "declared base model over a detected one."
    ),
    "explicit-pin": (
        "A version the project pinned, in its list of dependencies or its lock "
        "file, stands over a range or another version that disagrees with it."
    ),
    "source-order": (
        "The source that comes first in the documented order for the field "
        "stands; also named where a value gave way and no other rule fits, "
        "such as a model named as its own base model."
    ),
    "latest": (
        "The newest release with a file that can be read, when none was asked "
        "for: a stable one, else a pre-release, else a withdrawn (yanked) one."
    ),
    "running-environment": (
        "Of the files that fit the running interpreter and platform, the one "
        "that fits them best."
    ),
    "default-branch": (
        "Of several branches, the one the repository names as its default, "
        "when none was asked for."
    ),
    "tie-break": (
        "Nothing else told the candidates apart, and Pitloom's fixed order "
        "chose one without judging the values."
    ),
    "no-rule": (
        "No rule chose between the candidates: none was passed over, or no one "
        "of them is chosen."
    ),
}

_ELIGIBILITY_RULE: Final = {
    "not-comparable": (
        "The value cannot be compared with the others, such as a text that "
        "names no SPDX licence, so it was shut out before any selection."
    ),
}

_CONCLUSION_RULE: Final = {
    "variant-default": (
        "What is stated or matched gives no variant, so the default variant is taken."
    ),
    "narrowed": (
        "One statement says nothing at the family, member or exception level, "
        "and another gives it."
    ),
    "text-variant": (
        'The licence file states its variant itself, such as "or any later version".'
    ),
    "stated-twin": (
        "A licence text or a value gives no variant, and a stated licence names one."
    ),
    "stated-tie": (
        "Two or more licence texts ranked alike, and another statement, such as "
        "the stated licence, picks one of them."
    ),
    "stated-agrees": (
        "A notice or fragment of a licence was found, and the stated licence is "
        "that licence or shares its text."
    ),
    "statements-agree": (
        "Two or more statements say the same licence, or one names a term of "
        "the other's expression."
    ),
    "sole-statement": "One statement, by one source, gives the licence.",
}

_OUTCOME: Final = {
    "used": "The source gave its values.",
    "unavailable": "There is no such source.",
    "refused": "Pitloom chose not to read the source, by a limit or a rule.",
    "failed": "Pitloom went to the source and was unable to read it.",
    "inconclusive": "Pitloom read the source, and no value came of it.",
    "partial": "Pitloom used the source, but not all of it.",
}

_REASON: Final = {
    "over-dataset-hash-size": (
        "A dataset file or directory is over the size limit for hashing it."
    ),
    "over-model-extract-size": (
        "A model file in a wheel is over the size limit for taking it out."
    ),
    "over-size-number-limit": (
        "A size or count is above 2^53-1, the largest integer canonical JSON writes."
    ),
    "download-timeout": "A file was not downloaded whole within its time limit.",
    "download-network-failed": "A request over the network failed.",
    "lfs-pointer": "The file is a Git LFS pointer, its content not fetched.",
    "file-unreadable": (
        "A file was not read: the system gave an error, or it is a link to "
        "nothing or one Pitloom does not follow, or it is not among the files "
        "listed for its package."
    ),
    "dir-unlistable": "The system refused to list the directory.",
    "reader-not-run": "A model reader did not run, by the `model_reader` setting.",
    "tool-missing": (
        "A library, tool or database Pitloom needs is missing or cannot be used."
    ),
    "access-denied": "The other side refused the request (HTTP 401 or 403).",
    "tool-incompatible": (
        "A library or tool Pitloom needs is present and does not behave as "
        "Pitloom requires."
    ),
    "over-hub-timeout": (
        "A request to the Hugging Face Hub passed the time limit for one request."
    ),
    "over-hub-fetch-limit": (
        "A fixed limit on what is fetched from the Hugging Face Hub was passed."
    ),
    "address-refused": (
        "An address was not allowed: that of a download, one it led to, or the "
        "`HF_ENDPOINT` set for a model comparison, which then was not started."
    ),
    "over-reader-field-limit": (
        "A built-in limit of a Pitloom reader on one field or part of the file "
        "was passed."
    ),
    "over-reader-model-limit": (
        "A built-in limit of a model reader on the whole file was passed, or the "
        "limit on a Python script of the model usage scan."
    ),
    "source-malformed": "The content was read and is not what its format requires.",
    "format-unsupported": (
        "Pitloom cannot read this version or feature of the format."
    ),
    "weights-undecoded": (
        "The stored weights need an operation Pitloom does not perform before "
        "they can be counted."
    ),
    "no-reader": "Pitloom recognises the format of the model and has no reader for it.",
    "not-cached": (
        "A run that works from the local cache only needs something that is not in it."
    ),
    "tool-failed": "A tool Pitloom runs started and did not finish properly.",
    "tool-not-applicable": (
        "A run of a tool that was asked for cannot be made of this model."
    ),
    "entry-unsupported": (
        "An entry of a lock or pin file has a shape Pitloom does not support."
    ),
    "over-license-file-limit": (
        "A licence file is over the size limit for reading it, or past the "
        "number of licence files read of one package."
    ),
    "outside-project": (
        "A licence file, or a file the build configuration lists, is not part "
        "of the project or package: the metadata or the configuration names a "
        "path outside it, or a link leads out of it."
    ),
}

_NO_CLAIM_REASON: Final = {
    "several-texts": "The file holds the texts of several licences.",
    "partial-notice": (
        "The file holds only a notice or a part of a licence, and nothing "
        "stated agrees with it."
    ),
    "near-miss": (
        "The text is closest to a licence, and is not its text: not found whole, "
        "or with a word changed."
    ),
    "tie-unbroken": "Two licences match equally well, and nothing picks one.",
    "no-match": (
        "No match was found: what was compared matches nothing in the known set, "
        "or it cannot be told whether anything was compared."
    ),
    "names-no-license": "The stated value, or the text of the file, names no licence.",
    "no-weight-signals": (
        "A tool computed nothing from the model's weights that it could compare."
    ),
    "no-reference": (
        "A tool had no reference to compare the model's weights with, so it "
        "compared none."
    ),
}

_NO_CONCLUSION_REASON: Final = {
    "no-statement": (
        "What is declared names only a family of licences, from which no "
        "licence is concluded."
    ),
    "differs": "Two of the stated licences differ.",
    "relation-unknown": (
        "A stated value names no licence that Pitloom can compare, or two of "
        "the stated licences cannot be compared."
    ),
    "notice-not-agreed": (
        "A notice of a licence was found, and nothing stated agrees with it."
    ),
    "not-combined": "The statements do not say how their licences apply together.",
    "statement-blocks": (
        "A statement that declares no licence is only close to one, or names "
        "only licences that conflict with what the others say."
    ),
}

_REASON_CLASS: Final = {
    "fault": "The read was tried and broke.",
    "limit": "A limit of Pitloom on size, number or time stopped the read.",
    "policy": "A rule of Pitloom did not allow the read.",
    "denied": "The server did not give access (HTTP 401 or 403).",
    "reference": "What was read only points to the content (a Git LFS pointer).",
    "unable": "Pitloom lacks the means: a tool, or support for this input.",
    "inconclusive": "The source was read and gave no value.",
}

#: The definition of each word, by its vocabulary (the names of
#: :data:`pitloom.core.claim.VOCABULARIES` and ``reason-class``).
DEFINITIONS: Final[Mapping[str, Mapping[str, str]]] = MappingProxyType(
    {
        vocabulary: MappingProxyType(words)
        for vocabulary, words in {
            "asserter": _ASSERTER,
            "basis": _BASIS,
            "basis-reserved": _BASIS_RESERVED,
            "method-class": _METHOD_CLASS,
            "source-kind": _SOURCE_KIND,
            "change-kind": _CHANGE_KIND,
            "value-strength": _VALUE_STRENGTH,
            "candidate-status": _CANDIDATE_STATUS,
            "grade": _GRADE,
            "selection-rule": _SELECTION_RULE,
            "eligibility-rule": _ELIGIBILITY_RULE,
            "conclusion-rule": _CONCLUSION_RULE,
            "outcome": _OUTCOME,
            "reason": _REASON,
            "no-claim-reason": _NO_CLAIM_REASON,
            "no-conclusion-reason": _NO_CONCLUSION_REASON,
            "reason-class": _REASON_CLASS,
        }.items()
    }
)
