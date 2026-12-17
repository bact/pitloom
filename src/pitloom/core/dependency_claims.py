# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Claims shared by the writers of a dependency read from an installed
environment: a project's dependency (``installed metadata``) and a package
of ``loom env`` (``pipdeptree``).

See also: :mod:`pitloom.assemble.spdx3._dep_claims`,
:mod:`pitloom.extract.env`.
"""

from __future__ import annotations

from typing import Final

from pitloom.core import claim as cm
from pitloom.core.claim.derived_basis import derived_basis
from pitloom.core.claim.technique_names import TECHNIQUE_ENVIRONMENT_INSPECTION

__all__ = ["DEPENDENCY", "PRIMARY_PURPOSE", "environment_version_claim"]

#: The field of how a package came to be listed, on every element
#: (singular, ruled 2026-12-09; a reader's ``dependencies``).
DEPENDENCY: Final = "dependency"
#: The field of an element's ``software_primaryPurpose`` (ruled
#: 2026-12-09 for a bundled library).
PRIMARY_PURPOSE: Final = "primary_purpose"


def environment_version_claim(
    package: str, label: str, tool: str | None = None
) -> cm.Claim:
    """The claim that the version of *package* was read from the installed
    environment *label* names (``installed metadata``, ``pipdeptree``),
    by *tool* (``None``: none named): ``sbom-tool``, ``measured``,
    ``derived``, ``environment-inspection``."""
    return cm.Claim(
        field="version",
        source=cm.SourceRef(label=label, kind=cm.KIND_ENVIRONMENT),
        package=package,
        asserter=cm.SBOM_TOOL,
        method=cm.DERIVED,
        technique=TECHNIQUE_ENVIRONMENT_INSPECTION,
        tool=tool,
        # Which distribution is installed is Pitloom's own observation.
        basis=derived_basis((cm.MEASURED,)),
    )
