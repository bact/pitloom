# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The typed claims of a loom run's own entries: who called loom, and the
hyperparameters the caller gave.

Both name the calling script (kind ``caller``). That a function of it made
the call is Pitloom's own finding (``derived`` by ``caller-frame``,
``measured``), at that function. A hyperparameter is what the caller
states (``originator``, ``declared``), at its key, as a model reader's is;
the function is its note. The key is written as a value, not in the field
name alone, so the check of an SBOM's credentials reads it.
With no caller found there is no source to name, so no entry.

See also: :mod:`pitloom._loom_caller` (finds the caller on the stack) and
:mod:`pitloom._loom_dataset_keys` (the claims of a dataset's digest).
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from typing import Final

from pitloom.core import claim as cm
from pitloom.core import invocation
from pitloom.core.claim.technique_names import TECHNIQUE_CALLER_FRAME
from pitloom.core.legacy_entry import claim_entry
from pitloom.core.model_keys import HYPERPARAMETER_PREFIX

__all__ = [
    "CALLER_FIELD",
    "LoomCaller",
    "caller_claim",
    "caller_entries",
    "hyperparameter_claim",
    "hyperparameter_entries",
    "licence_claim",
]

#: The provenance field of an element's caller entry.
CALLER_FIELD: Final = "package"
#: The ``Tool`` of a caller entry.
LOOM_TOOL: Final = "pitloom.loom"
#: The argument of a loom call that gives a dataset's licence.
LICENSE_ARGUMENT: Final = "license_declared"


@dataclass(frozen=True)
class LoomCaller:
    """The code that made a loom call.

    Attributes:
        label: Its file as provenance names it
            (:func:`pitloom._loom_caller.cwd_relative_label`).
        function: The function the call is in (``<module>`` at module
            level).
    """

    label: str
    function: str

    def source(self, location: str) -> cm.SourceRef:
        """The source of a claim about this code, at *location* in it."""
        return cm.SourceRef(label=self.label, kind=cm.KIND_CALLER, location=location)


def caller_claim(caller: LoomCaller) -> cm.Claim:
    """The claim that *caller* declared the element."""
    return cm.Claim(
        field=CALLER_FIELD,
        source=caller.source(caller.function),
        asserter=cm.SBOM_TOOL,
        method=cm.DERIVED,
        technique=TECHNIQUE_CALLER_FRAME,
        tool=LOOM_TOOL,
        basis=cm.MEASURED,
    )


def hyperparameter_claim(key: str, caller: LoomCaller) -> cm.Claim:
    """The claim that *caller* gave the hyperparameter *key*."""
    return given_claim(f"{HYPERPARAMETER_PREFIX}.{key}", key, caller)


def given_claim(field: str, argument: str, caller: LoomCaller) -> cm.Claim:
    """The claim that *caller* gave the value of *field* as *argument*."""
    return cm.Claim(
        field=field,
        source=caller.source(argument),
        asserter=cm.ORIGINATOR,
        basis=cm.DECLARED,
        note=f"function {caller.function}",
    )


def caller_entries(caller: LoomCaller | None) -> dict[str, str]:
    """The entry of the element *caller* declared, by field; none with no
    caller found."""
    if caller is None:
        return {}
    return {CALLER_FIELD: claim_entry(caller_claim(caller))}


def hyperparameter_entries(
    keys: Iterable[str], caller: LoomCaller | None
) -> dict[str, str]:
    """The entry of each hyperparameter of *keys*, by field, in key order;
    none with no caller found."""
    if caller is None:
        return {}
    claims = [hyperparameter_claim(key, caller) for key in sorted(keys)]
    return {claim.field: claim_entry(claim) for claim in claims}


def licence_claim(caller: LoomCaller | None) -> cm.Claim | None:
    """The claim that the code that made the loom call gave a dataset's
    ``license_declared=``: *caller*, or, when that was not found, the script
    that called Pitloom, told from the package's own files by its folder, so
    a script named as a loom module (``loom.py``) is found; no function is
    named. ``None`` when only the interpreter's or the standard library's own
    code called (the import system, a thread's runner), or the interpreter
    hides its frames."""
    if caller is not None:
        return given_claim(cm.LICENSE_FIELD, LICENSE_ARGUMENT, caller)
    if not invocation.called_by_script():
        return None
    return invocation.caller_claim(
        cm.LICENSE_FIELD, asserter=cm.ORIGINATOR, argument=LICENSE_ARGUMENT
    )
