# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Drift guard on the source: every catalogued message is used, every place
that says a catalogued family's text goes through the catalogue, the evidence
reasons are catalogued or pending, each line reads back as its entry, and
each entry's advice fits its actor.

See also: tests/messages/test_drift_records.py (run time) and
tests/messages/test_drift_quotes.py (docs and skills).
"""

from __future__ import annotations

import ast
import re

import pytest

from pitloom.core.claim import CATALOGUE_TO_REASON
from pitloom.core.evidence import REASON_CODES
from pitloom.messages import FRAMES, MESSAGES, Message, trusted_message
from pitloom.messages._templates import template_pattern
from tests._message_drift import (
    SAMPLES,
    SRC_ROOT,
    families_said_by,
    family_names,
    referenced_names,
    source_modules,
    string_constants,
)

#: Evidence reasons with no catalogued message yet. Shrink only: a reason
#: moves to the catalogue (its code equals the reason), never back.
PENDING: frozenset[str] = frozenset()

#: Modules that hold a catalogued family's text but say nothing: module path
#: under ``src/pitloom``, with why. Shrink only.
_NOT_EMITTERS = {
    # The reason NotAModel carries; emitters interpolate it.
    "extract/ai_model/reader.py",
    # OutsideRootError's text; the outside-project line states it itself.
    "core/path_confine.py",
    # The namespace refusal's phrase, which the credentials-unsafe lines take.
    "core/namespace_problems.py",
}

_LOG_METHODS = frozenset({"warning", "info", "error", "critical", "exception", "log"})


def test_every_reason_is_catalogued_or_pending() -> None:
    """A reason is a catalogue code, or the reason one maps to (a limit,
    ``over-<setting>``, is said by ``over-cap/<setting>``)."""
    codes = frozenset(MESSAGES)
    mapped = {reason for code, reason in CATALOGUE_TO_REASON.items() if code in codes}
    assert REASON_CODES <= codes | mapped | PENDING
    assert not (codes | mapped) & PENDING, "a catalogued reason leaves PENDING"
    assert PENDING <= REASON_CODES, "a retired reason leaves PENDING"


def test_every_family_is_exported_by_name() -> None:
    names = family_names()
    assert {m.family for m in MESSAGES.values()} == set(names)
    assert sum(len(n) for n in names.values()) == len(MESSAGES)


def _said_by_helpers(called: set[str], names: set[str]) -> set[str]:
    """The entries of *names* a catalogue module names when one of its
    public functions is in *called*: a helper that picks the entry itself
    (``warn_file_unreadable``) says each one its module names."""
    said: set[str] = set()
    for path in sorted((SRC_ROOT / "messages").glob("*.py")):
        tree = ast.parse(path.read_bytes())
        helpers = {
            node.name
            for node in tree.body
            if isinstance(node, ast.FunctionDef) and not node.name.startswith("_")
        }
        if helpers & called:
            said |= referenced_names(tree) & names
    return said


def test_every_catalogued_message_is_used_outside_the_catalogue() -> None:
    """Named outside the catalogue, or said by a catalogue helper called
    there."""
    names = {n for found in family_names().values() for n in found}
    called: set[str] = set()
    for _, tree in source_modules():
        called |= referenced_names(tree)
    used = (called & names) | _said_by_helpers(called, names)
    assert not names - used, f"unused: {sorted(names - used)}"


def test_a_module_saying_a_family_text_uses_the_catalogue() -> None:
    """A string holding a pattern's wording sits in a module that refers to
    an entry of that family (the emit helper, its extra or its exception)."""
    names = family_names()
    found = []
    for path, tree in source_modules():
        said = families_said_by(string_constants(tree))
        if said and path not in _NOT_EMITTERS:
            used = referenced_names(tree)
            found += [
                f"{path}: {family}"
                for family in sorted(said)
                if not used & set(names[family])
            ]
    assert not found, found


def _says(node: ast.Call) -> bool:
    """Whether a call's own strings hold a family's line text whole."""
    texts = [c for arg in node.args for c in string_constants(arg)]
    return bool(families_said_by(texts, whole=True))


def _bare_calls(tree: ast.AST) -> list[str]:
    """The names of the log calls (above ``DEBUG``) and ``print_error`` calls
    in *tree* that say a family's text without its code. The name and the
    keywords are read first: :func:`_says` matches each text with each
    family, and few calls come that far."""
    bare = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        name = getattr(node.func, "attr", getattr(node.func, "id", ""))
        if name not in _LOG_METHODS | {"print_error"}:
            continue
        key = "code" if name == "print_error" else "extra"
        if not any(kw.arg == key for kw in node.keywords) and _says(node):
            bare.append(name)
    return bare


def test_every_call_saying_a_family_text_carries_its_code() -> None:
    """Each says it through the catalogue instead (``emit``,
    ``CodedValueError``), or at least carries the code; a sibling message
    sharing a tail (``not listed as an AI model``) is not one."""
    bare = [
        f"{path}: {n}" for path, tree in source_modules() for n in _bare_calls(tree)
    ]
    assert not bare, bare


@pytest.mark.parametrize(
    ("call", "bare"),
    [
        ("log.warning({text})", ["warning"]),
        ("log.log(level, {text}, name)", ["log"]),
        ("print_error({text})", ["print_error"]),
        ("warning({text})", ["warning"]),
        ("log.warning({text}, extra=coded)", []),
        ("print_error({text}, code=code)", []),
        ("log.warning({text}, code=code)", ["warning"]),
        ("print_error({text}, extra=coded)", ["print_error"]),
        ("log.debug({text})", []),
        ("log.warning('own words')", []),
        ("log.warning(prefix + {text})", ["warning"]),
        ("log.warning(shown(log.error({text})))", ["warning", "error"]),
    ],
)
def test_a_planted_bare_call_is_found(call: str, bare: list[str]) -> None:
    text = (
        "FILE=%s: Git LFS pointer, content not read; run 'git lfs pull' for the content"
    )
    assert _bare_calls(ast.parse(call.format(text=repr(text)))) == bare


def _trusted_after(head: str, text: str, message: Message, level: str) -> bool:
    """Whether *text* after a frame printing *head* (one taking no values)
    is one of *message*'s lines at *level*: a frame of that text allows the
    code (two frames may print one text: the hook's ``ERROR`` frame and its
    warnings'), or *head* and *text* together are one of its lines
    unframed (``Build: `` then an ``Options: `` line is the build line, its
    free name ``Options: <name>``)."""
    framed = any(
        not f.fields and f.render({}) == head and f.allows(message.code, level)
        for f in FRAMES
    )
    shapes = (
        template_pattern(ln.template) for ln in message.lines if ln.level == level
    )
    return framed or any(re.fullmatch(shape, head + text) for shape in shapes)


@pytest.mark.parametrize("entry", sorted(MESSAGES), ids=str)
def test_each_line_reads_back_as_its_entry(entry: str) -> None:
    """Every line, with a sample value for each field, alone and after each
    frame that allows its code at its level, is trusted as its entry, and
    at no other level; after a frame that takes no values (``Git source: ``,
    ``Build: ``), which no line's own value can take in, only when a frame
    of that text allows the code. (A frame's ``FILE=`` text may read as a
    line's own ``FILE=`` value.)"""
    message = MESSAGES[entry]
    for line in message.lines:
        text = line.render({name: SAMPLES[name] for name in line.fields})
        for frame in FRAMES:
            head = frame.render({name: SAMPLES[name] for name in frame.fields})
            printed = f"{line.level}: {head}{text} [{message.code}]"
            allowed = frame.allows(message.code, line.level)
            if allowed:
                assert trusted_message(printed) is message, printed
            elif not frame.fields:
                trusted = _trusted_after(head, text, message, line.level)
                assert (trusted_message(printed) is message) is trusted, printed
        printed = f"{line.level}: {text} [{message.code}]"
        assert trusted_message(printed) is message, printed
        for other in {"ERROR", "WARNING", "INFO"} - message.levels:
            assert trusted_message(f"{other}: {text} [{message.code}]") is None


@pytest.mark.parametrize("entry", sorted(MESSAGES), ids=str)
def test_the_advice_fits_its_actor(entry: str) -> None:
    """``user``: an agent relays the advice and does not act on it;
    ``caller``: the program that ran the command may fix it itself."""
    message = MESSAGES[entry]
    relayed = message.advice.startswith("Tell the user")
    if message.actor == "user":
        assert relayed and " Do not " in message.advice, message.advice
    else:
        assert not relayed, message.advice


def test_no_two_entries_share_a_line() -> None:
    lines = [(ln.level, ln.template) for m in MESSAGES.values() for ln in m.lines]
    assert len(lines) == len(set(lines))
