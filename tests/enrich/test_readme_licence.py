# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What a local model card's ``license`` list leaves out is kept: the value
that names no licence, as a Hub card's is.

See also: :mod:`tests.extract.test_card_licence` (what a card states).
"""

from __future__ import annotations

from pathlib import Path

import pytest

from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.enrich.readme import ReadmeEnricher

pytestmark = pytest.mark.platform  # a card written and read


@pytest.mark.parametrize(
    ("stated", "licence", "raw", "note"),
    [
        ("[mit, other]", "mit", "other", "names no licence, left out: other"),
        ("[Unknown, mit]", "mit", "Unknown", "names no licence, left out: Unknown"),
        (
            "[other, mit, unknown, NOASSERTION]",
            "mit",
            "other, unknown, NOASSERTION",
            "names no licence, left out: other, unknown, NOASSERTION",
        ),
        ("other", "other", "other", None),
        ("mit", "mit", None, None),
    ],
)
def test_a_value_left_out_is_kept(
    tmp_path: Path, stated: str, licence: str, raw: str | None, note: str | None
) -> None:
    (tmp_path / "README.md").write_text(f"---\nlicense: {stated}\n---\n", "utf-8")
    model = AiModelMetadata(name="m")
    found = ReadmeEnricher().enrich(model, model_dir=tmp_path)
    assert model.license == licence
    assert model.extra_data.get("hf.license_raw") == raw
    # The value has no claim of its own: the name ledger leaves it out.
    assert not [name for name in model.provenance if "license_raw" in name]
    assert [one.claim.note for one in found.fields] == [note]
