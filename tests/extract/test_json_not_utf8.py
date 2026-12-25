# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A local JSON file in each encoding, for the two readers that parse one
whole: UTF-16 and UTF-32 are read, and bytes that are not UTF-8 are
``file-unreadable/not-utf8``. A text that claims UTF-16 and does not decode
as it stays ``json-malformed``, in the decoder's words.

See also: tests/assemble/test_sbom_not_utf8.py (an SBOM, which must be UTF-8).
"""

from __future__ import annotations

import json
import logging
import urllib.request
from pathlib import Path
from unittest import mock

import pytest

from pitloom.extract._extract_utils import fetch_json
from pitloom.extract._model_sidecars import read_sidecar
from pitloom.extract.dataset.croissant import read_croissant
from pitloom.messages import code_of
from tests._code_records import coded

pytestmark = pytest.mark.platform

_TEXT = json.dumps({"name": "d\u00e9mo", "model_type": "gpt2"}, ensure_ascii=False)
_NOT_UTF8 = "file-unreadable/not-utf8"

#: The bytes, and the code of the failure; ``None``: read.
_BYTES: dict[str, tuple[bytes, str | None]] = {
    **{
        encoding: (_TEXT.encode(encoding), None)
        for encoding in (
            *("utf-8", "utf-8-sig", "utf-16", "utf-16-le", "utf-16-be"),
            *("utf-32", "utf-32-le", "utf-32-be"),
        )
    },
    "latin-1": (_TEXT.encode("latin-1"), _NOT_UTF8),
    "utf-16-cut": (_TEXT.encode("utf-16")[:-1], "json-malformed"),
}


@pytest.mark.parametrize("kind", _BYTES)
def test_a_croissant_document_and_a_config_file_say_one_code(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, kind: str
) -> None:
    data, code = _BYTES[kind]
    path = tmp_path / "config.json"
    path.write_bytes(data)
    with caplog.at_level(logging.WARNING):
        read = read_sidecar(path, path.name, path.name)
    assert (read.facts is None) == (code is not None)
    assert [said for said, _ in coded(caplog)] == ([] if code is None else [code])
    if code is None:
        assert read_croissant(path).name == "d\u00e9mo"
        return
    with pytest.raises(ValueError) as caught:
        read_croissant(path)
    assert code_of(caught.value) == code
    assert str(caught.value).startswith(f"FILE={path}: ")
    assert ("not UTF-8" in str(caught.value)) == (code == _NOT_UTF8)


def test_a_servers_answer_is_not_a_file_to_save_as_utf8() -> None:
    """The advice of ``not-utf8`` is for a file the user holds."""
    answer = mock.MagicMock()
    answer.__enter__.return_value.read.return_value = _TEXT.encode("latin-1")
    with (
        mock.patch.object(urllib.request, "urlopen", return_value=answer),
        pytest.raises(ValueError) as caught,
    ):
        fetch_json("https://example.com/c.json", use="for the Croissant document")
    assert code_of(caught.value) == "json-malformed"
