# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Drift guard: the type words Pitloom coins are the table of the user page
(``docs/ai-model-formats-fields.md``, "Type words Pitloom writes"), and
each is plain lower-case English (ruled 2026-12-09).

See also: test_onnx_type.py (the ONNX-ML table),
tests/test_docs_reading_back.py (another doc held to the code).
"""

from __future__ import annotations

import re

from pitloom.extract.ai_model.onnx_type import ONNX_ML_TYPES
from pitloom.extract.ai_model.type_words import COINED_TYPE_WORDS
from tests._docs_scan import REPO_ROOT

_DOC = REPO_ROOT / "docs" / "ai-model-formats-fields.md"
_HEADING = "## Type words Pitloom writes\n"
_ROW = re.compile(r"^\| `([^`]+)` \|", re.MULTILINE)


def _documented() -> list[str]:
    """The first column of the section's table, in page order."""
    text = _DOC.read_text(encoding="utf-8")
    start = text.index(_HEADING) + len(_HEADING)
    end = text.find("\n## ", start)
    return _ROW.findall(text[start : end if end != -1 else None])


def test_the_page_lists_every_coined_word_once() -> None:
    assert _documented() == list(COINED_TYPE_WORDS)


def test_each_coined_word_is_plain_lower_case_english() -> None:
    """Lower-case ASCII words, one space between them: no kebab-case."""
    for word in COINED_TYPE_WORDS:
        assert re.fullmatch(r"[a-z]+(?: [a-z]+)*", word), word


def test_every_onnx_ml_word_is_a_coined_word() -> None:
    assert set(ONNX_ML_TYPES.values()) <= set(COINED_TYPE_WORDS)
