# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""fastText: a file name that is not UTF-8 reaches the native loader as the
file system's bytes, and a binding that refuses its argument is never
relayed (its text holds a memory address, different each run).

See also: test_fasttext_integration.py (the real fixtures) and
test_fasttext_mocked.py (the mocked binding).
"""

from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from pitloom.extract.ai_model.fasttext import read_fasttext
from tests.extract.ai_model.fasttext_builders import fasttext_file

pytestmark = pytest.mark.platform

_FIXTURE = (
    Path(__file__).parents[2]
    / "fixtures"
    / "aimodels"
    / "fasttext"
    / "sentimentdemo.bin"
)
#: Windows names are text, and macOS refuses a name that is not UTF-8.
_BYTES_NAMES = os.name == "posix" and sys.platform != "darwin"


@pytest.mark.skipif(not _BYTES_NAMES, reason="no file name that is not UTF-8")
def test_a_name_that_is_not_utf8_is_loaded(tmp_path: Path) -> None:
    pytest.importorskip("fasttext")
    name = os.fsdecode(b"surr\xff.bin")
    assert not name.isascii()  # a surrogate escape: the case under test
    model = tmp_path / name
    shutil.copyfile(_FIXTURE, model)
    meta = read_fasttext(model)
    assert meta.type_of_model == "supervised"


def test_an_argument_the_binding_refuses_is_not_relayed(tmp_path: Path) -> None:
    model = tmp_path / "model.bin"
    model.write_bytes(fasttext_file())
    binding = MagicMock()
    binding.load_model.side_effect = TypeError(
        "loadModel(): incompatible function arguments. Invoked with: "
        "<fasttext_pybind.fasttext object at 0x7f42b0421270>"
    )
    with patch.dict("sys.modules", {"fasttext": binding}):
        with pytest.raises(ValueError) as caught:
            read_fasttext(model)
    assert str(caught.value).endswith(
        ": the fastText binding cannot open this file name"
    )
    assert "0x" not in str(caught.value)
    binding.load_model.assert_called_once_with(os.fsencode(model))
