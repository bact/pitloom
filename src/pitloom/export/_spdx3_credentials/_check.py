# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The check of an SBOM's credential findings against a run's
:class:`~pitloom.core.credential_policy.CredentialPolicy`: warn of each
(``warn`` mode) or refuse the SBOM (``refuse`` mode), an accepted or weak
value said more quietly, a stale accepted fingerprint warned of.

See also: :mod:`pitloom.export._spdx3_credentials._find` (the findings) and
:mod:`pitloom.messages.url_credentials` (the lines said).
"""

from __future__ import annotations

from bisect import bisect_left, bisect_right
from typing import TYPE_CHECKING, Any

from pitloom.core.claim.memory import forget_claim_strings
from pitloom.core.credential_policy import full_fingerprint
from pitloom.core.shown_address import shown_address
from pitloom.core.unkept_params import (
    SearchText,
    mask_unkept,
    masks_remembered,
    search_text,
    shown_masked,
    strip_unkept,
    without_mint,
)
from pitloom.core.unshown import (
    UNSHOWN,
    address_shown,
    holds_masks_alone,
    raw_start,
)
from pitloom.core.untrusted_text import unescape_display_controls_any
from pitloom.core.url_masking import (
    URL_AS_PATH_RE,
    find_url_credentials,
)
from pitloom.export._spdx3_credentials._find import (
    GraphFinding,
    element_name,
    find_graph_credentials,
    graph_strings,
)
from pitloom.export._spdx3_credentials._hit import url_words
from pitloom.export._spdx3_credentials._mask import Stated
from pitloom.export._spdx3_credentials._places import as_url
from pitloom.export._spdx3_credentials._unshown import shown_or_hidden
from pitloom.messages.url_credentials import (
    refused_error,
    say_accepted,
    say_conflict_masked,
    say_more_file_names,
    say_refused,
    say_stale_fingerprint,
    say_weak,
    say_weak_masked,
    say_written,
)
from pitloom.messages.wheels import NAMED_MEMBERS

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator

    from pitloom.core.credential_policy import CredentialPolicy

__all__ = ["check_graph_credentials"]


def check_graph_credentials(
    graph: list[dict[str, Any]],
    policy: CredentialPolicy,
    *,
    every_string: bool = False,
    stated: Stated | None = None,
) -> None:
    """Warn of, or refuse, each value of a read field of *graph* that holds
    a credential *policy* does not accept by its fingerprint: in the
    ``warn`` mode (``policy.refuse`` false) one ``WARNING:`` per distinct
    value, the SBOM written as it is; in the ``refuse`` mode one ``ERROR:``
    per distinct value, in graph order, then the error; many names of files
    are counted (:func:`_counted`). A value accepted by
    its fingerprint is stated as written with a quieter ``WARNING:`` in
    either mode; a weak one (a parameter of a weak name, an ``ssh`` account
    name) is only warned of, once per address shown (two values masked
    alike, or alike but for surrounding white space or a display escape,
    are one line: :func:`_address`), or told as masked when its every such
    parameter's value is ``***`` in what is written
    (:mod:`pitloom.export._spdx3_credentials._mask`) and no string of
    *graph*, prose and statement text included, states that address with a
    value there (:func:`_raw_written`), nor does a value shown alike. An
    accepted fingerprint that matches no value found is warned of too.
    *graph* is never changed.

    A credential a conflict record held is stated masked (*stated*): one
    ``WARNING:`` per mask. In the ``refuse`` mode, one not accepted still
    refuses the SBOM.

    *stated* is what masking *graph* left in it
    (:func:`~pitloom.export._spdx3_credentials._mask.mask_graph_values`):
    each value and URL in it no finding names is told of alike, after them.

    *every_string* is for an SBOM Pitloom did not write and states as
    written (``embed-wheel --sbom``): its keys need not be the compact names
    of :data:`URL_FIELDS` (an expanded IRI, a prefixed key, a value object,
    an ``@context``), so every string in it is read too, as a whole URL
    value (a statement Pitloom writes by its strings and keys, not whole): a
    string that is not a URL holds no finding.

    It lets go of the claim strings remembered
    (:mod:`pitloom.core.claim.memory`), which may hold a credential.

    Raises:
        pitloom.messages.CodedValueError: ``credentials-unsafe/refused``, in
            the ``refuse`` mode only; its text and ``args`` name no URL, and
            it has no context.
    """
    try:
        with masks_remembered():
            _check(graph, policy, every_string, Stated() if stated is None else stated)
    finally:
        forget_claim_strings()


def _check(
    graph: list[dict[str, Any]],
    policy: CredentialPolicy,
    every_string: bool,
    stated: Stated,
) -> None:
    """:func:`check_graph_credentials`, the claim strings read remembered."""
    findings = [
        item
        for item in find_graph_credentials(graph, every_string=every_string)
        if not _is_minted(item)
        and (item.finding.weak or not holds_masks_alone(item.value))
    ]
    hidden = _masked_in_records(stated, {item.value for item in findings})
    unaccepted = [
        item
        for item in (*(hidden if policy.refuse else ()), *findings)
        if not item.finding.weak and not policy.accepts_value(item.value)
    ]
    counted = _counted(unaccepted)
    masked = [i.value for i in findings if _masked(i)] + list(stated.masked)
    raw = _raw_written(graph, masked)
    # An address that one value writes as it is: said as written.
    as_written = {_address(value) for value in (*raw, *stated.as_written)}
    as_written |= {
        _address(i.shown) for i in findings if i.finding.weak and not _masked(i)
    }
    # A strong finding's own line says its value is written.
    weak_said = {
        _address(i.value)
        for i in findings
        if not i.finding.weak and i.value not in counted
    }
    for item in findings:
        if item.finding.weak:
            _say_weak(item.shown, as_written, weak_said)
        elif policy.accepts_value(item.value):
            say_accepted(_named(item)[0], item.fingerprint)
    for text in (*stated.masked, *stated.as_written):
        part = text in stated.part
        _say_weak(text, as_written, weak_said, cut=True, hidden=part)
    own_line = {i.value for i in (*findings, *unaccepted)} - counted
    _say_records(graph, stated, own_line)
    _warn_stale(policy, [*findings, *hidden], _document_name(graph))
    _say_unaccepted(unaccepted, counted, refuse=policy.refuse)
    if policy.refuse and unaccepted:
        raise refused_error(len(unaccepted)) from None


def _counted(unaccepted: list[GraphFinding]) -> set[str]:
    """The values of *unaccepted* that no line of their own names: of those
    that are the name of a file and stand nowhere else, which an archive can
    hold any number of, the ones past the first
    :data:`~pitloom.messages.wheels.NAMED_MEMBERS`. No value of another
    field is one."""
    names = [item.value for item in unaccepted if item.file_name]
    return set(names[NAMED_MEMBERS:])


def _say_unaccepted(
    unaccepted: list[GraphFinding], counted: set[str], *, refuse: bool
) -> None:
    """The line of each finding of *unaccepted*, and one for the number of
    those *counted*."""
    say = say_refused if refuse else say_written
    for item in unaccepted:
        if item.value not in counted:
            say(*_named(item), item.fingerprint)
    if counted:
        say_more_file_names(len(counted), refuse=refuse)


def _named(item: GraphFinding) -> tuple[str, str, str]:
    """What a line names *item*, a strong finding, by: its value, its element
    and its field, each only when masking leaves no credential in it
    (:func:`~pitloom.export._spdx3_credentials._unshown.shown_or_hidden`)."""
    shown = shown_address(item.shown)
    masked = shown if item.shown == item.value else shown_address(item.value)
    start = raw_start(item.value, masked)
    return (
        shown_or_hidden(shown, start, item.value),
        shown_or_hidden(item.element, start, item.value),
        shown_or_hidden(item.pointer, start, item.value),
    )


def _masked_in_records(stated: Stated, written: set[str]) -> list[GraphFinding]:
    """The credentials that masking the conflict records took out of the
    SBOM: those found before it, not among *written* nor a mask already. A
    text in which one of them is a word (a comment naming it) is no other
    credential: accepting the one accepts both."""
    hidden = [
        item
        for item in stated.records.before
        if not item.finding.weak
        and item.value not in written
        and not holds_masks_alone(item.value)
    ]
    values = {item.value for item in hidden}
    return [
        item
        for item in hidden
        if not values & set(url_words(item.value)) - {item.value}
    ]


def _say_records(graph: list[dict[str, Any]], stated: Stated, said: set[str]) -> None:
    """The line of each value of a conflict record masked, once per mask, but
    for one a line of its own names (*said*); of one no record holds, only when
    the SBOM had it; of one masked in its record alone, whether a string of
    *graph* states it as written."""
    records = stated.records
    own = records.own
    written = records.own_written(graph_strings(graph)) if own else set()
    masks = [*records.masks.items(), *records.whole.items()]
    told: dict[str, list[str]] = {}  # the texts of each mask
    for raw, mask in masks:
        if raw not in said and mask not in records.unmet:
            told.setdefault(mask, []).append(raw)
    # a text and the same with its last line break are one value
    told = {k: v for k, v in told.items() if k == k.strip() or k.strip() not in told}
    lines = {(address_shown(mask, *raws), False): None for mask, raws in told.items()}
    for raw, mask in own.items():
        if raw not in said:
            lines[address_shown(mask, raw), mask in written] = None
    for shown, as_written in lines:
        say_conflict_masked(shown, written=as_written)


def _masked(item: GraphFinding) -> bool:
    """Whether *item*, a weak finding, is a parameter of a weak name whose
    every such value is written masked (``***``): masking what was found
    changes nothing. An empty value, an encoded ``***`` or an ``ssh``
    account name is written as it is."""
    finding = item.finding
    return finding.kind == "weak" and finding.shown in (finding.view, item.value)


def _is_minted(item: GraphFinding) -> bool:
    """Whether *item*, a weak finding, is an id or a namespace made of a
    masked name, with no other value in it: the name's own line says it."""
    value = item.value
    return (
        item.finding.kind == "weak"
        and mask_unkept(value) == value != without_mint(value)
        and not find_url_credentials(strip_unkept(value), embedded=True)
    )


def _say_weak(
    text: str,
    as_written: set[str],
    said: set[str],
    *,
    cut: bool = False,
    hidden: bool = False,
) -> None:
    """The line of the weak value *text*, unless its address is in *said*:
    that it is stated as written when its address is in *as_written*, else
    masked. It names no element: one address says it once; with *cut*, a
    long one is cut, and *hidden*, it is not shown."""
    address = _address(text)
    say = say_weak if address in as_written else say_weak_masked
    shown = UNSHOWN if hidden else address_shown(text)
    line = f"{say.__name__} {shown}"  # two may be shown alike
    if said.isdisjoint((address, line)):
        say(UNSHOWN if hidden else text, cut=cut)
    said |= {address, line}


def _address(text: str) -> str:
    """The address the weak value *text* is said once by: as a
    line shows it (masked), its display escapes written back and without
    surrounding white space, so a locator (stripped, a bidi character
    percent-encoded) and the statement it was written from (padded, the
    character escaped) are one; of a text holding a URL
    (``datasets:https://...``), the URL's; of one with no scheme, with one."""
    shown = unescape_display_controls_any(shown_masked(text)).strip()
    url = URL_AS_PATH_RE.search(shown)
    return as_url(shown) if url is None else shown[url.start() :]


# pylint: disable-next=too-few-public-methods
class _Prefixes:
    """The texts of *texts* that another text starts with, found by one
    binary search in their sorted list and a walk up the ones that start
    each other: no pass over the list."""

    def __init__(self, texts: Iterable[str]) -> None:
        self._sorted = sorted(set(texts))
        self.longest = max(map(len, self._sorted), default=0)
        #: Of each text, the place of the longest other one that starts it.
        self._shorter: list[int] = []
        for at, text in enumerate(self._sorted):
            shorter = at - 1
            while shorter >= 0 and not text.startswith(self._sorted[shorter]):
                shorter = self._shorter[shorter]
            self._shorter.append(shorter)

    def of(self, text: str) -> Iterator[str]:
        """Each of the texts *text* starts with."""
        at = bisect_right(self._sorted, text) - 1
        while at >= 0:
            if text.startswith(self._sorted[at]):
                yield self._sorted[at]
            at = self._shorter[at]


def _addresses(masked: list[str]) -> dict[str, dict[str, str]]:
    """What stands before the first mask of each of the values *masked*,
    reversed, to what follows it, to the value."""
    addresses: dict[str, dict[str, str]] = {}
    for value in masked:
        for form in _forms(value):
            if form.masks:
                first = form.masks[0]
                rests = addresses.setdefault(form.text[:first][::-1], {})
                rests.setdefault(form.text[first:], value)
    return addresses


def _raw_written(graph: list[dict[str, Any]], masked: list[str]) -> set[str]:
    """The values of *masked* (each value masked) whose address some string
    of *graph* states with a value, or an empty one, where one of its masks
    stands. Each string and each value is read once
    (:func:`~pitloom.core.unkept_params.search_text`, as written and with
    display escapes written back). An address is what stands before a
    value's first mask and what follows it, so the first is looked up at
    each mask of a string (:class:`_Prefixes`, both reversed), then what
    follows. No string is read as a URL."""
    addresses = _addresses(masked)
    heads = _Prefixes(addresses)
    following = {head: _Prefixes(rests) for head, rests in addresses.items()}
    found: set[str] = set()
    strings = graph_strings(graph) if addresses else ()
    for text in (text for text in strings if "=" in text or "%" in text):
        for form in _forms(text):
            if form.valued:
                for head, rest in _stated_at(form, heads, following):
                    found.add(addresses[head][rest])
    return found


def _forms(text: str) -> list[SearchText]:
    """*text* to search, as written and with display escapes written back."""
    plain = unescape_display_controls_any(text)
    return [search_text(form) for form in dict.fromkeys((text, plain))]


def _stated_at(
    form: SearchText, heads: _Prefixes, following: dict[str, _Prefixes]
) -> Iterator[tuple[str, str]]:
    """The start (reversed) and the rest of each address *form* states with
    a value where one of its masks stands."""
    backwards = form.text[::-1]
    for mask in form.masks:
        start = len(backwards) - mask
        for head in heads.of(backwards[start : start + heads.longest]):
            rests = following[head]
            for rest in rests.of(form.text[mask : mask + rests.longest]):
                at = bisect_left(form.valued, mask)
                if at < len(form.valued) and form.valued[at] < mask + len(rest):
                    yield head, rest


def _document_name(graph: list[dict[str, Any]]) -> str:
    """The SBOM *graph* is, as a stale fingerprint's line names it: its
    ``SpdxDocument``'s id, masked; without one, its first element's."""
    document = next(
        (e for e in graph if isinstance(e, dict) and e.get("type") == "SpdxDocument"),
        graph[0] if graph and isinstance(graph[0], dict) else {},
    )
    return element_name(document)


def _warn_stale(
    policy: CredentialPolicy, findings: list[GraphFinding], document: str
) -> None:
    """Warn of each fingerprint *policy* accepts for this SBOM (not one it
    inherits) that is a prefix of no value's full fingerprint among
    *findings* (the values a run could need to accept); *document* names
    the SBOM."""
    digests = [full_fingerprint(item.value) for item in findings]
    for entry in sorted(policy.accepted):
        if not any(digest.startswith(entry) for digest in digests):
            say_stale_fingerprint(entry, document)
