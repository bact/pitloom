# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Read the scenarios of the message review and refuse a malformed one.

The format is ``format.yaml``, explained in
``working-docs/design/message-review.md``. What does not follow it stops the
review, as do a code the catalogue does not hold, a level the code's lines do
not have, a surface that is not run and an SBOM nothing is expected of: each
would else pass as "no difference".

See also: ``_mr_build.py`` (the inputs), ``_mr_check.py`` (the expectation).
"""

from __future__ import annotations

import functools
import re
import shlex
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml
from _mr_stand_in import FAULTS, FILES
from jsonschema import Draft202012Validator

from pitloom.messages import MESSAGES

__all__ = [
    "HERE",
    "SURFACES",
    "Scenario",
    "ScenarioError",
    "checked",
    "load",
    "read_yaml",
]

HERE = Path(__file__).resolve().parent
SURFACES = ("cli", "library", "hook", "action")
_FORMAT = HERE / "format.yaml"
#: The commands that write an SBOM about one package.
_ABOUT_A_PACKAGE = ("project", "wheel")


class ScenarioError(ValueError):
    """A scenario file does not follow the format."""


@dataclass
class Scenario:  # pylint: disable=too-many-instance-attributes
    """One scenario. The names are the keys of the format."""

    id: str
    problem: str
    docs: list[str]
    run: str
    on: list[str]
    kind: str = ""
    before: list[str] = field(default_factory=list)
    input: dict[str, Any] = field(default_factory=dict)
    library: dict[str, Any] = field(default_factory=dict)
    stand_in: dict[str, str] = field(default_factory=dict)
    network: str = ""
    hub_timeout: str = ""
    lines: list[dict[str, Any]] = field(default_factory=list)
    says: list[Any] = field(default_factory=list)
    relays: list[str] = field(default_factory=list)
    exit: int = 0
    sbom: bool | None = None
    counts: dict[str, int] = field(default_factory=dict)
    package: dict[str, Any] = field(default_factory=dict)
    packages: dict[str, dict[str, Any]] = field(default_factory=dict)
    conflict: list[dict[str, Any]] = field(default_factory=list)
    outcome: list[dict[str, Any]] = field(default_factory=list)
    holds: list[str] = field(default_factory=list)
    never: list[str] = field(default_factory=list)
    stdout: list[str] = field(default_factory=list)
    unchanged: list[str] = field(default_factory=list)
    embeds: bool | None = None
    relationships: dict[str, int] = field(default_factory=dict)
    repeat: bool = False
    secret: str = ""
    secret_in: list[str] = field(default_factory=list)
    unsettled: list[str] = field(default_factory=list)
    questions: list[dict[str, Any]] = field(default_factory=list)

    @property
    def words(self) -> list[str]:
        """The command, split."""
        return shlex.split(self.run)

    @property
    def is_fragment(self) -> bool:
        """Whether its SBOM is a bare fragment, whose records and
        relationships are about a package of another document."""
        return self.words[0] == "enrich"

    @property
    def writes_sbom(self) -> bool:
        """Whether an SBOM is expected."""
        return self.exit == 0 if self.sbom is None else self.sbom


class _Loader(yaml.SafeLoader):  # pylint: disable=too-many-ancestors
    """Reads ``on`` as the word it is: only ``true`` and ``false`` are
    booleans, as in YAML 1.2."""


_BOOL = "tag:yaml.org,2002:bool"
_Loader.yaml_implicit_resolvers = {
    first: [(tag, found) for tag, found in held if tag != _BOOL]
    for first, held in yaml.SafeLoader.yaml_implicit_resolvers.items()
}
_Loader.add_implicit_resolver(_BOOL, re.compile(r"^(?:true|false)$"), list("tf"))


def read_yaml(path: Path) -> Any:
    """The YAML document *path*."""
    return yaml.load(path.read_bytes(), Loader=_Loader)  # nosec B506


@functools.cache
def _checker(name: str) -> Draft202012Validator:
    """The validator of the entry *name* of ``format.yaml``."""
    return Draft202012Validator(
        {"$ref": f"#/$defs/{name}", "$defs": read_yaml(_FORMAT)["$defs"]}
    )


def checked(where: str, name: str, value: Any) -> Any:
    """*value*, once it follows the entry *name* of ``format.yaml``.

    Raises:
        ScenarioError: it does not; the text names each place.
    """
    said = [
        f"{one.json_path.removeprefix('$.')}: {one.message[:200]}"
        for one in _checker(name).iter_errors(value)
    ]
    if said:
        raise ScenarioError(f"{where}: {'; '.join(sorted(said))}")
    return value


def _check_lines(where: str, made: Scenario) -> None:
    for line in made.lines:
        if "code" in line:
            message = MESSAGES.get(line["code"])
            if message is None:
                raise ScenarioError(f"{where}: no such code: {line['code']}")
            if line["level"] not in {one.level for one in message.lines}:
                raise ScenarioError(
                    f"{where}: {line['code']} has no {line['level']} line"
                )
    for held in [*made.lines, *(one for one in made.says if isinstance(one, dict))]:
        extra = set(held.get("on", [])) - set(made.on)
        if extra:
            raise ScenarioError(f"{where}: on: {', '.join(sorted(extra))} is not run")


def _check_stand_in(where: str, given: dict[str, str]) -> None:
    state = given.get("validator", "offline-copy")
    fault, *hit = state.split()
    if state not in ("offline-copy", "no-network") and (
        fault not in FAULTS or not hit or set(hit) - set(FILES)
    ):
        raise ScenarioError(f"{where}: validator: {state}")


def _check_sbom(where: str, made: Scenario) -> None:
    """An SBOM is never written without an expectation of what it holds, and
    nothing is expected of one that is not written."""
    about = {
        "counts": made.counts,
        "package": made.package,
        "packages": made.packages,
        "conflict": made.conflict,
        "outcome": made.outcome,
        "holds": made.holds,
        "relationships": made.relationships,
        "repeat": made.repeat,
    }
    if not made.writes_sbom:
        held = [key for key, value in about.items() if value]
        if held:
            raise ScenarioError(f"{where}: no SBOM is made: {', '.join(held)}")
        if any("sbom" in one["given"] for one in made.questions):
            raise ScenarioError(f"{where}: a question is given an SBOM, none is made")
        return
    missing = [] if made.counts or made.words[0] == "enrich" else ["counts"]
    if made.words[0] in _ABOUT_A_PACKAGE:
        wanted = {"version", "declared", "concluded", "licence_from", "hashed"}
        missing += sorted(wanted - set(made.package))
    if missing:
        raise ScenarioError(f"{where}: an SBOM is made: {', '.join(missing)} missing")


def _scenario(kind: str, raw: Any) -> Scenario:
    where = f"{kind}: {raw.get('id', '?') if isinstance(raw, dict) else raw}"
    made = Scenario(kind=kind, **checked(where, "scenario", raw))
    _check_stand_in(where, made.stand_in)
    _check_lines(where, made)
    _check_sbom(where, made)
    if (made.embeds is None) == (made.words[0] == "embed-wheel"):
        raise ScenarioError(f"{where}: embeds is for embed-wheel, and stated there")
    if made.secret_in and not made.secret:
        raise ScenarioError(f"{where}: secret_in without a secret")
    if made.words[0] == "script" and made.on != ["library"]:
        raise ScenarioError(f"{where}: a script is run on library only")
    if "hook" in made.on and made.words != ["project", "demo"]:
        raise ScenarioError(f"{where}: hook runs 'project demo' only")
    if "action" in made.on and (made.words[0] != "project" or len(made.words) != 2):
        raise ScenarioError(f"{where}: action runs 'project <target>' only")
    return made


def load(folder: Path = HERE / "scenarios") -> list[Scenario]:
    """Every scenario of *folder*, in the order of the files.

    Raises:
        ScenarioError: a scenario does not follow the format.
    """
    made: list[Scenario] = []
    for path in sorted(folder.glob("*.yaml")):
        made += [_scenario(path.stem, raw) for raw in read_yaml(path) or []]
    names = [one.id for one in made]
    twice = sorted({name for name in names if names.count(name) > 1})
    if twice:
        raise ScenarioError(f"id(s) used twice: {', '.join(twice)}")
    return made
