# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What the claim model remembers of the strings it read, and how to let go of it.

See also: :mod:`pitloom.core.claim._string` (the memory and its bounds).
"""

from pitloom.core.claim._string import forget_claim_strings

__all__ = ["forget_claim_strings"]
