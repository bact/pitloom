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
from typing import TYPE_CHECKING, Any, Final

from pitloom.core.credential_policy import full_fingerprint
from pitloom.core.untrusted_text import unescape_display_controls_any
from pitloom.core.url_masking import masked_given_path
from pitloom.export._spdx3_credentials._find import (
    GraphFinding,
    element_name,
    find_graph_credentials,
    graph_strings,
)
from pitloom.messages.url_credentials import (
    refused_error,
    say_accepted,
    say_refused,
    say_stale_fingerprint,
    say_weak,
    say_weak_masked,
    say_written,
)

if TYPE_CHECKING:
    from pitloom.core.credential_policy import CredentialPolicy

__all__ = ["check_graph_credentials"]

#: Where a masked value starts: the ``=`` of its parameter and the mask.
_MASK: Final = "=***"
#: The mask a value is written as.
_MASKED: Final = "***"
#: What ends a value where a mask stands: a delimiter or white space.
_VALUE_END_RE: Final = re.compile(r"[&;#\s]")


def check_graph_credentials(
    graph: list[dict[str, Any]], policy: CredentialPolicy, *, every_string: bool = False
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
    parameter's value is ``***`` in what is written (a base model's
    locator) and no string of *graph*, prose and statement text included,
    states that address with a value there (:func:`_raw_written`), nor
    does a value shown alike. An accepted fingerprint that matches no value
    found is warned of too. *graph* is never changed.

    *every_string* is for an SBOM Pitloom did not write and states as
    written (``embed-wheel --sbom``): its keys need not be the compact names
    of :data:`URL_FIELDS` (an expanded IRI, a prefixed key, a value object,
    an ``@context``), so every string in it is read too, as a whole URL
    value: a string that is not a URL holds no finding.

    Raises:
        pitloom.messages.CodedValueError: ``credentials-unsafe/refused``, in
            the ``refuse`` mode only; its text and ``args`` name no URL, and
            it has no context.
    """
    findings = find_graph_credentials(graph, every_string=every_string)
    unaccepted: list[GraphFinding] = []
    weak_said: set[str] = set()
    raw = _raw_written(graph, [i for i in findings if _masked(i)])
    # An address that one value writes as it is: said as written.
    as_written = {
        _address(item)
        for item in findings
        if item.finding.weak and (not _masked(item) or item.value in raw)
    }
    for item in findings:
        if item.finding.weak:
            # Its line names no element: one address says it once.
            shown = _address(item)
            if shown not in weak_said:
                weak_said.add(shown)
                if shown in as_written:
                    say_weak(item.shown)
                else:
                    say_weak_masked(item.shown)
        elif policy.accepts_value(item.value):
            say_accepted(item.shown, item.fingerprint)
        else:
            unaccepted.append(item)
    _warn_stale(policy, findings, _document_name(graph))
    if not policy.refuse:
        for item in unaccepted:
            say_written(item.shown, item.element, item.pointer, item.fingerprint)
        return
    if unaccepted:
        for item in unaccepted:
            say_refused(item.shown, item.element, item.pointer, item.fingerprint)
        raise refused_error(len(unaccepted)) from None


def _masked(item: GraphFinding) -> bool:
    """Whether *item*, a weak finding, is a parameter of a weak name whose
    every such value is written masked (``***``): masking what was found
    changes nothing. An empty value, an encoded ``***`` or an ``ssh``
    account name is written as it is."""
    finding = item.finding
    return finding.kind == "weak" and finding.view == finding.shown


def _address(item: GraphFinding) -> str:
    """The address a weak finding *item* is said once by: its text as a
    line shows it (masked), its display escapes written back and without
    surrounding white space, so a locator (stripped, a bidi character
    percent-encoded) and the statement it was written from (padded, the
    character escaped) are one."""
    return unescape_display_controls_any(masked_given_path(item.shown)).strip()


def _raw_written(graph: list[dict[str, Any]], masked: list[GraphFinding]) -> set[str]:
    """The values of *masked* (weak findings, each value masked:
    :func:`_masked`) whose address some string of *graph* states with a
    value: a plain search, as literal text, for the value up to its first
    masked ``=`` (as written, and with display escapes written back), each
    hit read on by :func:`_holds_value`. No string is read as a URL."""
    found: set[str] = set()
    if not masked:
        return found
    texts = [
        form
        for text in graph_strings(graph)
        if "=" in text
        for form in dict.fromkeys((text, unescape_display_controls_any(text)))
    ]
    for item in masked:
        for form in dict.fromkeys(
            (item.value, unescape_display_controls_any(item.value))
        ):
            cut = form.find(_MASK) + 1
            head, rest = form[:cut], form[cut:].split(_MASKED)
            if any(_holds_value(text, head, rest) for text in texts):
                found.add(item.value)
                break
    return found


def _holds_value(text: str, head: str, rest: list[str]) -> bool:
    """Whether *text* states, after *head*, the address of a masked value
    with a value where it masks one: *rest* is what follows *head* split at
    each mask (``***&id=1`` is ``["", "&id=1"]``). Each mask's place holds
    a mask (another locator's, or prose quoting one: no value) or a value
    (to the next ``&``, ``;``, ``#`` or white space, empty too), and what
    follows must be the address's next text, else it is another address
    (``&id=2``, punctuation after a quoted mask)."""
    at = text.find(head)
    while at != -1:
        pos = at + len(head)
        valued = False
        for part in rest[1:]:
            if text.startswith(_MASKED, pos):
                pos += len(_MASKED)
            else:
                valued = True
                end = _VALUE_END_RE.search(text, pos)
                pos = len(text) if end is None else end.start()
            if not text.startswith(part, pos):
                break
            pos += len(part)
        else:
            if valued:
                return True
        at = text.find(head, at + 1)
    return False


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
