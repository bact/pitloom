# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The technique registry of the claim model.

A technique names the operation Pitloom did to get a value, and belongs
to one method class (``method.md``, "Techniques"). The registry is open:
a new technique is a new entry here. It holds the registered techniques
of the design page (``pointer-oid``, a pointer file's digest, and
``stated-count``, a count a header states;
``format-signature``, for the model readers),
``license-name`` (a licence named in prose), the four techniques of
model provenance and the four ``stand-in-`` stand-ins.
Each entry keeps the old provenance ``Method`` values it replaces in
:attr:`Technique.was`.

Each claim a writer of a content fact builds names a technique from here
(a ``TECHNIQUE_`` constant), and
:func:`pitloom.core.claim._check.claim_problems` checks it against the
registry (:mod:`pitloom.core.legacy_entry`). No output is in the claim
form yet.

See also: :mod:`pitloom.core.claim._vocab` (the method classes and the
stand-in techniques) and :mod:`pitloom.core.claim._records`.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import Final

from pitloom.core.claim._vocab import (
    DERIVED,
    MATCHED,
    PARSED,
    READ,
    STAND_IN_CREATED,
    STAND_IN_NAME,
    STAND_IN_ROOT,
    STAND_IN_VERSION,
    SYNTHESIZED,
    TECHNIQUE_ARCHITECTURE_COMPARISON,
    TECHNIQUE_CONVENTIONAL_FILE_NAME,
    TECHNIQUE_LICENSE_NAME,
    TECHNIQUE_LICENSE_TEXT,
    TECHNIQUE_RELATION_IMPLIED,
    TECHNIQUE_SAME_FOLDER_GROUPING,
    TECHNIQUE_WEIGHT_COMPARISON,
    MethodClass,
)

__all__ = [
    "TECHNIQUES",
    "TECHNIQUES_BY_NAME",
    "TECHNIQUE_BYTE_COUNT",
    "TECHNIQUE_BUNDLED_LIBRARY",
    "TECHNIQUE_CALLER_FRAME",
    "TECHNIQUE_CALL_KEYWORD",
    "TECHNIQUE_CODE_LOOKUP",
    "TECHNIQUE_CONTENT_HASH",
    "TECHNIQUE_ELEMENT_COUNT",
    "TECHNIQUE_ENVIRONMENT_INSPECTION",
    "TECHNIQUE_FILE_DIRECTIVE",
    "TECHNIQUE_FILE_EXTENSION",
    "TECHNIQUE_FILE_NAME_STEM",
    "TECHNIQUE_FILE_STAT",
    "TECHNIQUE_FIRST_PARAGRAPH",
    "TECHNIQUE_FORMAT_SIGNATURE",
    "TECHNIQUE_INSTALLED_REQUIREMENT_MATCH",
    "TECHNIQUE_LIBRARY_FILE_SUFFIX",
    "TECHNIQUE_LIST_SPLIT",
    "TECHNIQUE_MERKLE_ROOT",
    "TECHNIQUE_MODULE_ATTRIBUTE",
    "TECHNIQUE_MODULE_DOCSTRING",
    "TECHNIQUE_PACKED_VERSION",
    "TECHNIQUE_POINTER_OID",
    "TECHNIQUE_STATED_COUNT",
    "TECHNIQUE_TAG_PREFIX",
    "TECHNIQUE_TEMPLATE_COMPOSITION",
    "TECHNIQUE_TENSOR_ELEMENT_SUM",
    "TECHNIQUE_URL_PATH",
    "TECHNIQUE_VCS_TAG",
    "Technique",
    "technique_class",
    "technique_for_was",
    "techniques_of_class",
]

#: The ``derived`` techniques a writer names in its claims; their registry
#: entries below are built from these.
TECHNIQUE_CONTENT_HASH: Final = "content-hash"
TECHNIQUE_MERKLE_ROOT: Final = "merkle-root"
TECHNIQUE_FILE_STAT: Final = "file-stat"
TECHNIQUE_BYTE_COUNT: Final = "byte-count"
TECHNIQUE_TENSOR_ELEMENT_SUM: Final = "tensor-element-sum"
TECHNIQUE_ELEMENT_COUNT: Final = "element-count"
TECHNIQUE_PACKED_VERSION: Final = "packed-version"
TECHNIQUE_CODE_LOOKUP: Final = "code-lookup"
#: A file's format or container told from its signature bytes.
TECHNIQUE_FORMAT_SIGNATURE: Final = "format-signature"
#: The calling script and function of a loom library call, found on the
#: call stack.
TECHNIQUE_CALLER_FRAME: Final = "caller-frame"
#: The ``parsed`` technique of one text split into several values.
TECHNIQUE_LIST_SPLIT: Final = "list-split"
#: The ``parsed`` technique of an identifier picked out of a URL's path.
TECHNIQUE_URL_PATH: Final = "url-path"
#: The ``read`` technique of the digest a pointer file (a Git LFS
#: pointer) states for the content it stands for.
TECHNIQUE_POINTER_OID: Final = "pointer-oid"
#: The ``read`` technique of a count as a header states it (an array's
#: length, a number of records), taken as it is.
TECHNIQUE_STATED_COUNT: Final = "stated-count"
#: The ``read`` technique of the content of a file a ``file:`` directive
#: names.
TECHNIQUE_FILE_DIRECTIVE: Final = "file-directive"
#: The ``parsed`` technique of the string assigned to a named attribute of
#: a module (``__version__``), found in its source without running it,
#: for every backend.
TECHNIQUE_MODULE_ATTRIBUTE: Final = "module-attribute"
#: The ``parsed`` technique of the rest of a list item after a fixed prefix
#: (a Hub tag: ``doi:``, ``arxiv:``, ``dataset:``, ``base_model:<relation>:``).
TECHNIQUE_TAG_PREFIX: Final = "tag-prefix"
#: The ``parsed`` technique of the first prose paragraph of a card's body.
TECHNIQUE_FIRST_PARAGRAPH: Final = "first-paragraph"
#: The ``parsed`` technique of the first line of a module's docstring,
#: found in its source without running it (Flit's computed description).
TECHNIQUE_MODULE_DOCSTRING: Final = "module-docstring"
#: The ``synthesized`` technique of a version a build backend makes from
#: the nearest tag of a repository, both on a tag and off one.
TECHNIQUE_VCS_TAG: Final = "vcs-tag"
#: The ``parsed`` technique of a literal keyword argument of a named call
#: (``setup(name=...)``), found in source without running it.
TECHNIQUE_CALL_KEYWORD: Final = "call-keyword"
#: The ``synthesized`` technique of a name made from a file's name.
TECHNIQUE_FILE_NAME_STEM: Final = "file-name-stem"
#: The ``synthesized`` technique of a content type (a model file's format)
#: looked up from the file name's extension.
TECHNIQUE_FILE_EXTENSION: Final = "file-extension"
#: The ``matched`` technique of a media type told from a file's content.
TECHNIQUE_CONTENT_TYPE: Final = "content-type"
#: The ``parsed`` technique of notice lines picked out of a file's text.
TECHNIQUE_COPYRIGHT_LINES: Final = "copyright-lines"
#: The ``derived`` technique of a value read from an installed environment
#: (ruled 2026-12-09).
TECHNIQUE_ENVIRONMENT_INSPECTION: Final = "environment-inspection"
#: The ``matched`` technique of a requirement in installed metadata matched
#: to an installed package (ruled 2026-12-09).
TECHNIQUE_INSTALLED_REQUIREMENT_MATCH: Final = "installed-requirement-match"
#: The ``synthesized`` technique of a library found vendored inside another
#: package (ruled 2026-12-09).
TECHNIQUE_BUNDLED_LIBRARY: Final = "bundled-library"
#: The ``synthesized`` technique of an element recognised as a native
#: library by its file name suffix (ruled 2026-12-09).
TECHNIQUE_LIBRARY_FILE_SUFFIX: Final = "library-file-suffix"
#: The ``synthesized`` technique of text built from values by a fixed
#: template (ruled 2026-12-09).
TECHNIQUE_TEMPLATE_COMPOSITION: Final = "template-composition"
#: The ``synthesized`` technique of a value a file's format implies.
TECHNIQUE_FORMAT_IMPLIED: Final = "format-implied"
#: The ``synthesized`` technique of a description written from labels.
TECHNIQUE_LABEL_SUMMARY: Final = "label-summary"
#: The ``synthesized`` technique of a value built from an identifier by a
#: fixed pattern (a Hub dataset's page from its id).
TECHNIQUE_IDENTIFIER_COMPOSITION: Final = "identifier-composition"


@dataclass(frozen=True, kw_only=True)
class Technique:
    """One registered technique: its *name* (kebab-case, a noun phrase),
    its *method_class*, what it does (*definition*) and the old
    ``Method`` values it replaces (*was*, possibly none)."""

    name: str
    method_class: MethodClass
    definition: str
    was: tuple[str, ...] = ()


def _t(name: str, method_class: MethodClass, definition: str, *was: str) -> Technique:
    return Technique(
        name=name, method_class=method_class, definition=definition, was=was
    )


#: Every technique, in the order of the design page.
TECHNIQUES: Final[tuple[Technique, ...]] = (
    _t(
        TECHNIQUE_FILE_DIRECTIVE,
        READ,
        "content of the file a file: directive names",
        "file_directive",
    ),
    _t(
        TECHNIQUE_POINTER_OID,
        READ,
        "the digest a pointer file states for the content it stands for",
        "lfs_pointer",
    ),
    _t(
        TECHNIQUE_STATED_COUNT,
        READ,
        "a count as a header states it (an array's length, a number of "
        "records), taken as it is: Pitloom did not count the things",
        # ``array_length`` named a stated length too; an old word is listed
        # under one technique only, and that one is ``element-count``.
        "one_weight_per_feature",
    ),
    _t(
        TECHNIQUE_MODULE_ATTRIBUTE,
        PARSED,
        "the value a source file assigns to a name, such as a module's "
        "__version__, or that a project's version pattern picks out of it, "
        "found without running it",
        "attr_directive",
        "dynamic_extraction",
    ),
    _t(
        TECHNIQUE_MODULE_DOCSTRING,
        PARSED,
        "the first line of a module's docstring, found in its source without "
        "running it",
    ),
    _t(
        TECHNIQUE_CALL_KEYWORD,
        PARSED,
        "a literal keyword argument of a named call, found in source without "
        "running it",
    ),
    _t(
        TECHNIQUE_LIST_SPLIT,
        PARSED,
        "one text split into several values",
        "comma_list",
        "parsed_author_list",
    ),
    _t(
        TECHNIQUE_COPYRIGHT_LINES,
        PARSED,
        "copyright-shaped lines of a licence file, or of a file's own header",
        "copyright_notice_lines",
    ),
    _t(
        TECHNIQUE_URL_PATH,
        PARSED,
        "an identifier picked out of the path of a URL the source states",
        "hub_dataset_id",
    ),
    _t(
        TECHNIQUE_TAG_PREFIX,
        PARSED,
        "the rest of a list item after a fixed prefix",
    ),
    _t(
        TECHNIQUE_FIRST_PARAGRAPH,
        PARSED,
        "the first prose paragraph of a card's body, by a fixed rule of what "
        "is not prose",
    ),
    _t(
        TECHNIQUE_LICENSE_NAME,
        PARSED,
        "a licence named in prose, looked up to its id",
    ),
    _t(
        TECHNIQUE_LICENSE_TEXT,
        MATCHED,
        "a licence text matched to an SPDX id",
        "licenseid_detection",
    ),
    _t(
        TECHNIQUE_CONTENT_TYPE,
        MATCHED,
        "file content matched to a media type",
        "magika_content_detection",
    ),
    _t(TECHNIQUE_CONTENT_HASH, DERIVED, "digest of the bytes read"),
    _t(
        TECHNIQUE_MERKLE_ROOT,
        DERIVED,
        "one digest over the digests of an element's files, each measured by "
        "Pitloom or, for a Git LFS pointer, stated by it",
    ),
    _t(
        TECHNIQUE_FILE_STAT,
        DERIVED,
        "a size from the file system, content not read",
        "measured_stat",
    ),
    _t(TECHNIQUE_BYTE_COUNT, DERIVED, "size counted from the bytes read"),
    _t(
        TECHNIQUE_TENSOR_ELEMENT_SUM,
        DERIVED,
        "the sum, over every tensor the file lists, of the product of its shape",
        "tensor_element_sum",
    ),
    _t(
        TECHNIQUE_ELEMENT_COUNT,
        DERIVED,
        "count of things such as array elements, archive members, layers or "
        "labels, each met by Pitloom's read of the part that holds them",
        "array_length",
        "member_count",
    ),
    _t(
        TECHNIQUE_PACKED_VERSION,
        DERIVED,
        "integer decoded as a packed version",
        "semver_bit_packed",
    ),
    _t(
        TECHNIQUE_CODE_LOOKUP,
        DERIVED,
        "a code or word a file holds, mapped to its documented meaning or to "
        "the SPDX word for it",
        "crfsuite_model_type",
    ),
    _t(
        TECHNIQUE_FORMAT_SIGNATURE,
        DERIVED,
        "a file's format or container told from its signature bytes, or from "
        "a marker its format writes inside it",
    ),
    _t(
        TECHNIQUE_CALLER_FRAME,
        DERIVED,
        "the calling script found by stack inspection",
        "inspect_caller",
    ),
    # Ruled 2026-12-09 (wiring step 5), each applied only where the code
    # was measured to fit its definition.
    _t(
        TECHNIQUE_ENVIRONMENT_INSPECTION,
        DERIVED,
        "a value read from an installed environment",
    ),
    _t(
        TECHNIQUE_INSTALLED_REQUIREMENT_MATCH,
        MATCHED,
        "a requirement in installed metadata matched to an installed package",
    ),
    _t(
        TECHNIQUE_BUNDLED_LIBRARY,
        SYNTHESIZED,
        "a library found vendored inside another package",
    ),
    _t(
        TECHNIQUE_LIBRARY_FILE_SUFFIX,
        SYNTHESIZED,
        "an element recognised as a native library by its file name suffix",
    ),
    _t(
        TECHNIQUE_TEMPLATE_COMPOSITION,
        SYNTHESIZED,
        "text built from values by a fixed template",
    ),
    _t(
        TECHNIQUE_VCS_TAG,
        SYNTHESIZED,
        "a version a build backend makes from the nearest tag of a repository",
    ),
    _t(
        TECHNIQUE_FILE_NAME_STEM,
        SYNTHESIZED,
        "a name made from the file name",
        "file_name_stem",
    ),
    _t(
        TECHNIQUE_FILE_EXTENSION,
        SYNTHESIZED,
        "a file's format or content type looked up from the file name's extension",
        "extension_guess",
    ),
    _t(
        TECHNIQUE_CONVENTIONAL_FILE_NAME,
        SYNTHESIZED,
        "a file's format told from the exact file name its format's "
        "convention gives it",
    ),
    _t(
        TECHNIQUE_FORMAT_IMPLIED,
        SYNTHESIZED,
        "a value the format implies and the file does not state",
        "derived_from_format",
    ),
    _t(
        TECHNIQUE_LABEL_SUMMARY,
        SYNTHESIZED,
        "a description written from a label list",
        "generated_from_labels",
    ),
    _t(
        TECHNIQUE_IDENTIFIER_COMPOSITION,
        SYNTHESIZED,
        "a value built from an identifier by a fixed pattern",
    ),
    # Model provenance.
    _t(
        TECHNIQUE_RELATION_IMPLIED,
        SYNTHESIZED,
        "a value set from the kind of relationship another claim states",
    ),
    _t(
        TECHNIQUE_SAME_FOLDER_GROUPING,
        SYNTHESIZED,
        "several model files judged to be one model, because they lie in one "
        "folder whose configuration file describes a model; a listing of a "
        "directory's files is no judgement and has no claim",
    ),
    _t(
        TECHNIQUE_WEIGHT_COMPARISON,
        MATCHED,
        "a model of a reference set whose weights a tool's similarity measure "
        "matches with this one's: a scan's result, never a comparison with one "
        "named model",
    ),
    _t(
        TECHNIQUE_ARCHITECTURE_COMPARISON,
        MATCHED,
        "a model of a reference set that a scan matched by its weights, whose "
        "stated configuration the tool also matches with this one's: a scan's "
        "result, never a comparison with one named model",
    ),
    _t(
        STAND_IN_ROOT,
        SYNTHESIZED,
        "a root package standing for an environment",
        "synthetic environment root",
    ),
    _t(STAND_IN_NAME, SYNTHESIZED, "the name unknown, where a name is required"),
    _t(
        STAND_IN_VERSION,
        SYNTHESIZED,
        "the version unknown, where a version is required",
    ),
    _t(
        STAND_IN_CREATED,
        SYNTHESIZED,
        "a creation time of 1970, where no time is given",
    ),
)

#: Each technique by name.
TECHNIQUES_BY_NAME: Final[Mapping[str, Technique]] = MappingProxyType(
    {t.name: t for t in TECHNIQUES}
)


def technique_class(name: str) -> MethodClass | None:
    """The method class of the registered technique *name*, or ``None``
    when it is not registered."""
    entry = TECHNIQUES_BY_NAME.get(name)
    return None if entry is None else entry.method_class


def techniques_of_class(method_class: str) -> tuple[Technique, ...]:
    """The techniques of *method_class*, in registry order (none for an
    unknown class)."""
    return tuple(t for t in TECHNIQUES if t.method_class == method_class)


def technique_for_was(old: str) -> Technique | None:
    """The technique that replaces the old ``Method`` value *old*, or
    ``None`` when no technique does (the value needs none, or is unknown)."""
    for entry in TECHNIQUES:
        if old in entry.was:
            return entry
    return None
