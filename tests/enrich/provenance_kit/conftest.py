# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The fake kit of these tests runs on Windows too
(:func:`tests._fake_kit.install_fake_launch`).

See also: :mod:`tests._fake_kit`.
"""

from __future__ import annotations

import pytest

from tests._fake_kit import install_fake_launch


@pytest.fixture(autouse=True)
def _fake_kit_launch(monkeypatch: pytest.MonkeyPatch) -> None:
    install_fake_launch(monkeypatch)
