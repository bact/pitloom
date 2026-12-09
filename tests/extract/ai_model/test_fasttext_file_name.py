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

from pitloom.extract.ai_model import fasttext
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


_MISMATCH = TypeError(
    "loadModel(): incompatible function arguments. Invoked with: "
    "<fasttext_pybind.fasttext object at 0x7f42b0421270>"
)


def _load_refused(model: Path) -> tuple[str, MagicMock]:
    model.write_bytes(fasttext_file())
    binding = MagicMock(spec=["load_model"])
    binding.load_model.side_effect = _MISMATCH
    with patch.dict("sys.modules", {"fasttext": binding}):
        with pytest.raises(ValueError) as caught:
            read_fasttext(model)
    return str(caught.value), binding


@pytest.mark.skipif(not _BYTES_NAMES, reason="no file name that is not UTF-8")
def test_a_bytes_name_the_binding_refuses_is_not_relayed(tmp_path: Path) -> None:
    model = tmp_path / os.fsdecode(b"surr\xff.bin")
    text, binding = _load_refused(model)
    assert text.endswith(": the fastText binding cannot open this file name")
    assert "0x" not in text
    binding.load_model.assert_called_once_with(os.fsencode(model))


def test_a_utf8_name_is_passed_as_text(tmp_path: Path) -> None:
    """Only a name a str cannot carry goes as bytes; any other failure of a
    text name is the binding's own, not blamed on the name."""
    model = tmp_path / "mod\u00e8le.bin"
    text, binding = _load_refused(model)
    binding.load_model.assert_called_once_with(str(model))
    assert "cannot open this file name" not in text


#: A name no str can carry as UTF-8 (a lone surrogate: the file system's
#: byte 0xFF on POSIX), never created on disk, so every OS runs these.
#: Written as the escape, never decoded at import: Windows decodes its file
#: names strictly and would refuse the byte.
_NOT_UTF8 = Path("d") / "surr\udcff.bin"


def test_a_name_that_is_not_utf8_goes_as_bytes_on_every_os() -> None:
    # pylint: disable-next=protected-access
    binding_name = fasttext._binding_name
    assert binding_name(_NOT_UTF8) == os.fsencode(_NOT_UTF8)
    assert binding_name(Path("d") / "m.bin") == str(Path("d") / "m.bin")


def test_a_bytes_name_refused_is_said_without_the_binding_text(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The layout check is faked (the name is never created): the bytes
    reach the binding, whose argument mismatch is not relayed."""
    monkeypatch.setattr(fasttext, "_check_layout", lambda _path: 12)
    binding = MagicMock(spec=["load_model"])
    binding.load_model.side_effect = _MISMATCH
    with patch.dict("sys.modules", {"fasttext": binding}):
        with pytest.raises(ValueError, match="cannot open this file name") as caught:
            # pylint: disable-next=protected-access
            fasttext._load_fasttext_model(_NOT_UTF8)
    assert "0x" not in str(caught.value)
    binding.load_model.assert_called_once_with(os.fsencode(_NOT_UTF8))
