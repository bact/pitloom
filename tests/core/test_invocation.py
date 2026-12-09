# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A value taken from how Pitloom was started is an ordinary claim of the
SBOM's author (owner, 2026-12-09, "D"): on the command line its source is
``command line``, kind ``config``, at the argument's name; called as a
library, the caller's script, kind ``caller``.

See also: tests/extract/remote/test_hub_route_sbom.py (each surface of the
Hub route).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

from pathlib import Path

import pytest

from pitloom._loom_caller import cwd_relative_label
from pitloom.core import claim as cm
from pitloom.core.internal_error import InternalError
from pitloom.core.invocation import (
    COMMAND_LINE,
    TARGET_ARGUMENT,
    caller_file,
    invocation_claim,
)
from pitloom.messages import SURFACE_CLI, SURFACE_HOOK, advice_surface


def test_on_the_command_line_the_argument_is_the_source() -> None:
    with advice_surface(SURFACE_CLI):
        claim = invocation_claim("name", TARGET_ARGUMENT)
    assert claim.source == cm.SourceRef(
        label=COMMAND_LINE, kind=cm.KIND_CONFIG, location="target"
    )
    assert (claim.asserter, claim.basis) == (cm.SBOM_AUTHOR, cm.DECLARED)
    assert not cm.claim_problems(claim)


@pytest.mark.parametrize("surface", [None, SURFACE_HOOK], ids=["library", "hook"])
def test_a_library_call_names_its_caller(surface: str | None) -> None:
    """The calling script, from the current directory, as the loom library
    names its caller; no location."""
    if surface is None:
        claim = invocation_claim("name", TARGET_ARGUMENT)
    else:
        with advice_surface(surface):
            claim = invocation_claim("name", TARGET_ARGUMENT)
    assert claim.source == cm.SourceRef(
        label=cwd_relative_label(__file__), kind=cm.KIND_CALLER
    )
    assert claim.asserter == cm.SBOM_AUTHOR
    assert not cm.claim_problems(claim)


def test_the_caller_is_the_first_frame_outside_the_package() -> None:
    assert Path(caller_file()) == Path(__file__)


def test_no_frame_outside_the_package_is_a_programming_error() -> None:
    with pytest.raises(InternalError):
        caller_file(Path(Path(__file__).anchor))
