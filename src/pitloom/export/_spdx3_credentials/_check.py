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

import re
from bisect import bisect_left, bisect_right
from typing import TYPE_CHECKING, Any, Final

from pitloom.core.claim.memory import forget_claim_strings
from pitloom.core.credential_policy import full_fingerprint
from pitloom.core.unkept_params import (
    SearchText,
    mask_unkept,
    search_text,
    shown_masked,
    strip_unkept,
    without_mint,
)
from pitloom.core.untrusted_text import unescape_display_controls_any
from pitloom.core.url_masking import (
    URL_AS_PATH_RE,
    find_url_credentials,
    holds_url_credentials,
)
from pitloom.export._spdx3_credentials._find import (
    GraphFinding,
    element_name,
    find_graph_credentials,
    graph_strings,
)
from pitloom.export._spdx3_credentials._mask import Stated
from pitloom.export._spdx3_credentials._statements import as_url
from pitloom.messages.url_credentials import (
    refused_error,
    say_accepted,
    say_conflict_masked,
    say_refused,
    say_stale_fingerprint,
    say_weak,
    say_weak_masked,
    say_written,
)

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator

    from pitloom.core.credential_policy import CredentialPolicy

__all__ = ["check_graph_credentials"]

#: A mask as Pitloom writes it: a whole user information, where one starts,
#: or the whole value of a parameter (its delimiters may be percent-encoded),
#: with the punctuation and white space (also display-escaped) that end the
#: value in text. A ``;`` ends the value of a parameter one opened; of another
#: it is a character. A name is read from a delimiter to the next, so the time
#: is linear.
_WRITTEN_MASK_RE: Final = re.compile(
    r"(?:\A|(?<=/)|(?<=%2[Ff])|(?<=:\\)|(?<=:\\\\))\*\*\*:\*\*\*@"
    r"|(?:(?P<semi>(?<=;)|(?<=%3[Bb]))|(?<=[?&#])|(?<=%3[Ff])|(?<=%2[36]))"
    r"(?P<name>(?:[^?&;#=%\s]|%(?!3[BbDdFf]|2[36]))+)(?:=|%3[Dd])\*\*\*"
    r"[:.,)\]'\"]*"
    r"(?:(?P<text>(?=\s|\\u(?:000[bc]|001[c-f]|0085|2028|2029)))"
    r"|(?=[&#]|%2[36]|\Z)|(?(semi)(?=;|%3[Bb])|(?!)))"
)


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
    per distinct value, in graph order, then the error. A value accepted by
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
        and (item.finding.weak or not _holds_masks_alone(item.value))
    ]
    hidden = _masked_in_records(stated, {item.value for item in findings})
    unaccepted: list[GraphFinding] = []
    masked = [i.value for i in findings if _masked(i)] + list(stated.masked)
    raw = _raw_written(graph, masked)
    # An address that one value writes as it is: said as written.
    as_written = {_address(value) for value in (*raw, *stated.as_written)}
    as_written |= {
        _address(i.shown) for i in findings if i.finding.weak and not _masked(i)
    }
    # A strong finding's own line says its value is written.
    weak_said = {_address(i.value) for i in findings if not i.finding.weak}
    if policy.refuse:
        unaccepted += [i for i in hidden if not policy.accepts_value(i.value)]
    for item in findings:
        if item.finding.weak:
            _say_weak(item.shown, as_written, weak_said)
        elif policy.accepts_value(item.value):
            say_accepted(item.shown, item.fingerprint)
        else:
            unaccepted.append(item)
    for text in (*stated.masked, *stated.as_written):
        _say_weak(text, as_written, weak_said, cut=True)
    _say_records(graph, stated, {i.value for i in (*findings, *unaccepted)})
    _warn_stale(policy, [*findings, *hidden], _document_name(graph))
    if not policy.refuse:
        for item in unaccepted:
            say_written(item.shown, item.element, item.pointer, item.fingerprint)
        return
    if unaccepted:
        for item in unaccepted:
            say_refused(item.shown, item.element, item.pointer, item.fingerprint)
        raise refused_error(len(unaccepted)) from None


def _holds_masks_alone(value: str) -> bool:
    """Whether each credential the detector finds in *value* is a mask
    Pitloom wrote (``***:***@``, ``token=***``), as in an SBOM merged again:
    none is left without them, the text after one that white space ends
    being no value. A credential the masker misses is still one, which a
    comparison of *value* with its mask would not show; so is one in the name
    of a parameter, which stays."""
    plain = _WRITTEN_MASK_RE.sub(
        lambda m: (m["name"] or "") + ("" if m["text"] is None else "&"), value
    )
    return plain != value and not holds_url_credentials(
        plain, account=True, embedded=True
    )


def _masked_in_records(stated: Stated, written: set[str]) -> list[GraphFinding]:
    """The credentials that masking the conflict records took out of the
    SBOM: those found before it, not among *written* nor a mask already."""
    return [
        item
        for item in stated.records.before
        if not item.finding.weak
        and item.value not in written
        and not _holds_masks_alone(item.value)
    ]


def _say_records(graph: list[dict[str, Any]], stated: Stated, said: set[str]) -> None:
    """The line of each value of a conflict record masked, once per mask, but
    for one a line of its own names (*said*); of one an earlier release's
    statement still holds, that it does; of one no record holds, only when
    the SBOM had it; of one masked in its record alone, whether a string of
    *graph* states it as written."""
    records = stated.records
    own = records.own
    written = records.own_written(graph_strings(graph)) if own else set()
    staying = records.staying()
    masks = [*records.masks.items(), *records.whole.items()]
    told = dict.fromkeys(mask for raw, mask in masks if raw not in said)
    told = {one: None for one in told if one not in records.unmet}
    # a text and the same with its last line break are one value
    told = {k: None for k in told if k == k.strip() or k.strip() not in told}
    for shown in told:
        say_conflict_masked(shown, kept=shown in staying)
    for shown in dict.fromkeys(own[raw] for raw in own if raw not in said):
        if shown in written or shown not in told:
            say_conflict_masked(shown, written=shown in written)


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
    text: str, as_written: set[str], said: set[str], *, cut: bool = False
) -> None:
    """The line of the weak value *text*, unless its address is in *said*:
    that it is stated as written when its address is in *as_written*, else
    masked. It names no element: one address says it once; with *cut*, a
    long one is cut."""
    address = _address(text)
    if address not in said:
        said.add(address)
        say = say_weak if address in as_written else say_weak_masked
        say(text, cut=cut)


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
