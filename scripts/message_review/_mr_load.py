# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Read the scenarios of the message review and refuse a malformed one.

The format is in ``working-docs/design/message-review.md``. A key that is
misspelt, a code the catalogue does not hold or a level the code's lines do
not have stops the run: an expectation that can never be met would else read
as a finding.

See also: ``_mr_build.py`` (the inputs), ``_mr_check.py`` (the expectation).
"""

from __future__ import annotations

import re
import shlex
from dataclasses import dataclass, field, fields
from pathlib import Path
from typing import Any

import yaml
from _mr_stand_in import FAULTS, FILES

from pitloom.messages import MESSAGES

__all__ = ["HERE", "SURFACES", "Scenario", "ScenarioError", "load", "read_yaml"]

HERE = Path(__file__).resolve().parent
SURFACES = ("cli", "library", "hook", "action")
_REQUIRED = ("id", "problem", "docs", "run", "on")
_LINE_KEYS = {"code", "level", "has", "times", "optional", "any_code", "on"}
_STAND_INS = {"missing", "broken", "validator", "environment", "unreadable"}
_INPUT_KEYS = {
    "demo",
    "files",
    "files_hex",
    "copies",
    "joined",
    "cut",
    "lfs",
    "links",
    "wheels",
    "sdist",
    "fragments",
    "root_fragment",
    "root_licence",
    "safetensors",
    "gguf",
    "sboms",
}
_QUESTION_KEYS = {"ask", "given", "grade"}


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
    input: dict[str, Any] = field(default_factory=dict)
    library: dict[str, Any] = field(default_factory=dict)
    stand_in: dict[str, str] = field(default_factory=dict)
    network: str = ""
    hub_timeout: str = ""
    lines: list[dict[str, Any]] = field(default_factory=list)
    relays: bool = False
    exit: int = 0
    sbom: bool | None = None
    package: dict[str, Any] = field(default_factory=dict)
    packages: dict[str, dict[str, Any]] = field(default_factory=dict)
    models: int | None = None
    conflict: list[dict[str, Any]] = field(default_factory=list)
    outcome: list[dict[str, Any]] = field(default_factory=list)
    holds: list[str] = field(default_factory=list)
    never: list[str] = field(default_factory=list)
    stdout: list[str] = field(default_factory=list)
    unchanged: list[str] = field(default_factory=list)
    embeds: bool | None = None
    needs: str = ""
    secret: str = ""
    secret_in_sbom: bool = True
    unsettled: list[str] = field(default_factory=list)
    questions: list[dict[str, Any]] = field(default_factory=list)

    @property
    def words(self) -> list[str]:
        """The command, split."""
        return shlex.split(self.run)

    @property
    def waits(self) -> bool:
        """Whether the catalogue does not have the code it is about yet."""
        return bool(self.needs) and self.needs not in MESSAGES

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


def _unknown(where: str, given: Any, known: set[str]) -> None:
    extra = sorted(set(given) - known)
    if extra:
        raise ScenarioError(f"{where}: unknown key(s) {', '.join(extra)}")


def _check_line(where: str, line: dict[str, Any]) -> None:
    _unknown(where, line, _LINE_KEYS)
    if line.get("any_code"):
        return
    message = MESSAGES.get(line.get("code", ""))
    if message is None:
        raise ScenarioError(f"{where}: no such code: {line.get('code')}")
    if line.get("level") not in {one.level for one in message.lines}:
        raise ScenarioError(f"{where}: {line['code']} has no {line.get('level')} line")


def _check_stand_in(where: str, given: dict[str, str]) -> None:
    _unknown(where, given, _STAND_INS)
    state = given.get("validator", "offline-copy")
    fault, *hit = state.split()
    if state not in ("offline-copy", "no-network") and (
        fault not in FAULTS or not hit or set(hit) - set(FILES)
    ):
        raise ScenarioError(f"{where}: validator: {state}")


def _scenario(kind: str, raw: dict[str, Any]) -> Scenario:
    where = f"{kind}: {raw.get('id', '?')}"
    _unknown(where, raw, {one.name for one in fields(Scenario)} - {"kind"})
    missing = [key for key in _REQUIRED if not raw.get(key)]
    if missing:
        raise ScenarioError(f"{where}: {', '.join(missing)} missing")
    made = Scenario(kind=kind, **raw)
    _unknown(f"{where}: on", made.on, set(SURFACES))
    _unknown(f"{where}: input", made.input, _INPUT_KEYS)
    _check_stand_in(where, made.stand_in)
    for line in made.lines:
        if not made.waits:
            _check_line(where, line)
    for question in made.questions:
        _unknown(f"{where}: questions", question, _QUESTION_KEYS)
        _unknown(f"{where}: given", question["given"], {"sbom", "lines"})
        if "sbom" in question["given"] and not made.writes_sbom:
            raise ScenarioError(f"{where}: a question is given an SBOM, none is made")
    if any(name in ("hook", "action") for name in made.on):
        if made.words != ["project", "demo"]:
            raise ScenarioError(f"{where}: hook and action run 'project demo' only")
    return made


def load(folder: Path = HERE / "scenarios") -> list[Scenario]:
    """Every scenario of *folder*, in the order of the files.

    Raises:
        ScenarioError: a scenario does not follow the format.
    """
    made: list[Scenario] = []
    for path in sorted(folder.glob("*.yaml")):
        made += [_scenario(path.stem, raw) for raw in read_yaml(path)]
    names = [one.id for one in made]
    twice = sorted({name for name in names if names.count(name) > 1})
    if twice:
        raise ScenarioError(f"id(s) used twice: {', '.join(twice)}")
    return made
