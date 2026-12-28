# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for pitloom.enrich.readme: local README/model-card frontmatter enrichment."""

from __future__ import annotations

import logging
import tempfile
import threading
from pathlib import Path
from types import TracebackType
from typing import IO, Any
from unittest.mock import MagicMock, patch

import pytest

from pitloom import __main__
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.dataset_metadata import DatasetMetadata, DatasetReference
from pitloom.core.enrich_config import EnrichConfig
from pitloom.enrich import readme, run_enrichers
from pitloom.enrich.base import Enricher
from pitloom.enrich.readme import (
    DATASET_CARD,
    MODEL_CARD,
    MODEL_CARD_MAX_BYTES,
    CardKind,
    ReadmeEnricher,
    _find_model_card_file,
    _parse_frontmatter,
    find_card_file,
)
from pitloom.extract._beside import open_regular
from pitloom.logging_config import CODE_ATTR
from tests._enrichment import found_fields

# ---------------------------------------------------------------------------
# _parse_frontmatter
# ---------------------------------------------------------------------------


def test_parse_frontmatter_basic() -> None:
    text = "---\nlicense: mit\ndatasets:\n  - foo\n---\n\nSome prose.\n"
    assert _parse_frontmatter(text, shown="README.md").frontmatter == {
        "license": "mit",
        "datasets": ["foo"],
    }


def test_parse_frontmatter_no_delimiters() -> None:
    assert (
        _parse_frontmatter(
            "Just prose, no frontmatter.\n", shown="README.md"
        ).frontmatter
        is None
    )


def test_parse_frontmatter_unclosed_block() -> None:
    assert (
        _parse_frontmatter("---\nlicense: mit\n", shown="README.md").frontmatter is None
    )


def test_parse_frontmatter_malformed_yaml() -> None:
    text = "---\nlicense: [unterminated\n---\n"
    assert _parse_frontmatter(text, shown="README.md").frontmatter is None


def test_parse_frontmatter_non_mapping_root() -> None:
    text = "---\n- just\n- a\n- list\n---\n"
    assert _parse_frontmatter(text, shown="README.md").frontmatter is None


def test_parse_frontmatter_empty_block() -> None:
    assert _parse_frontmatter("---\n---\n", shown="README.md").frontmatter is None


# ---------------------------------------------------------------------------
# _find_model_card_file
# ---------------------------------------------------------------------------


def test_find_model_card_file_readme() -> None:
    with tempfile.TemporaryDirectory() as d:
        p = Path(d)
        (p / "README.md").write_text("---\nlicense: mit\n---\n")
        assert _find_model_card_file(p) == p / "README.md"


def test_find_model_card_file_case_insensitive() -> None:
    with tempfile.TemporaryDirectory() as d:
        p = Path(d)
        (p / "readme.md").write_text("---\nlicense: mit\n---\n")
        found = _find_model_card_file(p)
        assert found is not None
        assert found.name.lower() == "readme.md"


def test_find_model_card_file_readme_priority_over_model_card() -> None:
    with tempfile.TemporaryDirectory() as d:
        p = Path(d)
        (p / "README.md").write_text("---\nlicense: mit\n---\n")
        (p / "MODEL_CARD.md").write_text("---\nlicense: apache-2.0\n---\n")
        assert _find_model_card_file(p) == p / "README.md"


def test_find_model_card_file_falls_back_to_model_card() -> None:
    with tempfile.TemporaryDirectory() as d:
        p = Path(d)
        (p / "MODEL_CARD.md").write_text("---\nlicense: apache-2.0\n---\n")
        assert _find_model_card_file(p) == p / "MODEL_CARD.md"


def test_find_model_card_file_none_present() -> None:
    with tempfile.TemporaryDirectory() as d:
        assert _find_model_card_file(Path(d)) is None


@pytest.mark.parametrize("kind", [MODEL_CARD, DATASET_CARD], ids=["model", "dataset"])
@pytest.mark.parametrize("reverse", [False, True], ids=["listed", "reversed"])
@pytest.mark.parametrize(
    ("names", "expected"),
    [
        (("README.md", "readme.md"), "README.md"),
        (("README.MD", "README.md"), "README.md"),
        (("readme.md", "Readme.md"), "Readme.md"),
    ],
    ids=["exact-spelling", "exact-after-by-name", "first-by-name"],
)
def test_find_card_file_is_independent_of_listing_order(
    tmp_path: Path,
    kind: CardKind,
    reverse: bool,
    names: tuple[str, str],
    expected: str,
) -> None:
    """Of two spellings of one card name, the stem's own, else the first by
    name, whatever order the file system lists them in."""
    for name in names:
        (tmp_path / name).write_bytes(b"---\nlicense: mit\n---\n")
    listed = sorted(tmp_path.iterdir(), reverse=reverse)
    if len(listed) < 2:
        pytest.skip("case-insensitive file system")
    with patch.object(Path, "iterdir", autospec=True, return_value=iter(listed)):
        found = find_card_file(tmp_path, kind)
    assert found is not None and found.name == expected


# ---------------------------------------------------------------------------
# ReadmeEnricher.enrich
# ---------------------------------------------------------------------------


def test_enrich_no_readme_is_noop() -> None:
    with tempfile.TemporaryDirectory() as d:
        model = AiModelMetadata()
        result = ReadmeEnricher().enrich(model, model_dir=Path(d))
    assert result.source_name == "readme"
    assert not result.fields
    assert model.license is None
    assert not model.datasets


def test_enrich_fills_license_gap() -> None:
    with tempfile.TemporaryDirectory() as d:
        p = Path(d)
        (p / "README.md").write_text("---\nlicense: mit\n---\n")
        model = AiModelMetadata()
        result = ReadmeEnricher().enrich(model, model_dir=p)
    assert model.license == "mit"
    assert model.provenance["license"] == (
        "Source: README.md | Kind: card | Location: #/license"
        " | Asserter: originator | Basis: declared"
    )
    assert found_fields(result) == [("license", "mit")]


def test_enrich_reads_a_card_with_a_bom(tmp_path: Path) -> None:
    """A UTF-8 BOM before the frontmatter (a Windows editor's) is dropped,
    not taken for text before the opening ``---``."""
    (tmp_path / "README.md").write_bytes(b"\xef\xbb\xbf---\nlicense: mit\n---\n")
    model = AiModelMetadata()
    ReadmeEnricher().enrich(model, model_dir=tmp_path)
    assert model.license == "mit"


def test_enrich_never_overwrites_existing_license() -> None:
    """Gap-filling only -- an already-extracted license is never replaced,
    same 'primary wins' discipline as merge_project_metadata()."""
    with tempfile.TemporaryDirectory() as d:
        p = Path(d)
        (p / "README.md").write_text("---\nlicense: apache-2.0\n---\n")
        model = AiModelMetadata(license="MIT")
        result = ReadmeEnricher().enrich(model, model_dir=p)
    assert model.license == "MIT"
    assert not result.fields


def test_enrich_adds_dataset_references() -> None:
    with tempfile.TemporaryDirectory() as d:
        p = Path(d)
        (p / "README.md").write_text(
            "---\ndatasets:\n  - tiny-imagenet\n  - imagenet-val\n---\n"
        )
        model = AiModelMetadata()
        result = ReadmeEnricher().enrich(model, model_dir=p)
    assert [ref.metadata.name for ref in model.datasets] == [
        "tiny-imagenet",
        "imagenet-val",
    ]
    assert all(ref.relationship_type == "trainedOn" for ref in model.datasets)
    assert found_fields(result) == [
        ("dataset.tiny-imagenet", "tiny-imagenet"),
        ("dataset.imagenet-val", "imagenet-val"),
    ]


def test_enrich_dedupes_datasets_by_name() -> None:
    """A dataset already present (by name) is not re-added, and does not
    appear in the result's changed fields."""
    with tempfile.TemporaryDirectory() as d:
        p = Path(d)
        (p / "README.md").write_text(
            "---\ndatasets:\n  - already-there\n  - new-one\n---\n"
        )
        model = AiModelMetadata(
            datasets=[
                DatasetReference("trainedOn", DatasetMetadata(name="already-there"))
            ]
        )
        result = ReadmeEnricher().enrich(model, model_dir=p)
    names = [ref.metadata.name for ref in model.datasets]
    assert names == ["already-there", "new-one"]
    assert found_fields(result) == [("dataset.new-one", "new-one")]


def test_enrich_ignores_non_string_dataset_entries() -> None:
    with tempfile.TemporaryDirectory() as d:
        p = Path(d)
        (p / "README.md").write_text(
            '---\ndatasets:\n  - 42\n  - "  "\n  - valid-name\n---\n'
        )
        model = AiModelMetadata()
        result = ReadmeEnricher().enrich(model, model_dir=p)
    assert [ref.metadata.name for ref in model.datasets] == ["valid-name"]
    assert len(result.fields) == 1


def _alias_bomb(levels: int) -> str:
    """Frontmatter whose expanded alias tree has 10**levels leaves."""
    lines = ["l0: &l0 [a, b, c, d, e, f, g, h, i, j]"]
    for n in range(1, levels + 1):
        lines.append(f"l{n}: &l{n} [{', '.join([f'*l{n - 1}'] * 10)}]")
    return "---\nlicense: mit\n" + "\n".join(lines) + "\n---\n"


@pytest.mark.parametrize(
    "frontmatter",
    [_alias_bomb(40), "---\nlicense: mit\nx: &a [*a]\n---\n"],
    ids=["alias-bomb", "alias-cycle"],
)
def test_enrich_ignores_yaml_aliases_in_unread_keys(frontmatter: str) -> None:
    """Only the keys the enricher reads are walked: a lone-surrogate walk over
    the whole frontmatter would take 10x longer per alias level and raise
    RecursionError on a cycle, losing the licence."""
    with tempfile.TemporaryDirectory() as d:
        p = Path(d)
        (p / "README.md").write_text(frontmatter)
        model = AiModelMetadata()
        # A daemon thread, so a slow or looping walk fails here instead of hanging CI.
        worker = threading.Thread(
            target=ReadmeEnricher().enrich,
            args=(model,),
            kwargs={"model_dir": p},
            daemon=True,
        )
        worker.start()
        worker.join(timeout=30)
        assert not worker.is_alive(), "enrich walked the alias tree"
    assert model.license == "mit"


@pytest.mark.parametrize(
    "frontmatter",
    [
        "license: [unterminated\n",
        "license: mit\nlast_updated: 2024-02-30\n",
        "license: mit\nn: " + "1" * 5000 + "\n",
        "license: mit\nx: " + "[" * 5000 + "]" * 5000 + "\n",
    ],
    ids=["unterminated", "impossible-date", "huge-int", "deep"],
)
def test_enrich_malformed_frontmatter_is_noop(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, frontmatter: str
) -> None:
    """Front matter YAML cannot load (PyYAML raises a bare ``ValueError``
    for an impossible date or a too-long integer) is one ``WARNING:``."""
    (tmp_path / "README.md").write_text(f"---\n{frontmatter}---\n", "utf-8")
    model = AiModelMetadata()
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        result = ReadmeEnricher().enrich(model, model_dir=tmp_path)
    assert not result.fields
    assert model.license is None
    (record,) = caplog.records
    limit = "n: 1" in frontmatter or "x: [" in frontmatter
    why = "not parsed; " if limit else "is not valid YAML; "
    said = f"FILE={tmp_path / 'README.md'}: model card frontmatter {why}"
    assert record.getMessage().startswith(said)
    assert getattr(record, CODE_ATTR) == "card-malformed"
    assert "Field(s)" not in record.getMessage()


def test_enrich_no_frontmatter_prose_only_is_noop() -> None:
    with tempfile.TemporaryDirectory() as d:
        p = Path(d)
        (p / "README.md").write_text("# My Model\n\nJust prose here.\n")
        model = AiModelMetadata()
        result = ReadmeEnricher().enrich(model, model_dir=p)
    assert not result.fields


def test_enrich_oserror_recovery() -> None:
    """_find_model_card_file and enricher handle OSError gracefully."""
    mock_dir = MagicMock(spec=Path)
    mock_dir.iterdir.side_effect = OSError("permission denied")
    assert _find_model_card_file(mock_dir) is None

    # Read error on card file
    with tempfile.TemporaryDirectory() as d:
        p = Path(d)
        card = p / "README.md"
        card.write_text("---\nlicense: mit\n---\n")
        # the card is opened confined to its model's folder (open_regular)
        with patch.object(
            readme, "open_regular", autospec=True, side_effect=OSError("read error")
        ):
            model = AiModelMetadata()
            result = ReadmeEnricher().enrich(model, model_dir=p)
            assert not result.fields


_CAP = MODEL_CARD_MAX_BYTES
_OPENING = "---\nlicense: mit\n"


def _card(size: int, closing: str) -> bytes:
    """A *size*-byte card opening a ``license: mit`` frontmatter, closed
    at once and followed by prose (``"first"``), closed by the file's last
    three bytes (``"last"``) or not closed (``"none"``), padded by a YAML
    comment."""
    if closing == "first":
        head = f"{_OPENING}---\n"
        return (head + "y" * (size - len(head))).encode()
    tail = "\n---" if closing == "last" else ""
    pad = size - len(_OPENING) - len("#") - len(tail)
    return f"{_OPENING}#{'x' * pad}{tail}".encode()


@pytest.mark.parametrize(
    ("size", "closing", "read", "warned"),
    [
        (_CAP - 1, "last", True, False),
        (_CAP, "last", True, False),
        (_CAP + 1, "last", False, True),
        (_CAP + 1, "first", True, False),
        (_CAP, "none", False, False),
    ],
    ids=["under", "at-cap", "one-over", "over-closed-within", "unclosed-at-cap"],
)
def test_a_card_over_the_cap(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    size: int,
    closing: str,
    read: bool,
    warned: bool,
) -> None:
    """Read up to the 1 MiB cap: a frontmatter closed within it is used, the
    rest of the card unread; one not closed within it skips the card with
    one ``WARNING:`` per card and process (each model in a directory
    enriches from it), unless the whole card is read."""
    card = tmp_path / "README.md"
    card.write_bytes(_card(size, closing))
    assert card.stat().st_size == size
    with caplog.at_level(logging.WARNING):
        models = [AiModelMetadata(), AiModelMetadata()]
        for model in models:
            ReadmeEnricher().enrich(model, model_dir=tmp_path)
    assert [m.license for m in models] == ["mit" if read else None] * 2
    assert caplog.messages == (
        [
            f"FILE={card}: larger than the 1048576-byte model-card cap;"
            " frontmatter not closed within it; skipped | Field(s) affected"
            " (skipped): license, datasets, base_model, base_model_relation"
        ]
        if warned
        else []
    )


class _CountingReader:
    """A binary file handle counting the bytes read through it."""

    def __init__(self, handle: IO[Any]) -> None:
        self.handle = handle
        self.read_bytes = 0

    def __enter__(self) -> _CountingReader:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        self.handle.close()

    def read(self, size: int = -1) -> Any:
        data = self.handle.read(size)
        self.read_bytes += len(data)
        return data


def test_a_huge_card_is_read_bounded(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """The card is not read whole into memory: a card four times the cap,
    with no frontmatter, is read one byte past the cap, and gives no
    ``WARNING:``."""
    (tmp_path / "README.md").write_bytes(b"x" * (4 * _CAP))
    opened: list[_CountingReader] = []
    real_open = open_regular

    def counting_open(path: Path, *, folder: Path | None = None) -> _CountingReader:
        opened.append(_CountingReader(real_open(path, folder=folder)))
        return opened[-1]

    # the card is opened confined to its model's folder (open_regular)
    monkeypatch.setattr(readme, "open_regular", counting_open)
    with caplog.at_level(logging.WARNING):
        result = ReadmeEnricher().enrich(AiModelMetadata(), model_dir=tmp_path)
    assert not result.fields
    assert [reader.read_bytes for reader in opened] == [_CAP + 1]
    assert caplog.messages == []


def test_run_enrichers_lets_an_enricher_bug_fail_the_run(tmp_path: Path) -> None:
    """An enricher says its own read problems; an exception that escapes it
    is a bug, and fails the run rather than being swallowed."""
    failing_enricher = MagicMock()
    failing_enricher.name = "broken"
    failing_enricher.enrich.side_effect = RuntimeError("broken enricher")

    with patch(
        "pitloom.enrich.ReadmeEnricher",
        return_value=failing_enricher,
    ):
        model = AiModelMetadata()
        cfg = EnrichConfig(local=True)
        with pytest.raises(RuntimeError, match="broken enricher"):
            run_enrichers(model, cfg, tmp_path)


def test_enricher_protocol_raises_not_implemented(tmp_path: Path) -> None:
    """Enricher.enrich raises NotImplementedError when invoked directly."""
    with pytest.raises(NotImplementedError):
        Enricher.enrich(None, None, model_dir=tmp_path)  # type: ignore[arg-type]


# ---------------------------------------------------------------------------
# Untrusted exception text on stderr
# ---------------------------------------------------------------------------


def _stderr_lines(
    capfd: pytest.CaptureFixture[str], argv: list[str], status: int = 0
) -> list[str]:
    with patch("sys.argv", ["loom", *argv]):
        assert __main__.main() == status
    return capfd.readouterr().err.splitlines()


@pytest.mark.parametrize(
    "failure",
    [
        "frontmatter",
        # The line says the newline and the bidi mark as escapes (ASCII).
        pytest.param(
            "enricher",
            marks=pytest.mark.uncoded_output(
                r"^ERROR: loom enrich: line one\\n::error::evil\\u202e: \[x$"
            ),
        ),
    ],
)
def test_an_exception_quoting_untrusted_text_is_one_tagged_line(
    failure: str, tmp_path: Path, capfd: pytest.CaptureFixture[str]
) -> None:
    """A YAML error quotes the card's own tag, unescaped (a ``WARNING:``); an
    enricher's exception, a bug that fails the run (an ``ERROR:``), may hold
    anything. Neither spills an untagged line, a forged ``::error::`` line
    or a raw bidi control onto stderr."""
    model = tmp_path / "m.gguf"
    model.write_bytes(b"GGUF" + (3).to_bytes(4, "little") + bytes(16))
    hostile = "::error::evil\u202e: [x"
    (tmp_path / "README.md").write_text(
        "---\nkey: !%0A::error::evil%E2%80%AE x\n---\n", encoding="utf-8"
    )
    argv = ["enrich", str(model), "-o", str(tmp_path / "f.json")]
    if failure == "enricher":
        error = ValueError(f"line one\n{hostile}")
        with patch.object(ReadmeEnricher, "enrich", side_effect=error):
            lines = _stderr_lines(capfd, argv, status=1)
    else:
        lines = _stderr_lines(capfd, argv)
    failed = [line for line in lines if "evil" in line]
    tag = "ERROR: " if failure == "enricher" else "WARNING: "
    assert len(failed) == 1 and failed[0].startswith(tag)
    assert all(line.startswith(("ERROR: ", "WARNING: ", "INFO: ")) for line in lines)
    assert "\u202e" not in "\n".join(lines)
