# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The end of the file name Pitloom gives an SPDX 3 JSON-LD SBOM, for every
module that names or recognises one."""

from __future__ import annotations

from typing import Final

__all__ = ["SPDX3_JSONLD_EXTENSION"]

#: Pitloom's own convention: SPDX 3 asks for no extension.
SPDX3_JSONLD_EXTENSION: Final = ".spdx3.json"
