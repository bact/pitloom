# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The CLI matrix's subcommands: each one and how a cell gives it a target.

See also: ``_matrix_plan.py`` (what each option of a subcommand is
exercised by), ``_matrix.py`` (runs the plan).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from _fixtures import Fixtures

Args = Callable[[Fixtures, Path], list[str]]


def fixed(*args: str) -> Args:
    return lambda _fx, _cell: list(args)


@dataclass(frozen=True)
class Command:
    """A (sub)command and how a matrix cell runs it.

    *artefact* is what a cell compares between variants: ``output`` (the
    ``-o`` file), ``wheel-sbom`` (the SBOM embedded in the target wheel),
    ``registry`` (``reg.json``) or ``stdout``.
    """

    name: str
    target: Args
    artefact: str
    network: bool = False
    # Without -o: False means the command must refuse (exit 1, ERROR:).
    default_output: bool = True


COMMANDS: list[Command] = [
    # generate's target-detection dispatch has no default file name.
    Command(
        "generate",
        lambda fx, c: [str(fx.stage("project", c))],
        "output",
        default_output=False,
    ),
    Command("project", lambda fx, c: [str(fx.stage("project", c))], "output"),
    # The wheel holds a GGUF, which a wheel scan lists without metadata unless
    # --trust-model-files.
    Command("wheel", lambda fx, c: [str(fx.stage("gated-wheel", c))], "output"),
    Command(
        "embed-wheel",
        lambda fx, c: [
            str(fx.stage("wheel", c)),
            "--project-dir",
            str(fx.stage("project", c)),
        ],
        "wheel-sbom",
    ),
    Command(
        "verify-wheel", lambda fx, c: [str(fx.stage("embedded-wheel", c))], "stdout"
    ),
    Command(
        "validate-wheel",
        lambda fx, c: [str(fx.stage("embedded-wheel", c))],
        "stdout",
        network=True,
    ),
    Command("model", lambda fx, c: [str(fx.stage("model", c))], "output"),
    Command(
        "enrich",
        lambda fx, c: [
            str(fx.stage("model", c)),
            "--project-dir",
            str(fx.stage("project", c)),
        ],
        "output",
    ),
    Command("env", fixed(), "output"),
    Command("merge", lambda fx, c: [str(fx.stage("fragments", c))], "output"),
    # Fetches the SPDX context from spdx.org.
    Command(
        "fragment validate",
        lambda fx, c: [str(fx.stage("sbom", c))],
        "stdout",
        network=True,
    ),
    Command(
        "fragment list",
        lambda fx, c: ["--project-dir", str(fx.stage("project", c))],
        "stdout",
    ),
    Command(
        "id generate",
        lambda fx, c: [
            str(fx.stage("project", c)),
            "--project-dir",
            str(c / "demo-project"),
            "-o",
            str(c / "reg.json"),
        ],
        "registry",
    ),
    Command(
        "id import",
        lambda fx, c: [str(fx.stage("sbom", c)), "-o", str(c / "reg.json")],
        "registry",
    ),
]
