# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What the installed PyYAML does with a base-60 integer of thousands of
places: PyYAML 6.0.5 refuses one over 1,000 places, an earlier release
loads it. A test of a card that holds one expects what the loader does.
"""

from __future__ import annotations

import yaml

#: A front matter value of 3,000 base-60 places.
HUGE_BASE_60 = ":".join(["1"] * 3000)


def _loads(text: str) -> bool:
    try:
        yaml.safe_load(text)
    except yaml.YAMLError:
        return False
    return True


#: Whether the installed PyYAML loads :data:`HUGE_BASE_60`.
YAML_LOADS_HUGE_BASE_60 = _loads(f"v: {HUGE_BASE_60}\n")
