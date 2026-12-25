# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The bounded read of one Hugging Face file beside a local model: what is
kept of it, its record as a file of the model, and what is said and recorded
when it gives nothing (absent, empty, malformed, over a limit, unreadable,
a Git LFS pointer, a link out of a clone).

See also: tests/extract/model_sidecars/test_model_sidecar_facts.py (the
facts and their claims) and test_model_sidecar_surfaces.py (each surface).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import hashlib
import json
import logging
import os
import tracemalloc
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from pitloom.core import claim as cm
from pitloom.core.clone_mark import reading_remote_clone
from pitloom.core.file_hash import HexDigests
from pitloom.core.lfs_pointer import parse_lfs_pointer
from pitloom.core.model_member import LINK_OUT_OF_FOLDER
from pitloom.extract import _model_sidecars
from pitloom.extract._beside import open_regular
from pitloom.extract._model_directory_walk import LFS_POINTER, UNREADABLE, ListedFile
from pitloom.extract._model_sidecar_folder import SidecarFolder, sidecar_folder
from pitloom.extract._model_sidecars import (
    LIMITS,
    PARSED_FILES,
    SIDECAR_FILES,
    JsonObject,
    Limits,
    Problem,
    SidecarCache,
    read_sidecar,
)
from pitloom.extract.ai_model import hf_tokenizer
from pitloom.extract.ai_model.hf_config import ConfigFields, Stated, config_fields
from pitloom.logging_config import CODE_ATTR
from pitloom.messages.files import Cap
from tests._lfs import lfs_pointer_bytes
from tests._symlink import CAN_SYMLINK

pytestmark = pytest.mark.platform

_CONFIG = b'{"model_type": "gpt2"}'
_GPT2 = config_fields({"model_type": "gpt2"}, None, None)
_MALFORMED = Problem(cm.OUTCOME_FAILED, "source-malformed")
_OVER = "over-cap/reader-model-limit"


def _said(caplog: pytest.LogCaptureFixture) -> list[tuple[str, str]]:
    """Each coded line of the capture: its level and code."""
    return [
        (r.levelname, getattr(r, CODE_ATTR))
        for r in caplog.records
        if getattr(r, CODE_ATTR, None)
    ]


def _read(path: Path, known: HexDigests | None = None) -> _model_sidecars.SidecarRead:
    return read_sidecar(path, path.name, f"shown/{path.name}", known=known)


def _small_limits(
    monkeypatch: pytest.MonkeyPatch, size: int = 64, containers: int = 4
) -> None:
    """Limits a few bytes reach, on every parsed file, whose object is
    kept as it is so a test sees what was parsed."""
    limits = {
        name: Limits(
            Cap(size, "byte", "small"),
            use,
            parse and JsonObject(Cap(containers, "item", "nested"), dict),
        )
        for name, (_, use, parse) in LIMITS.items()
    }
    monkeypatch.setattr(_model_sidecars, "LIMITS", limits)


def test_the_parsed_files_are_among_those_looked_for_each_once() -> None:
    assert set(PARSED_FILES) < set(SIDECAR_FILES)
    assert list(SIDECAR_FILES) == sorted(set(SIDECAR_FILES))


@pytest.mark.parametrize("bom", [b"", b"\xef\xbb\xbf"], ids=["plain", "bom"])
def test_a_file_gives_its_facts_and_its_digests(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, bom: bytes
) -> None:
    path = tmp_path / "config.json"
    path.write_bytes(bom + _CONFIG)
    with caplog.at_level(logging.DEBUG, logger="pitloom"):
        read = _read(path)
    assert read.facts == _GPT2 and read.problem is None
    assert read.listed is not None
    assert read.listed.sha256 == hashlib.sha256(bom + _CONFIG).hexdigest()
    assert read.listed.sha512 == hashlib.sha512(bom + _CONFIG).hexdigest()
    assert (read.listed.name, read.listed.size) == ("config.json", len(bom + _CONFIG))
    assert not _said(caplog)


def test_the_digests_a_caller_holds_are_taken_and_nothing_is_hashed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(_model_sidecars, "DigestHasher", None)  # a call would raise
    known = HexDigests("1" * 64, "2" * 128)
    for name in ("config.json", "vocab.json"):
        (tmp_path / name).write_bytes(_CONFIG)
        read = _read(tmp_path / name, known=known)
        assert read.listed is not None
        assert (read.listed.sha256, read.listed.sha512) == ("1" * 64, "2" * 128)
    assert read.facts is None and _read(tmp_path / "config.json", known).facts == _GPT2
    # a producer that holds no SHA-512 holds no record: measured here
    monkeypatch.undo()
    half = _read(tmp_path / "vocab.json", HexDigests("1" * 64, None)).listed
    assert half is not None and half.sha512 == hashlib.sha512(_CONFIG).hexdigest()
    assert half.sha256 == hashlib.sha256(_CONFIG).hexdigest()


def test_what_is_kept_of_each_file_is_its_facts_never_its_object() -> None:
    folder = Path(__file__).parents[2] / "fixtures" / "aimodels" / "hf-folder"
    kept = {name: read_sidecar(folder / name, name, name).facts for name in LIMITS}
    assert kept.pop("tokenizer.json") == 14  # the count, not the vocabulary
    assert all(isinstance(fields, ConfigFields) for fields in kept.values())
    config = kept["config.json"]
    assert isinstance(config, ConfigFields)
    assert config == _GPT2._replace(
        architecture=Stated("GPT2LMHeadModel", "config.json", "/architectures/0"),
        hyperparameters=config.hyperparameters,
    )
    assert set(kept) | {"tokenizer.json"} == set(PARSED_FILES)


@pytest.mark.parametrize(
    ("name", "content", "detail"),
    [
        ("tokenizer.json", b"", "not valid JSON for the tokenizer; no JSON value"),
        ("tokenizer.json", b"{", "not valid JSON for the tokenizer; it ends inside"),
        ("config.json", b"{", "not valid JSON for the model config; Expecting"),
        (
            "tokenizer.json",
            b'{"a": "\xff"}',
            "could not read for the tokenizer; not UTF-8: invalid start byte",
        ),
        (
            "tokenizer.json",
            b"\xff\xfe{\x00}\x00",
            "could not read for the tokenizer; not UTF-8: encoded as utf-16",
        ),
        (
            "config.json",
            b'{"a": ' + b"9" * 5000 + b"}",
            "not valid JSON for the model config; an integer of too many digits",
        ),
        (
            "tokenizer.json",
            b"[" * 50_000,
            "not valid JSON for the tokenizer; arrays and objects nested too deeply",
        ),
        ("tokenizer.json", b"[1]", "not a JSON object for the tokenizer"),
        ("config.json", b"[1]", "not a JSON object for the model config"),
        ("tokenizer.json", b'"text"', "not a JSON object"),
        ("tokenizer.json", b"null", "not a JSON object"),
    ],
    ids=[
        "empty",
        "cut",
        "config-cut",
        "not-utf-8",
        "utf-16",
        "huge-integer",
        "deep-tokenizer",
        "array",
        "config-array",
        "string",
        "null",
    ],
)
def test_a_file_that_is_no_json_object_fails_with_a_warning_at_each_read(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    name: str,
    content: bytes,
    detail: str,
) -> None:
    path = tmp_path / name
    path.write_bytes(content)
    with caplog.at_level(logging.INFO, logger="pitloom"):
        read = _read(path)
        again = _read(path)
    assert read.facts is None and read.problem == _MALFORMED == again.problem
    # still a file of the model, with the digest of what is there
    assert read.listed is not None
    assert read.listed.sha256 == hashlib.sha256(content).hexdigest()
    # each read says it: a second run in one process is not silent
    not_utf8 = "; not UTF-8: " in detail
    code = "file-unreadable/not-utf8" if not_utf8 else "json-malformed"
    assert _said(caplog) == [("WARNING", code)] * 2
    line = caplog.records[0].getMessage()
    assert line == caplog.records[1].getMessage()
    assert line.startswith(f"FILE=shown/{name}: {detail}")
    assert str(tmp_path) not in line
    # the interpreter's own advice is never the line's text
    assert "recursion" not in line and "sys." not in line


def test_a_config_too_deep_for_the_parser_is_said_in_our_words(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """Whether ``[`` * 50,000 hits the limit varies by interpreter."""

    def deep(_raw: bytes) -> None:
        raise RecursionError("maximum recursion depth exceeded")

    fake = SimpleNamespace(loads=deep, JSONDecodeError=json.JSONDecodeError)
    monkeypatch.setattr(_model_sidecars, "json", fake)
    (tmp_path / "config.json").write_bytes(b"{}")
    with caplog.at_level(logging.INFO, logger="pitloom"):
        assert _read(tmp_path / "config.json").problem == _MALFORMED
    assert caplog.records[0].getMessage().endswith("objects nested too deeply")


def test_a_file_at_a_limit_is_read_and_one_over_it_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    _small_limits(monkeypatch)
    at = tmp_path / "at" / "config.json"
    over = tmp_path / "over" / "config.json"
    nested = tmp_path / "nested" / "config.json"
    far = tmp_path / "far" / "config.json"
    for path in (at, over, nested, far):
        path.parent.mkdir()
    far.write_bytes(b'{"a": "' + b"x" * 500 + b'"}')
    at.write_bytes(b'{"a": "' + b"x" * 55 + b'"}')
    over.write_bytes(b'{"a": "' + b"x" * 56 + b'"}')
    nested.write_bytes(b'{"a": [[[[]]]]}')  # five arrays and objects
    assert len(at.read_bytes()) == 64 and len(over.read_bytes()) == 65
    with caplog.at_level(logging.INFO, logger="pitloom"):
        assert _read(at).facts == {"a": "x" * 55}
        assert not _said(caplog)
        big, deep = _read(over), _read(nested)
    reason = "over-reader-model-limit"
    assert big.problem == Problem(cm.OUTCOME_REFUSED, reason, "small, byte limit 64")
    assert deep.problem == Problem(cm.OUTCOME_REFUSED, reason, "nested, item limit 4")
    assert big.facts is None and deep.facts is None
    # the limit bounds what is parsed, never what is hashed: the whole file
    for read, path in ((big, over), (_read(far), far)):
        assert read.listed is not None and read.problem is not None
        assert read.listed.sha256 == hashlib.sha256(path.read_bytes()).hexdigest()
    assert _said(caplog) == [("WARNING", _OVER)] * 3
    _read(over)  # and at each read
    assert _said(caplog) == [("WARNING", _OVER)] * 4
    lines = [r.getMessage() for r in caplog.records]
    assert lines[0].endswith("larger than the 64-byte small cap; no fact read from it")
    assert "4-item nested cap" in lines[1]


def test_a_tokenizer_over_the_tokens_walked_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    path = tmp_path / "tokenizer.json"
    path.write_bytes(b'{"model": {"vocab": [[], []]}}')  # 12 tokens
    monkeypatch.setattr(hf_tokenizer, "TOKENIZER_JSON_MAX_TOKENS", 12)
    assert _read(path).facts == 2
    monkeypatch.setattr(hf_tokenizer, "TOKENIZER_JSON_MAX_TOKENS", 11)
    with caplog.at_level(logging.INFO, logger="pitloom"):
        read = _read(path)
    assert read.facts is None and read.listed is not None
    assert read.problem == Problem(
        cm.OUTCOME_REFUSED,
        "over-reader-model-limit",
        "tokenizer json token, item limit 16777216",
    )
    assert _said(caplog) == [("WARNING", _OVER)]
    assert caplog.records[0].getMessage() == (
        "FILE=shown/tokenizer.json: larger than the 16777216-item "
        "tokenizer-json-token cap; no fact read from it"
    )


def test_four_nested_containers_are_within_a_limit_of_four(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _small_limits(monkeypatch)
    path = tmp_path / "config.json"
    path.write_bytes(b'{"a": [[[]]]}')
    assert _read(path).facts == {"a": [[[]]]}
    # a bracket inside a string opens nothing
    path.write_bytes(b'{"a": [[["[[{{", "\\\\", "x\\"[{"]]]}')
    assert _read(path).facts == {"a": [[["[[{{", "\\", 'x"[{']]]}
    path.write_bytes(b'{"a": [[[[]]], "b": "[[[["}')  # five outside its strings
    assert _read(path).problem is not None


def test_a_git_lfs_pointer_in_its_place_is_listed_and_not_parsed(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    path = tmp_path / "tokenizer.json"
    path.write_bytes(lfs_pointer_bytes())
    with caplog.at_level(logging.INFO, logger="pitloom"):
        read = _read(path)
    assert read.facts is None and read.problem is None
    assert read.listed is not None
    assert (read.listed.sha256, read.listed.unmeasured) == (None, LFS_POINTER)
    assert not _said(caplog)


def test_an_absent_file_is_quiet(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.INFO, logger="pitloom"):
        for name in ("config.json", "vocab.json"):
            assert _read(tmp_path / name) == (None, None, None)
    assert not _said(caplog)


def test_a_directory_under_the_name_is_never_opened_and_not_listed(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    for name in ("config.json", "vocab.json"):
        (tmp_path / name).mkdir()
    with caplog.at_level(logging.INFO, logger="pitloom"):
        parsed = _read(tmp_path / "config.json")
        hashed = _read(tmp_path / "vocab.json")
    assert parsed.problem == Problem(cm.OUTCOME_FAILED, cm.REASON_FILE_UNREADABLE)
    assert parsed.listed is None and hashed == (None, None, None)
    assert _said(caplog)[0] == ("WARNING", "file-unreadable")
    assert "for the model config; not a regular file" in caplog.records[0].getMessage()


def test_a_file_that_cannot_be_opened_fails_and_is_listed_without_a_digest(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    path = tmp_path / "generation_config.json"
    path.write_bytes(_CONFIG)

    def refuse(_: Path, **_kwargs: Any) -> Any:
        raise PermissionError(13, "Permission denied")

    monkeypatch.setattr(_model_sidecars, "open_regular", refuse)
    with caplog.at_level(logging.INFO, logger="pitloom"):
        read = _read(path)
        known = _read(path, HexDigests("1" * 64, "2" * 128))
    assert read.problem == Problem(cm.OUTCOME_FAILED, cm.REASON_FILE_UNREADABLE)
    assert read.listed is not None and read.listed.unmeasured == UNREADABLE
    # digests a producer holds are kept, whatever the read came to
    assert known.listed is not None and known.listed.sha256 == "1" * 64
    assert known.problem == read.problem
    assert _said(caplog) == [("WARNING", "file-unreadable")] * 2


@pytest.mark.skipif(not CAN_SYMLINK, reason="needs symbolic links")
def test_a_link_out_of_a_clone_is_not_followed(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    clone = tmp_path / "clone"
    clone.mkdir()
    (tmp_path / "secret.json").write_bytes(b'{"model_type": "host"}')
    for name in ("config.json", "vocab.json"):
        (clone / name).symlink_to(tmp_path / "secret.json")
    inside = clone / "tokenizer_config.json"
    inside.write_bytes(b'{"tokenizer_class": "T"}')
    with reading_remote_clone(str(clone), url="https://example.org/r.git"):
        with caplog.at_level(logging.INFO, logger="pitloom"):
            parsed = _read(clone / "config.json")
            hashed = _read(clone / "vocab.json")
            assert _read(inside).facts == config_fields(
                None, None, {"tokenizer_class": "T"}
            )
    # the host's file: nothing of it, and no file of the model
    assert parsed == hashed == (None, None, None)
    assert _said(caplog) == [("WARNING", "file-unreadable/outside-repository")] * 2
    # outside a clone a link out of the model's directory is listed with why
    caplog.clear()
    with caplog.at_level(logging.INFO, logger="pitloom"):
        read = _read(clone / "config.json")
    assert read.facts is None and read.problem is None
    assert read.listed == ListedFile("config.json", unmeasured=LINK_OUT_OF_FOLDER)
    assert _said(caplog) == [("WARNING", "file-unreadable/outside-model")]


def test_a_file_only_hashed_is_never_parsed(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    path = tmp_path / "vocab.json"
    path.write_bytes(b"{ not json")
    with caplog.at_level(logging.INFO, logger="pitloom"):
        read = _read(path)
    assert read.facts is None and read.problem is None
    assert read.listed is not None
    assert read.listed.sha256 == hashlib.sha256(b"{ not json").hexdigest()
    assert not _said(caplog)


def _folder(tmp_path: Path, **kwargs: Any) -> SidecarFolder:
    names = set(os.listdir(tmp_path))
    return sidecar_folder(tmp_path, "m.safetensors", names.__contains__, **kwargs)


def test_a_scan_reads_each_file_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "config.json").write_bytes(_CONFIG)
    opened: list[str] = []
    real = open_regular

    def counted(path: Path, **kwargs: Any) -> Any:
        opened.append(path.name)
        return real(path, **kwargs)

    monkeypatch.setattr(_model_sidecars, "open_regular", counted)
    cache, folder = SidecarCache(), _folder(tmp_path)
    first = cache.read(folder, "config.json")
    assert cache.read(folder, "config.json") is first
    assert opened == ["config.json"]
    # a name that is not there is not looked for on disk
    assert cache.read(folder, "tokenizer.json") == (None, None, None)
    (tmp_path / "tokenizer.json").write_bytes(b"{}")
    assert cache.read(folder, "tokenizer.json") == (None, None, None)
    assert opened == ["config.json"]


def _vocabulary(entries: int) -> bytes:
    body = ",".join(f'"token-{i:07d}": {i}' for i in range(entries))
    return b'{"model": {"vocab": {' + body.encode() + b"}}}"


def _peak_of_a_scan(root: Path, folders: int) -> int:
    """The peak of traced memory over one scan's cache reading the
    ``tokenizer.json`` of *folders* folders under *root*."""
    cache = SidecarCache()
    tracemalloc.start()
    try:
        for index in range(folders):
            there = sidecar_folder(root / str(index), "m", lambda _: True)
            assert cache.read(there, "tokenizer.json").facts == 20_000
        return tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()


def test_a_scan_s_memory_does_not_grow_with_the_folders_it_reads(
    tmp_path: Path,
) -> None:
    content = _vocabulary(20_000)
    for index in range(12):
        (tmp_path / str(index)).mkdir()
        (tmp_path / str(index) / "tokenizer.json").write_bytes(content)
    one, twelve = _peak_of_a_scan(tmp_path, 1), _peak_of_a_scan(tmp_path, 12)
    # one parse at a time: a document kept per folder would be 12 times it
    assert twelve < 2 * one
    # and no buffer of the limit's size (64 MiB) for a file of half a megabyte
    assert len(content) < one < 20 * len(content)


def test_a_file_that_grew_since_it_was_sized_is_read_as_it_is_now(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "config.json"
    path.write_bytes(_CONFIG)
    real = os.fstat

    def sized_early(descriptor: int) -> Any:
        return os.stat_result((*real(descriptor)[:6], 4, *real(descriptor)[7:10]))

    monkeypatch.setattr(_model_sidecars, "fstat", sized_early)
    read = _read(path)
    assert read.facts == _GPT2 and read.listed is not None
    assert read.listed.sha256 == hashlib.sha256(_CONFIG).hexdigest()


def test_a_short_prefix_tells_a_git_lfs_pointer_and_the_head_is_not_copied(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    asked: list[int] = []
    real = parse_lfs_pointer

    def counted(data: bytes) -> Any:
        asked.append(len(data))
        return real(data)

    monkeypatch.setattr(_model_sidecars, "parse_lfs_pointer", counted)
    path = tmp_path / "tokenizer.json"
    path.write_bytes(_vocabulary(200))
    assert _read(path).facts == 200 and not asked  # too long to be a pointer
    path.write_bytes(b"{}")
    assert _read(path).problem is None and asked == [2]
