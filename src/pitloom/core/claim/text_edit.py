# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""One segment of a claim string set after the string was written.

A claim string (:class:`~pitloom.core.claim.ClaimText`) is written where
its value is read; two facts are known only later: what holds the file it
was read from (the scanner knows the wheel or repository, the reader only
the file) and that the value shown was cut (a model's name, capped when it
is resolved). Each is one segment set in the string, every other segment
kept byte for byte: a value the sanitiser escaped is read back as its
escape, so writing the parsed claim again would escape its backslash a
second time.

See also: :mod:`pitloom.core.claim._text` (the marker, and the relabelling
of a source) and :mod:`pitloom.core.legacy_entry` (the callers).
"""

from __future__ import annotations

from pitloom.core.claim import (
    CHANGE_CUT,
    KEY_ORDER,
    ChangeSteps,
    Claim,
    ClaimText,
    SourceRef,
    claim_string,
    parse_claim_string,
    reason_class,
)
from pitloom.core.claim.class_problems import (
    blocking,
    class_problems,
    is_class_segment,
)

__all__ = ["classed_claim_text", "contained_claim_text", "cut_claim_text"]

#: What parts the segments of a claim string.
_SEPARATOR = " | "


def _segment(claim: Claim, key: str) -> str:
    """The *key* segment of *claim*'s claim string, which writes one."""
    start = f"{key}: "
    segments = claim_string(claim).split(_SEPARATOR)
    return next(segment for segment in segments if segment.startswith(start))


def _placed(text: str, key: str, segment: str) -> ClaimText:
    """*text*, a claim string that reads whole, with *segment* as its *key*
    segment: in place of the one it has, else where
    :data:`~pitloom.core.claim.KEY_ORDER` puts it."""
    order = KEY_ORDER.index(key)
    parts = text.split(_SEPARATOR)
    for index, part in enumerate(parts):
        # A numbered key (``Resolution-1``) is placed by its stem.
        name = part.partition(":")[0]
        place = KEY_ORDER.index(name if name in KEY_ORDER else name.partition("-")[0])
        if place == order:
            parts[index] = segment
            break
        if place > order:
            parts.insert(index, segment)
            break
    else:
        parts.append(segment)
    return ClaimText(_SEPARATOR.join(parts))


def contained_claim_text(text: ClaimText, label: str, container: str) -> ClaimText:
    """*text*, whose source is *label*, with *container* (both as read,
    unsanitised) as the ``Container`` of that source: the archive or
    repository that holds it; *text* itself when it names another source
    or does not parse whole."""
    parsed = parse_claim_string(text, field="")
    named = claim_string(Claim(field="", source=SourceRef(label=label)))
    if blocking(parsed.problems) or not (
        text == named or text.startswith(named + _SEPARATOR)
    ):
        return text
    held = Claim(field="", source=SourceRef(label=label, container=container))
    return _placed(text, "Container", _segment(held, "Container"))


def cut_claim_text(text: ClaimText) -> ClaimText:
    """*text* saying that only the start of its value is kept: ``cut``
    added as the last step of its ``Change``; *text* itself when it says so
    already or does not parse whole."""
    parsed = parse_claim_string(text, field="")
    change = parsed.claim.change or ChangeSteps()
    if blocking(parsed.problems) or CHANGE_CUT in change.kinds:
        return text
    cut = Claim(field="", change=ChangeSteps(kinds=(*change.kinds, CHANGE_CUT)))
    return _placed(text, "Change", _segment(cut, "Change"))


def classed_claim_text(text: ClaimText) -> tuple[ClaimText, str]:
    """*text* with the class of its reason as its ``Reason-Class`` (none
    without a reason), and the codes of what was wrong with the class it
    had; *text* itself and ``""`` when nothing was, or when it does not read
    whole."""
    parsed = parse_claim_string(text, field="")
    found = class_problems(parsed.problems)
    if not found or blocking(parsed.problems):
        return text, ""
    reason = parsed.claim.reason
    segments = text.split(_SEPARATOR)
    held = [part for part in segments if not is_class_segment(part)]
    classed = ClaimText(_SEPARATOR.join(held))
    if reason is not None:
        if reason_class(reason) is None:
            # A later reason: its class is kept, given once.
            written = [part for part in segments if is_class_segment(part)][:1]
            for part in written:
                classed = _placed(classed, "Reason-Class", part)
        else:
            own = _segment(Claim(field="", reason=reason), "Reason-Class")
            classed = _placed(classed, "Reason-Class", own)
    return classed, ", ".join(sorted({one.code for one in found}))
