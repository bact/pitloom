# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Property comparison and merging for SPDX 3 fragment unification.

See also: :mod:`pitloom.assemble.spdx3._fragments_unify` (the merge that
calls these) and :mod:`pitloom.assemble.spdx3.fragments` (facade).
"""

from __future__ import annotations

import json
import logging
from collections.abc import Callable, Iterable
from itertools import groupby
from operator import itemgetter
from typing import TYPE_CHECKING, Any, Final, TypeVar

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._fragments_classless import classed_statement
from pitloom.assemble.spdx3._fragments_comment import said_once
from pitloom.assemble.spdx3._fragments_equal import same_json
from pitloom.assemble.spdx3._provenance_comment import (
    provenance_line_parts,
    read_source_outcome_line,
)
from pitloom.assemble.spdx3.model_derivations import fold_derivations
from pitloom.core.claim.line import is_claim_line
from pitloom.core.model_parameters import (
    PARAMETER_COUNT_KEY,
    is_parameter_count_text,
    with_parameter_count_note,
)
from pitloom.export.spdx3_describe import describe_value, property_names
from pitloom.export.spdx3_json import require_spdx_id
from pitloom.messages.fragment_merges import (
    DescribedValue,
    warn_property_conflict,
)

if TYPE_CHECKING:
    from pitloom.assemble.spdx3._fragments_conflicts import PropertyFold

log = logging.getLogger(__name__)

_Object = TypeVar("_Object", bound=spdx3.SHACLObject)

_SKIP_MERGE_PROPS = frozenset({"creationInfo", "_id"})
_KEYED_DICT_PROPS = frozenset({"ai_hyperparameter", "ai_metric"})
#: A relationship's ``completeness``, whose ``noAssertion`` is a
#: placeholder (:func:`is_no_assertion`).
COMPLETENESS: Final = "completeness"
_NO_ASSERTION: Final = str(spdx3.RelationshipCompleteness.noAssertion)


def _class_properties(obj: spdx3.SHACLObject) -> Iterable[str]:
    """Return the declared Python property names on *obj*'s class."""
    return property_names(obj)


def merge_value(value: Any) -> str | DescribedValue:
    """*value*, a merged property value, as a ``kept``/``dropped`` argument of
    a merge line: a ``str`` as it is (the line quotes it), anything else
    described (:func:`~pitloom.export.spdx3_describe.describe_value`)."""
    if isinstance(value, str):
        return value
    return DescribedValue(describe_value(value))


def _normalize_value(value: Any) -> Any:
    """Return a comparable, hashable-shaped representation of a property value.

    An element reference compares by id, whether it is the element object
    (a deserialised fragment links its own) or the id string (a build
    writes ids); an object with no id (a ``Hash``) by its content."""
    if value is None:
        return (0, None)
    if isinstance(value, spdx3.Element) and value.spdxId:
        return (3, "str", str(value.spdxId))
    if isinstance(value, spdx3.SHACLObject):
        return (1, _signature(value))
    if isinstance(value, spdx3.ListProxy):
        return (2, tuple(_normalize_value(v) for v in value))
    if isinstance(value, (list, tuple)):
        return (2, tuple(_normalize_value(v) for v in value))
    return (3, type(value).__name__, value)


def _undeclared(obj: spdx3.SHACLExtensibleObject) -> list[tuple[str, tuple[str, ...]]]:
    """Each property of *obj* its class does not declare, by IRI, with its
    values as JSON texts, sorted. As the serialisation does, one value is a
    list of it and an empty list is no property; a text equals itself where
    a value may not (``NaN``) or has no hash (an object)."""
    found: list[tuple[str, tuple[str, ...]]] = []
    for iri in sorted(key[1] for key in obj.property_keys() if key[0] is None):
        value = obj[iri]
        values = value if isinstance(value, list) else [value]
        if values:
            texts = (json.dumps(v, sort_keys=True, default=str) for v in values)
            found.append((iri, tuple(sorted(texts))))
    return found


def _signature(obj: spdx3.SHACLObject) -> tuple[Any, ...]:
    """Return a comparable signature of *obj*'s content; of an extension of
    a type the bindings do not know, its type and its properties, which the
    class does not declare (:func:`_undeclared`)."""
    parts: list[Any] = [type(obj).__name__]
    for pyname in sorted(_class_properties(obj)):
        if pyname in _SKIP_MERGE_PROPS:
            continue
        parts.append((pyname, _normalize_value(getattr(obj, pyname, None))))
    if isinstance(obj, spdx3.SHACLExtensibleObject):
        parts += [str(obj.get_type()), *_undeclared(obj)]
    return tuple(parts)


def type_and_id(obj: spdx3.SHACLObject) -> tuple[str, str]:
    """The name of *obj*'s type and its id, empty for none."""
    return type(obj).__name__, getattr(obj, "_id", None) or ""


def canonical_order(
    objects: Iterable[_Object], key: Callable[[_Object], Any] = type_and_id
) -> list[_Object]:
    """*objects*, a set's in any order, in the one order a merge reads them
    in: by *key*, and those it does not tell apart by their content.

    This order decides which of two duplicates survives, whose properties
    the SBOM has: changing it changes SBOM output content; re-verify
    ``test_graph_element_ordering`` and
    ``test_combined_output_is_deterministic``. The content
    (:func:`_signature`) is read of objects with an equal key only: read of
    every object, it is most of the time a merge of a large document takes."""
    keyed = sorted(((key(obj), obj) for obj in objects), key=itemgetter(0))
    ordered: list[_Object] = []
    for _, run in groupby(keyed, key=itemgetter(0)):
        same = [obj for _, obj in run]
        ordered += sorted(same, key=_signature) if len(same) > 1 else same
    return ordered


def _is_empty(value: Any) -> bool:
    if value is None:
        return True
    if isinstance(value, (str, list, spdx3.ListProxy)):
        return len(value) == 0
    return False


def is_no_assertion(value: Any) -> bool:
    """Whether *value* is the ``noAssertion`` completeness: a placeholder,
    not a claim, so a stated ``complete`` or ``incomplete`` replaces it."""
    return str(value) == _NO_ASSERTION


def _without_placeholder(canonical_val: Any, dup_val: Any) -> tuple[Any, Any]:
    """The two completeness values to merge, a ``noAssertion`` dropped
    where the other side states a value: it then states nothing."""
    if is_no_assertion(dup_val) and not _is_empty(canonical_val):
        return canonical_val, None
    if is_no_assertion(canonical_val):
        return None, dup_val
    return canonical_val, dup_val


def _paths_suffix_match(a: Any, b: Any) -> bool:
    """True when *a* and *b* are path strings naming the same file at
    different depths."""
    if not isinstance(a, str) or not isinstance(b, str):
        return False
    return a.endswith("/" + b) or b.endswith("/" + a)


def _differs(canonical_val: Any, dup_val: Any) -> bool:
    """True when *dup_val* is set and is not *canonical_val*."""
    return not _is_empty(dup_val) and _normalize_value(dup_val) != _normalize_value(
        canonical_val
    )


def _same_json_text(first: Any, second: Any) -> bool:
    """True for two texts that are one JSON value in two spellings."""
    return (
        isinstance(first, str) and isinstance(second, str) and same_json(first, second)
    )


def _one_statement(pyname: str, first: Any, second: Any) -> str | None:
    """The one statement of two that state the same in two spellings (a
    reason with and without its class); ``None`` for any other pair."""
    if pyname != "statement" or not (
        isinstance(first, str) and isinstance(second, str)
    ):
        return None
    return classed_statement(first, second)


def _merge_scalar(
    canonical: spdx3.Element,
    pyname: str,
    canonical_val: Any,
    dup_val: Any,
    fold: PropertyFold | None = None,
) -> None:
    if _is_empty(canonical_val):
        if not _is_empty(dup_val):
            setattr(canonical, pyname, dup_val)
            if fold is not None:
                fold.filled(pyname)
        return
    if _differs(canonical_val, dup_val):
        if _same_json_text(canonical_val, dup_val):
            log.debug(
                "Merge: %r on %s holds the same JSON in another spelling; keeping %s.",
                pyname,
                describe_value(canonical),
                describe_value(canonical_val),
            )
            return
        kept = _one_statement(pyname, canonical_val, dup_val)
        if kept is not None:
            log.debug(
                "Merge: %s holds one statement in two spellings; keeping the "
                "one that loses nothing.",
                describe_value(canonical),
            )
            setattr(canonical, pyname, kept)
            return
        if pyname == "name" and _paths_suffix_match(canonical_val, dup_val):
            log.debug(
                "Merge: %s known as both %r and %r; keeping %r.",
                describe_value(canonical),
                canonical_val,
                dup_val,
                canonical_val,
            )
            return
        warn_property_conflict(
            log,
            spdx_id=require_spdx_id(canonical),
            prop=pyname,
            kept=merge_value(canonical_val),
            dropped=merge_value(dup_val),
        )
        if fold is not None:
            fold.differs(pyname, canonical_val, dup_val)


def _comment_separator(first: str, second: str) -> str:
    """What joins two comments: a line break when a claim string
    (:func:`~pitloom.core.claim.line.is_claim_line`), a provenance line of any
    version (:func:`~pitloom.assemble.spdx3._provenance_comment.provenance_line_parts`)
    or a source outcome's line
    (:func:`~pitloom.assemble.spdx3._provenance_comment.read_source_outcome_line`)
    would otherwise share a line with the other comment, ``"; "`` else."""
    for line in (first.rpartition("\n")[2], second):
        if is_claim_line(line):
            return "\n"
        if provenance_line_parts(line) is not None:
            return "\n"
        if read_source_outcome_line(line) is not None:
            return "\n"
    return "; "


def _comment_lines(comment: str) -> list[tuple[str, list[str]]]:
    """The lines of *comment*, each as the prefix of a provenance line of any
    version (``""`` for any other line) and its parts after it; a source
    outcome's line is one part, whatever its note holds."""
    lines: list[tuple[str, list[str]]] = []
    for line in comment.split("\n"):
        whole = read_source_outcome_line(line) is not None
        other = [line] if whole else line.split("; ")
        lines.append(provenance_line_parts(line) or ("", other))
    return lines


def _joined(whole: str, more: str) -> str:
    """*whole* with each part of *more* (:func:`_comment_lines`) it does not
    hold yet appended, in *more*'s order: two parts adjacent in *more* keep
    the separator between them, another one gets
    :func:`_comment_separator`'s. A ``"; "`` inside one comment separates
    two parts too. The parts of a provenance line stay on one line, under
    its prefix, whichever of them *whole* holds."""
    present = {(pre, part) for pre, parts in _comment_lines(whole) for part in parts}
    joined = whole
    adjacent = False  # the part before, in *more*, was appended
    for prefix, parts in _comment_lines(more):
        begun = False  # a part of this line was appended
        for part in parts:
            if (prefix, part) in present:
                adjacent = False
                continue
            headed = part if begun else prefix + part
            if begun and (adjacent or prefix):
                separator = "; "
            elif adjacent:
                separator = "\n"
            else:
                separator = _comment_separator(joined, headed)
            joined += separator + headed
            present.add((prefix, part))
            begun = adjacent = True
    return joined


def _merge_comment(canonical: spdx3.Element, canonical_val: Any, dup_val: Any) -> None:
    """*canonical*'s comment once a duplicate's (*dup_val*) is merged into
    it: the parts of *dup_val* it lacks appended (:func:`_joined`; how a
    relationship says a model was derived in one part,
    :func:`~pitloom.assemble.spdx3.model_derivations.fold_derivations`), or
    the one given, each time read through
    :func:`~pitloom.assemble.spdx3._fragments_comment.said_once`; none when
    nothing is left."""
    texts = [str(v) for v in (canonical_val, dup_val) if not _is_empty(v)]
    if len(texts) == 2:
        merged = _joined(*texts)
        if isinstance(canonical, spdx3.Relationship):
            merged = fold_derivations(merged)
    elif texts:
        merged = texts[0]
    else:
        return
    kept = said_once(merged)
    if kept:
        canonical.comment = kept
    else:
        del canonical.comment


def _merge_list(
    canonical: spdx3.Element, pyname: str, canonical_val: Any, dup_val: Any
) -> None:
    canonical_items = list(canonical_val) if canonical_val else []
    dup_items = list(dup_val) if dup_val else []
    if not dup_items:
        return

    # One key per item: an element by id (object or string), an object with
    # no id by its content, anything else by value.
    present = {_normalize_value(existing) for existing in canonical_items}
    merged = list(canonical_items)
    for item in dup_items:
        key = _normalize_value(item)
        if key in present:
            continue
        present.add(key)
        merged.append(item)

    if len(merged) != len(canonical_items):
        setattr(canonical, pyname, merged)


def _merge_colliding_entry(
    canonical: spdx3.Element,
    pyname: str,
    kept: Any,
    dropped: Any,
    fold: PropertyFold | None = None,
) -> None:
    """Fold the *dropped* entry into the *kept* one of the same key: a value
    the kept entry lacks is filled in, a different one is dropped with a
    ``WARNING:`` (as :func:`_merge_scalar` does), the same JSON is quiet."""
    kept_val = getattr(kept, "value", None)
    dropped_val = getattr(dropped, "value", None)
    if _is_empty(kept_val):
        if not _is_empty(dropped_val):
            kept.value = dropped_val
            if fold is not None:
                fold.filled(pyname, str(kept.key))
        return
    if not _differs(kept_val, dropped_val):
        return
    if _same_json_text(kept_val, dropped_val):
        return
    warn_property_conflict(
        log,
        spdx_id=require_spdx_id(canonical),
        prop=pyname,
        key=str(kept.key),
        kept=merge_value(kept_val),
        dropped=merge_value(dropped_val),
    )
    if fold is not None:
        fold.differs(pyname, kept_val, dropped_val, str(kept.key))


def _merge_dictionary_entries(
    canonical: spdx3.Element,
    pyname: str,
    canonical_val: Any,
    dup_val: Any,
    fold: PropertyFold | None = None,
) -> None:
    """Union two ``DictionaryEntry`` lists by key; canonical wins on a key
    collision (:func:`_merge_colliding_entry`)."""
    canonical_entries = list(canonical_val) if canonical_val else []
    dup_entries = list(dup_val) if dup_val else []
    if not dup_entries:
        return

    by_key: dict[str, Any] = {
        entry.key: entry
        for entry in reversed(canonical_entries)
        if getattr(entry, "key", None)
    }
    merged = list(canonical_entries)
    for entry in dup_entries:
        key = getattr(entry, "key", None)
        if key is not None and key in by_key:
            _merge_colliding_entry(canonical, pyname, by_key[key], entry, fold)
            continue
        merged.append(entry)
        if key is not None:
            by_key[key] = entry
            if fold is not None:
                fold.filled(pyname, str(key))

    if len(merged) != len(canonical_entries):
        setattr(canonical, pyname, merged)


def _merge_properties(
    canonical: spdx3.Element,
    duplicate: spdx3.Element,
    skip: frozenset[str] = frozenset(),
    fold: PropertyFold | None = None,
) -> None:
    """Fold *duplicate*'s fields, less *skip*, into *canonical* in place;
    *fold* is told of each value taken and each one dropped."""
    for pyname in _class_properties(canonical):
        if pyname in _SKIP_MERGE_PROPS or pyname in skip:
            continue
        canonical_val = getattr(canonical, pyname, None)
        dup_val = getattr(duplicate, pyname, None)

        if pyname in _KEYED_DICT_PROPS:
            _merge_dictionary_entries(canonical, pyname, canonical_val, dup_val, fold)
        elif pyname == "comment":
            if isinstance(canonical, spdx3.ai_AIPackage):  # note derived below
                canonical_val = with_parameter_count_note(canonical_val, False)
                dup_val = with_parameter_count_note(dup_val, False)
            _merge_comment(canonical, canonical_val, dup_val)
        elif pyname == COMPLETENESS:
            _merge_scalar(
                canonical, pyname, *_without_placeholder(canonical_val, dup_val), fold
            )
        elif isinstance(canonical_val, spdx3.ListProxy) or isinstance(
            dup_val, spdx3.ListProxy
        ):
            _merge_list(canonical, pyname, canonical_val, dup_val)
        else:
            _merge_scalar(canonical, pyname, canonical_val, dup_val, fold)
    if isinstance(canonical, spdx3.ai_AIPackage):
        _finish_parameter_count_note(canonical)


def _finish_parameter_count_note(package: spdx3.ai_AIPackage) -> None:
    """Derive the count note of a merged *package* from its entries, not
    from the comments merged: one note, the first line, iff a
    ``parameters`` entry that reads as a count is left (not ``7B``)."""
    has_count = any(
        getattr(entry, "key", None) == PARAMETER_COUNT_KEY
        and is_parameter_count_text(getattr(entry, "value", None))
        for entry in package.ai_hyperparameter or []
    )
    comment = with_parameter_count_note(package.comment, has_count)
    if comment is None:
        del package.comment  # the binding takes no None
    else:
        package.comment = comment
