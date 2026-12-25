# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What differs between the two runs of one input, each difference with its
*kind*: a line with nothing of the input in it, so that one change of
Pitloom gives one kind over the whole corpus.

See also: ``_rs_read.py`` (the facts), ``_rs_rules.py`` (which pull request
made a kind).
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterable, Iterator
from dataclasses import dataclass

from _rs_read import Fact, Facts, read_facts

__all__ = ["Difference", "Outcome", "differences"]


@dataclass(frozen=True)
class Outcome:
    """What one run gave: exit status, standard error, SBOM and standard
    output."""

    exit_code: int
    stderr: str
    sbom: bytes | None
    stdout: str = ""


@dataclass(frozen=True)
class Difference:
    """One difference of the run *run*: its *kind*, where it is (*subject*)
    and what each side says. *lost*: a value of the base the head does not
    say of the same subject."""

    kind: str
    run: str
    subject: str
    base: str
    head: str
    lost: bool = False


_MASKED_STEMS = ("hyperparameter", "property", "project_url")
_KEYED = re.compile(r"^(ai_hyperparameter|software_additionalPurpose)\[.*\]$")
#: The parts that hold the keys of an entry: read only where both sides have
#: the entry in that form, for a claim says other keys than the older form;
#: and those of the Annotations, read where both sides have one.
_FORMS = ("claim", "entry", "annotation")
_TAG = re.compile(r"^(ERROR|WARNING|INFO): ")
_CODE = re.compile(r"\[([a-z][a-z0-9]*(?:-[a-z0-9]+)+(?:/[a-z0-9-]+)?)\]")
_TRACEBACK = "\nTraceback (most recent call last):"
_KEY = re.compile(r"(?:^| )([A-Z][A-Z0-9_]*)=")
_MODIFIED = re.compile(r"\bMODIFIED=\S+")
_QUOTED = re.compile(r"'[^']*'|\"[^\"]*\"|`[^`]*`")
_WORD = re.compile(r"\S*(?:[/\\=@]|\d)\S*")


def _type_of(subject: str) -> str:
    """The type part of *subject*: names and numbers dropped."""
    if not subject.startswith("<"):
        return subject.split(" ", 1)[0]
    words = re.sub(r"<([A-Za-z]+)(?: [^>]*)?>", r"\1", subject)
    return words


def _name_of(fact: Fact) -> str:
    if fact.part in _FORMS and ":" in fact.name:
        field, _, key = fact.name.rpartition(":")
        return f"{_name_of(Fact('provenance', '', field))}:{key}"
    stem, dot, _ = fact.name.partition(".")
    if dot and stem in _MASKED_STEMS:
        return f"{stem}.*"
    found = _KEYED.match(fact.name)
    return f"{found[1]}[*]" if found else fact.name


def _kind(fact: Fact, move: str) -> str:
    words = (fact.part, _type_of(fact.subject), _name_of(fact), move)
    return " ".join(word for word in words if word)


def _entries(facts: Facts) -> set[tuple[str, str, str]]:
    """The ``(form, subject, field)`` of each entry whose keys were read."""
    return {
        (f.part, f.subject, f.name.rpartition(":")[0])
        for f in facts
        if f.part in _FORMS
    }


def _told_elsewhere(
    fact: Fact, one_sided: bool, both: set[tuple[str, str, str]]
) -> bool:
    """Whether another fact tells *fact*: the type of a value that is on one
    side only, a key of an entry *both* sides do not have in one form."""
    if fact.part in _FORMS:
        return (*fact[:2], fact.name.rpartition(":")[0]) not in both
    return fact.part == "property" and fact.name.endswith(":type") and one_sided


def _pairs(base: Facts, head: Facts) -> Iterator[tuple[Fact, str, bool]]:
    """``(fact, move, lost)`` of each fact the sides do not state alike; of
    an element or relationship on one side only, itself alone."""
    whole = ("element", "relationship")
    both = _entries(base) & _entries(head)
    held = [{f.subject for f in side if f.part in whole} for side in (base, head)]
    for fact in sorted(base.keys() | head.keys()):
        old, new = base.get(fact), head.get(fact)
        if old == new:
            continue
        if _told_elsewhere(fact, old is None or new is None, both):
            continue
        if fact.part not in whole and (held[0] ^ held[1]) & {fact.subject}:
            continue
        move = "added" if old is None else "gone" if new is None else "changed"
        lost = fact.part not in ("ids", "unlisted")
        lost = lost and bool(set(old or ()) - set(new or ()))
        yield fact, move, lost


def _short(values: Iterable[str] | None) -> str:
    text = " ; ".join(values or ())
    return text if len(text) <= 300 else text[:297] + "..."


def _sbom(run: str, base: Outcome, head: Outcome) -> Iterator[Difference]:
    if (base.sbom is None) != (head.sbom is None):
        move = "added" if base.sbom is None else "gone"
        yield Difference(f"sbom {move}", run, "", "", "", move == "gone")
        return
    old, new = read_facts(base.sbom), read_facts(head.sbom)
    for fact, move, lost in _pairs(old, new):
        subject = f"{fact.subject} {fact.name}".strip()
        yield Difference(
            _kind(fact, move),
            run,
            subject,
            _short(old.get(fact)),
            _short(new.get(fact)),
            lost,
        )


def _message_kind(line: str) -> str:
    """The level and code of *line*, or its words with what an input gives
    masked."""
    tag = _TAG.match(line)
    if tag is None and line.startswith((" ", "usage: ")):
        return "usage text"
    level = tag[1] if tag else "untagged"
    code = _CODE.search(line)
    if code:
        return f"{level} [{code[1]}]"
    said = _WORD.sub("~", _QUOTED.sub("~", line[tag.end() if tag else 0 :]))
    return f"{level} {said[:90]}"


def _messages(run: str, base: str, head: str) -> Iterator[Difference]:
    old, new = Counter(base.splitlines()), Counter(head.splitlines())
    gone: dict[str, list[str]] = {}
    come: dict[str, list[str]] = {}
    for lines, into in ((old - new, gone), (new - old, come)):
        for line in lines.elements():
            into.setdefault(_message_kind(line), []).append(line)
    for kind in sorted(gone.keys() | come.keys()):
        before, after = gone.get(kind, []), come.get(kind, [])
        move = "reworded" if before and after else "gone" if before else "added"
        if len(before) != len(after) and move == "reworded":
            move = "more or fewer"
        yield Difference(
            f"message {kind} {move}", run, "", _short(before), _short(after)
        )


def _outputs(run: str, base: str, head: str) -> Iterator[Difference]:
    """The lines of standard output, told by the keys they hold."""
    old, new = (
        Counter(_MODIFIED.sub("MODIFIED=~", text).splitlines()) for text in (base, head)
    )
    for lines, move in ((old - new, "gone"), (new - old, "added")):
        for shape in sorted({" ".join(_KEY.findall(line)) for line in lines}):
            said = [n for n in lines if " ".join(_KEY.findall(n)) == shape]
            before, after = (said, []) if move == "gone" else ([], said)
            kind = f"stdout {shape or 'text'} {move}"
            yield Difference(kind, run, "", _short(before), _short(after))


def differences(run: str, base: Outcome, head: Outcome) -> list[Difference]:
    """Every difference of *run* between its two outcomes."""
    found = []
    if base.exit_code != head.exit_code:
        kind = f"exit {base.exit_code} -> {head.exit_code}"
        found.append(Difference(kind, run, "", "", ""))
    crashed = [_TRACEBACK in f"\n{side.stderr}" for side in (base, head)]
    if any(crashed):
        # A difference even where both crash: the run compares nothing.
        where = "both" if all(crashed) else "gone" if crashed[0] else "added"
        found.append(Difference(f"traceback {where}", run, "", "", ""))
    found += _messages(run, base.stderr, head.stderr)
    found += _outputs(run, base.stdout, head.stdout)
    found += _sbom(run, base, head)
    return found
