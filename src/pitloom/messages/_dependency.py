# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A declared dependency Pitloom does not list, or lists with a doubt: one
that is not a valid declaration (``requirement-invalid``), a Poetry local
source (``requirement-unusable``), an extra gate needing several extras
together (``extra-gate-ambiguous``) or one Pitloom cannot isolate
(``extra-gate-unusable``) and a direct reference not looked up on PyPI
(``dependency-name-ambiguous``). The pins that give way are in
:mod:`pitloom.messages._dependency_pins`.

A skipped dependency is said by its cause (:data:`CAUSE_LINES`); the cause
picks the code and the line. A direct reference's URL is never printed:
its name only.

See also: :mod:`pitloom.messages._lock_say` and
:mod:`pitloom.messages._pin_say` (the helpers that say them),
:mod:`pitloom.messages.dependencies` (the public names),
:mod:`pitloom.core.requirements` (the expansion of extras).
"""

from __future__ import annotations

from collections.abc import Mapping
from types import MappingProxyType
from typing import Final

from pitloom.messages._dependency_pins import (
    DEPENDENCY_PIN_CONFLICT,
    DEPENDENCY_PIN_NOT_HERE,
    DEPENDENCY_PIN_NOT_LOCKED,
    DEPENDENCY_PIN_PLACEHOLDER,
)
from pitloom.messages._types import ASK_FIRST, Line, Message

_SINCE: Final = "0.25.0"
_SKIPPED: Final = "skipped"
#: Which runs read declared dependencies.
DECLARATION_SURFACES: Final = (
    "every run that reads a project's declared dependencies (loom project, "
    "loom generate, loom enrich --project-dir, the build hook, the library)"
)


def _dependency(text: str) -> Line:
    """A ``WARNING`` line naming the dependency and where it is declared,
    then *text*, then that it is skipped."""
    return Line(
        level="WARNING",
        template=f"dependency %(dependency)s (%(declared_in)s): {text}; {_SKIPPED}",
    )


def _extra_entry(text: str) -> Line:
    """A ``WARNING`` line naming the extra, its entry and where it is
    declared, then *text*, then that it is skipped."""
    return Line(
        level="WARNING",
        template="extra %(extra_name)s entry %(dependency)s (%(declared_in)s): "
        f"{text}; {_SKIPPED}",
    )


_NOT_PEP_508: Final = "not a PEP 508 requirement"
_MARKER: Final = "its marker does not parse: %(failure)s"

DEPENDENCY_NOT_PEP_508_LINE: Final = _dependency(_NOT_PEP_508)
#: A Poetry table poetry-core cannot convert.
DEPENDENCY_NOT_CONVERTIBLE_LINE: Final = _dependency(
    "not convertible to PEP 508: %(failure)s"
)
#: A Poetry dependency that is optional and in no extra.
DEPENDENCY_UNLISTED_OPTIONAL_LINE: Final = _dependency("optional and in no extra")
EXTRA_NOT_PEP_508_LINE: Final = _extra_entry(_NOT_PEP_508)
EXTRA_MARKER_LINE: Final = _extra_entry(_MARKER)


def _undeclared(subject: str, count: str, outcome: str) -> Line:
    """A ``WARNING`` line on a self-reference of *subject* naming *count*
    (``an extra``, ``extras``) the project does not declare."""
    return Line(
        level="WARNING",
        template=f"{subject} (%(declared_in)s): names {count} the project does "
        f"not declare: %(missing_extras)s; {outcome} skipped",
        since="0.26.0",
    )


_IN_EXTRA: Final = "extra %(extra_name)s entry %(dependency)s"
_IN_BASE: Final = "dependency %(dependency)s"
#: A self-reference in an extra naming one, or several, not declared.
EXTRA_UNDECLARED_EXTRA_LINE: Final = _undeclared(_IN_EXTRA, "an extra", "that extra")
EXTRA_UNDECLARED_EXTRAS_LINE: Final = _undeclared(_IN_EXTRA, "extras", "those extras")
#: The same, of a self-reference in the base dependency list.
DEPENDENCY_UNDECLARED_EXTRA_LINE: Final = _undeclared(
    _IN_BASE, "an extra", "that extra"
)
DEPENDENCY_UNDECLARED_EXTRAS_LINE: Final = _undeclared(
    _IN_BASE, "extras", "those extras"
)
#: One table of a Poetry dependency's list form that cannot be converted.
TABLE_NOT_CONVERTIBLE_LINE: Final = Line(
    level="WARNING",
    template="dependency %(dependency)s (%(declared_in)s): one of its tables is "
    "not convertible to PEP 508: %(failure)s; that table skipped",
    since="0.26.0",
)
#: A self-reference closing a cycle of extras.
EXTRA_CYCLE_LINE: Final = _extra_entry("closes a cycle of self-references")
#: A Poetry extra naming a dependency not declared.
EXTRA_UNDECLARED_DEPENDENCY_LINE: Final = _extra_entry(
    "not a declared Poetry dependency"
)
#: A dependency that is not PEP 508 but starts with a package name, met while
#: assembling the document.
REQUIRED_LINE: Final = Line(
    level="WARNING",
    template=f"dependency %(dependency)s: {_NOT_PEP_508}; recorded as required",
)
#: A dependency that is not PEP 508 and names no package (a bare URL), met
#: while assembling the document.
NAMELESS_LINE: Final = Line(
    level="WARNING",
    template=f"dependency %(dependency)s: {_NOT_PEP_508} and names no package; "
    "not in the SBOM",
    since="0.26.0",
)
#: A dependency whose version or marker holds a URL with a credential, met
#: while assembling the document.
WITH_CREDENTIAL_LINE: Final = Line(
    level="WARNING",
    template="dependency %(dependency)s: its version or marker holds a URL with a "
    "credential; recorded as required, by its name alone",
    since="0.26.0",
)
#: The same, its marker naming the extras it is for.
GATED_CREDENTIAL_LINE: Final = Line(
    level="WARNING",
    template="dependency %(dependency)s: its version or marker holds a URL with a "
    "credential; recorded by its name and the marker's extras alone",
    since="0.26.0",
)
#: A dependency that is not PEP 508, given a locked version.
LOCKED_UNCHECKED_LINE: Final = Line(
    level="WARNING",
    template=f"dependency %(dependency)s: {_NOT_PEP_508}; locked version "
    "%(version)s used unchecked",
)

REQUIREMENT_INVALID: Final = Message(
    code="requirement-invalid",
    condition="invalid",
    lines=(
        DEPENDENCY_NOT_PEP_508_LINE,
        DEPENDENCY_NOT_CONVERTIBLE_LINE,
        DEPENDENCY_UNLISTED_OPTIONAL_LINE,
        EXTRA_NOT_PEP_508_LINE,
        EXTRA_MARKER_LINE,
        EXTRA_UNDECLARED_EXTRA_LINE,
        EXTRA_UNDECLARED_EXTRAS_LINE,
        DEPENDENCY_UNDECLARED_EXTRA_LINE,
        DEPENDENCY_UNDECLARED_EXTRAS_LINE,
        TABLE_NOT_CONVERTIBLE_LINE,
        EXTRA_CYCLE_LINE,
        EXTRA_UNDECLARED_DEPENDENCY_LINE,
        REQUIRED_LINE,
        NAMELESS_LINE,
        WITH_CREDENTIAL_LINE,
        GATED_CREDENTIAL_LINE,
        LOCKED_UNCHECKED_LINE,
    ),
    summary="A declared dependency, or an entry of an extra, is not a valid "
    "declaration: not PEP 508, an extra's marker that does not parse, a "
    "Poetry table "
    "poetry-core cannot convert, a Poetry optional dependency in no extra "
    "or an extra naming one not declared, a self-reference to an extra the "
    "project does not declare (in an extra or in the base dependencies), "
    "or a self-reference closing a cycle of extras.",
    did=f"Said by {DECLARATION_SURFACES}, and by loom wheel and loom "
    "embed-wheel of the requirements in a wheel's METADATA. Left the entry out "
    "of the SBOM's dependencies (a cycle: dropped where it closes, the rest of "
    "the extras kept; a self-reference: only the extras not declared; a Poetry "
    "dependency's list form: only that table, the others recorded): the "
    "'skipped' lines, of a project's own files. One that "
    "is not PEP 508 in a wheel's or sdist's METADATA, or given by a library "
    "caller, is 'recorded as required' by the name it starts with, or, "
    "when it names no package, as written with no package URL, or left out "
    "when it looks like an address (a bare URL): nothing of its text is "
    "written. One whose version or marker holds a URL with a credential is "
    "recorded by its name alone, optional when its marker names an extra, "
    "else required. One a lock file pins is "
    "recorded at the locked version, unchecked against it. The SBOM is "
    "written.",
    effect="thinner",
    actor="user",
    advice="Tell the user which declaration is invalid and why, as the line "
    "says, and that it is not in the SBOM as declared. In their own project "
    "they fix the declaration in pyproject.toml, setup.cfg or setup.py (a "
    "build would refuse most of these too), and build a wheel or sdist "
    "again. In another project's wheel or sdist there is nothing for them to "
    "edit: they can report it to that project. Do not edit the project for "
    f"them; {ASK_FIRST}",
    since=_SINCE,
)

#: A Poetry dependency on a local path or file.
DEPENDENCY_LOCAL_SOURCE_LINE: Final = _dependency(
    "a local %(source_kind)s source, not portable"
)

#: One table of a Poetry dependency's list form on a local path or file.
TABLE_LOCAL_SOURCE_LINE: Final = Line(
    level="WARNING",
    template="dependency %(dependency)s (%(declared_in)s): one of its tables is "
    "a local %(source_kind)s source, not portable; that table skipped",
    since="0.26.0",
)

REQUIREMENT_UNUSABLE: Final = Message(
    code="requirement-unusable",
    condition="unusable",
    lines=(DEPENDENCY_LOCAL_SOURCE_LINE, TABLE_LOCAL_SOURCE_LINE),
    summary="A Poetry dependency comes from a local path or file: valid, "
    "but it names this machine's files, so it has no portable requirement "
    "to record.",
    did=f"Said by {DECLARATION_SURFACES}. Left the dependency out of the "
    "SBOM's dependencies; for one table of the list form, only that table "
    "(the others are recorded). The SBOM is written.",
    effect="thinner",
    actor="user",
    advice="Tell the user which dependency is not in the SBOM and why, as "
    "the line says. Nothing is wrong with the project; a dependency "
    "published to a registry, or declared by version, is recorded. Do not "
    f"edit the project for them; {ASK_FIRST}",
    since=_SINCE,
)

#: A requirement needing several extras together.
JOINED_LINE: Final = Line(
    level="WARNING",
    template="dependency %(dependency)s: needs extras %(extra_name)s together; "
    "recorded as optional for any of them",
)

EXTRA_GATE_AMBIGUOUS: Final = Message(
    code="extra-gate-ambiguous",
    condition="ambiguous",
    lines=(JOINED_LINE,),
    summary="A requirement declared in one extra carries an extra marker of "
    "its own, so it is installed only with several extras together. An SBOM "
    "relationship states one optional scope, not a set of extras that must "
    "all be asked for.",
    did="Recorded the dependency as optional, its comment naming every "
    "extra it needs. An entry listed alike under several extras, as under each "
    "that includes the one it is declared in, has one line that names them "
    "all, though one of those is enough with the entry's own. The SBOM is "
    "written.",
    effect="weaker",
    actor="none",
    advice="Nothing to do: the SBOM names the dependency as optional, with "
    "the extras it needs in its comment.",
    since=_SINCE,
)

#: A dependency whose extra marker cannot be isolated.
GATE_LINE: Final = Line(
    level="WARNING",
    template="PACKAGE=%(package)s: the extra marker of %(dependency)s cannot "
    "be isolated; recorded as required",
)
#: A self-reference whose extra marker cannot be isolated.
SELF_GATE_LINE: Final = Line(
    level="WARNING",
    template="PACKAGE=%(package)s: the extra marker of self-reference "
    "%(dependency)s cannot be isolated; the extras it requests recorded as "
    "required",
)

#: A dependency of an extra, another extra condition of whose marker cannot
#: be isolated.
PARTIAL_GATE_LINE: Final = Line(
    level="WARNING",
    template="PACKAGE=%(package)s: the extra marker of %(dependency)s cannot "
    "be isolated in full; read as optional for extras %(extra_name)s",
    since="0.26.0",
)

EXTRA_GATE_UNUSABLE: Final = Message(
    code="extra-gate-unusable",
    condition="unusable",
    lines=(GATE_LINE, SELF_GATE_LINE, PARTIAL_GATE_LINE),
    summary="A dependency's marker tests an extra in a way Pitloom cannot "
    "isolate from its other clauses (it reads the marker's text, never "
    'evaluates it): a test other than extra == "name", or one joined to a '
    "clause of another kind with 'or'. So Pitloom cannot tell which extra "
    "installs it, or, for an entry of an extra (the last line), which other "
    "condition it has.",
    did="Recorded the dependency (for a self-reference, the requirements of "
    "the extras it requests) as required, not optional. An entry of an extra "
    "keeps the gate of that extra: it is optional for the extras the last "
    "line names, its other extra condition ignored. An entry listed "
    "alike under several extras has one line that names them all. The SBOM is "
    "written.",
    effect="weaker",
    actor="user",
    advice="Tell the user which dependency is recorded as required though "
    "its marker names an extra, or as optional with a condition left out, as "
    'the line says. A test written extra == "name", alone or joined to '
    "the other clauses with 'and', is read in full. "
    f"Do not edit the project for them; {ASK_FIRST}",
    subject_key="PACKAGE",
    since=_SINCE,
)

#: A direct reference (``name @ URL``) assembled online.
DIRECT_REFERENCE_LINE: Final = Line(
    level="INFO",
    template="PACKAGE=%(package)s: a direct reference; not looked up on PyPI",
)

DEPENDENCY_NAME_AMBIGUOUS: Final = Message(
    code="dependency-name-ambiguous",
    condition="ambiguous",
    lines=(DIRECT_REFERENCE_LINE,),
    summary="A dependency is a direct reference (name @ URL): its name may "
    "not be the PyPI project of that name, so PyPI's record of the name may "
    "not describe it.",
    did="Did not look the dependency up on PyPI, so nothing PyPI states "
    "about the name is recorded for it. Said once per package and "
    "document, never offline. The SBOM is written.",
    effect="thinner",
    actor="none",
    advice="Nothing to do: the SBOM lists the dependency by name, without "
    "its URL, which stays in the project's declaration.",
    subject_key="PACKAGE",
    since=_SINCE,
)

#: The causes a skipped dependency or extra entry is said by: cause ->
#: (the line for a dependency, the line for an extra's entry), ``None``
#: where the cause does not apply. A line naming ``failure`` takes the
#: exception; ``source_kind``, the kind of local source.
CAUSE_LINES: Final[Mapping[str, tuple[Line | None, Line | None]]] = MappingProxyType(
    {
        "not-pep-508": (DEPENDENCY_NOT_PEP_508_LINE, EXTRA_NOT_PEP_508_LINE),
        "marker": (None, EXTRA_MARKER_LINE),
        "not-convertible": (DEPENDENCY_NOT_CONVERTIBLE_LINE, None),
        "table-not-convertible": (TABLE_NOT_CONVERTIBLE_LINE, None),
        "local-source": (DEPENDENCY_LOCAL_SOURCE_LINE, None),
        "table-local-source": (TABLE_LOCAL_SOURCE_LINE, None),
        "cycle": (None, EXTRA_CYCLE_LINE),
        "undeclared-dependency": (None, EXTRA_UNDECLARED_DEPENDENCY_LINE),
        "unlisted-optional": (DEPENDENCY_UNLISTED_OPTIONAL_LINE, None),
    }
)

ENTRIES: Final = (
    REQUIREMENT_INVALID,
    DEPENDENCY_PIN_CONFLICT,
    DEPENDENCY_PIN_PLACEHOLDER,
    DEPENDENCY_PIN_NOT_HERE,
    DEPENDENCY_PIN_NOT_LOCKED,
    REQUIREMENT_UNUSABLE,
    EXTRA_GATE_AMBIGUOUS,
    EXTRA_GATE_UNUSABLE,
    DEPENDENCY_NAME_AMBIGUOUS,
)
