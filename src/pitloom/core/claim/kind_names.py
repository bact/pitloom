# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The source kind of a file beside a model (provisional; written by
:mod:`pitloom.extract._model_sidecars`), from the one vocabulary
(:mod:`pitloom.core.claim._vocab`), for a caller outside
:mod:`pitloom.core.claim` (the package's ``__init__`` is at its size
limit).

See also: :mod:`pitloom.core.claim` (the other source kinds).
"""

from __future__ import annotations

from pitloom.core.claim._vocab import KIND_COMPANION_FILE

__all__ = ["KIND_COMPANION_FILE"]
