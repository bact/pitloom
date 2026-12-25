# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The ledger of names (``scripts/generate_name_ledger.py``) on a seeded
taxonomy: each thing ``--check`` is to say, and that a name with no row is
listed as taken and is no error.

No test compares the pages in the repository with the code: the names
still move, so that check is run by hand for now (the page says so).

See also: ``tests/scripts/test_name_ledger_names.py`` (the names read from
the code).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

from pathlib import Path

import pytest

from tests.scripts import _name_ledger as nl

pytestmark = pytest.mark.platform  # paths, line ends

gen = nl.gen
kinds = nl.part("kinds")
rulings = nl.part("rulings")
Name = nl.part("names").Name
Ledger = nl.part("names").Ledger
Unread = nl.part("fields").Unread

_PAGE = "Ruled (owner, 2026-01-02): the key is\n`asserter`, the word `sbom-tool`.\n"
_QUOTE = "the key is `asserter`"
_NAMES = (
    Name("claim-key", "Asserter", ("pitloom.a",)),
    Name("record-key", "asserter", ("fields-2", "run-1", "conflict-2")),
    Name("setting", "size_limit", ("pitloom.a", "pitloom.b", "pitloom.c")),
    Name("word-reason", "tool-missing", ("pitloom.a",), "not-able"),
)
_RULED = nl.row("record-key", "asserter", "ruled", "page.md", "2026-01-02", _QUOTE)


def _run(
    root: Path,
    *rows: str,
    names: tuple[object, ...] = _NAMES,
    check: bool = False,
    unread: tuple[object, ...] = (),
) -> int:
    """Run the script's work on the *names* and *rows*, under *root*."""
    nl.tree(root, {"rows.tsv": "\n".join([nl.HEAD, *rows]) + "\n", "t/page.md": _PAGE})
    ledger = Ledger(names, unread)
    status: int = gen.run(ledger, root / "rows.tsv", root / "t", check=check)
    return status


def _said(capsys: pytest.CaptureFixture[str]) -> list[str]:
    captured = capsys.readouterr()
    assert captured.out == ""
    return [x for x in captured.err.splitlines() if not x.startswith("INFO: ")]


def _text(root: Path, page: str) -> str:
    return (root / "t" / "name-ledger" / page).read_bytes().decode("ascii")


def test_a_name_is_listed_as_ruled_or_as_taken(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    proposed = nl.row("setting", "size_limit", "proposed", "page.md")
    place = Unread("pitloom.m", "f", "a | b")
    assert _run(tmp_path, _RULED, proposed, unread=(place,)) == 0
    assert _said(capsys) == []
    keys = _text(tmp_path, "keys.md")
    assert (
        "| `asserter` | `fields-2`, `run-1`, `conflict-2` | ruled, 2026-01-02 "
        "| [page.md](../page.md) |  |" in keys
    )
    assert "| `Asserter` | `a` | taken, not ruled | - |  |" in keys
    assert "| `size_limit` | `a`, `b` and 1 more | proposed | [page.md]" in _text(
        tmp_path, "settings.md"
    )
    assert "| `tool-missing` | `not-able` | `a` | taken" in _text(tmp_path, "words.md")
    index = _text(tmp_path, "README.md")
    assert "| Every name |  | 4 | 1 | 0 | 1 | 2 |" in index
    assert "| `m` | `f` | `a \\| b` |" in index
    assert "**The check is not in CI yet.**" in index


def test_the_pages_are_ascii_wrapped_and_the_same_on_every_run(tmp_path: Path) -> None:
    assert _run(tmp_path / "a", _RULED) == _run(tmp_path / "b", _RULED) == 0
    for page in ("README.md", *kinds.PAGES):
        text = _text(tmp_path / "a", page)
        assert text == _text(tmp_path / "b", page)
        assert text.endswith("\n") and not text.endswith("\n\n") and "\r" not in text
        prose = [line for line in text.splitlines() if not line.startswith("|")]
        assert max(map(len, prose)) <= 80


@pytest.mark.parametrize(
    ("line", "problem"),
    [
        (nl.row("setting", "gone", "taken"), "the code has no such name"),
        (nl.row("record-key", "Asserter", "taken"), "the code has no such name"),
        (nl.row("setting", "size_limit", "agreed"), "no standing 'agreed'"),
        (nl.row("setting", "size_limit", "proposed"), "a proposal needs a page"),
        (nl.row("setting", "size_limit", "taken", "no.md"), "no page no.md"),
        (_RULED.replace("page.md", ""), "a ruling needs a page"),
        (_RULED.replace("2026-01-02", ""), "a ruling needs a page"),
        (_RULED.replace(_QUOTE, ""), "a ruling needs a page"),
        (_RULED.replace("ruled", "to-change").replace(_QUOTE, ""), "a ruling needs"),
        (_RULED.replace("2026-01-02", "2026-01-03"), "does not say '2026-01-03'"),
        (_RULED.replace("2026-01-02", "owner"), "owner is no date"),
        (_RULED.replace(_QUOTE, "the key is `basis`"), "does not say 'the key is `b"),
        (f"{_RULED}\n{_RULED}", "also at line 2"),
        (_RULED.removesuffix("\t") + "x\t", "no word 'x' for a broken rule"),
        (_RULED.removesuffix("\t") + "kept\t", "it breaks no rule; empty 'breaks'"),
    ],
    ids=[
        *("gone", "other-kind", "standing", "proposal", "no-page", "no-cited-page"),
        *("no-date", "no-quote", "change-no-quote", "other-date", "bad-date"),
        *("other-quote", "twice", "bad-break", "needless-break"),
    ],
)
def test_a_wrong_row_is_said(
    line: str, problem: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert _run(tmp_path, line) == 1
    said = _said(capsys)
    assert len([x for x in said if x.startswith("ERROR: ") and problem in x]) == 1
    # The pages are written all the same, so a check gives the same lines.
    assert _run(tmp_path, line, check=True) == 1
    assert _said(capsys) == said


def test_a_quote_without_the_name_needs_its_reason(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    names = (*_NAMES, Name("record-key", "assert", ("m",)))
    # Not as a part of another word: the quote holds only `asserter`.
    line = _RULED.replace("asserter", "assert", 1)
    for note, wanted in (("", 1), ("another matter", 1), ("the quote is of it", 0)):
        noted = line.removesuffix("\t") + "\t" + note
        assert _run(tmp_path, noted, names=names) == wanted, note
        said = _said(capsys)
        assert len(said) == wanted
        assert all("the quote does not hold the name" in one for one in said)


def test_a_row_can_cite_the_page_about_to_be_written(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The rulings no other page holds are on the index the script itself
    writes: the first run finds them, a check after it too."""
    names = (*_NAMES, Name("field", "dataset_types", ("m",)))
    line = nl.row("field", "dataset_types", "to-change", "name-ledger/README.md")
    cells = line.split("\t")
    cells[4:6] = "2026-12-24", "`dataset_types` becomes `dataset_type`"
    row = "\t".join(cells)
    assert _run(tmp_path, row, names=names) == 0
    assert _run(tmp_path, row, names=names, check=True) == 0
    assert _said(capsys) == []
    wrong = row.replace("`dataset_type`", "`dataset_kind`")
    assert _run(tmp_path, wrong, names=names) == 1
    assert "name-ledger/README.md does not say" in _said(capsys)[0]


#: Where a reader writes to its map of entries, whatever it calls it.
_READER = """
def read(name):
    prov: dict[str, str] = {}
    prov["name"] = entry
    %s
    return Metadata(name=name, provenance=prov)
"""


def test_a_new_name_in_a_readers_map_cannot_pass(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    for seed, problem in (
        ("brand_new_name", ""),
        ("badNames", "badNames is not snake_case"),
    ):
        source = tmp_path / seed
        nl.tree(source, {"p/m.py": _READER % f'prov["{seed}"] = entry'})
        fields = nl.part("fields").read_fields(nl.part("modules").Modules(source))
        names = nl.part("names").field_names(fields)
        assert _run(source, names=(*_NAMES, *names)) == (1 if problem else 0)
        assert problem in "".join(_said(capsys))
        assert f"| `{seed}` | `p.m` | taken, not ruled |" in _text(source, "fields.md")


@pytest.mark.parametrize(
    ("kind", "name", "problem"),
    [
        ("record-key", "value-type", "value-type is not snake_case"),
        ("record-key", "candidates", "candidates is a plural"),
        ("claim-key", "Reason-class", "is not in words with a capital"),
        ("claim-key", "Reasons", "reasons is a plural"),
        ("claim-key", "Reasons-<n>", "reasons is a plural"),
        ("field", "property.<name>.lossName", "lossName is not snake_case"),
        ("field", "states.<name>", "states is a plural"),
        ("word-reason", "tool_missing", "tool_missing is not kebab-case"),
        ("setting-value", "size-limit", "it names the key size_limit"),
        ("word-technique", "some-field", "it names the key some_field"),
        ("word-technique", "some-slot", "it names the key some_slot"),
        ("marker", "https://pitloom.dev/provenance/run/1", "no address of a schema"),
    ],
)
def test_a_misspelt_name_is_said_unless_a_row_holds_it(
    kind: str,
    name: str,
    problem: str,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    held = (Name("field", "some_field", ("m",)), Name("slot", "some_slot", ("m",)))
    names = (*_NAMES, *held, Name(kind, name, ("m",)))
    assert _run(tmp_path, names=names) == 1
    (line,) = _said(capsys)
    assert line.startswith(f"ERROR: {kind} {name}: ") and problem in line
    # A row with no word on the break does not hold it.
    assert _run(tmp_path, nl.row(kind, name, "taken"), names=names) == 1
    assert _said(capsys) == [line]
    open_row = nl.row(kind, name, "taken", "", "", "", "open", "a better name")
    assert _run(tmp_path, open_row, names=names) == 0
    index = _text(tmp_path, "README.md")
    assert f"| `{name}` | {kinds.kind_of(kind).title} | " in index
    assert "| a better name |" in index and "None is open" not in index
    kept = open_row.replace("open", "kept")
    assert _run(tmp_path, kept, names=names) == 0
    index = _text(tmp_path, "README.md")
    assert "a better name" not in index and "None is open" in index
    # One that a ruling renames is let be.
    change = nl.row(kind, name, "to-change", "page.md", "2026-01-02", _QUOTE)
    change = change.removesuffix("\t") + "\tthe quote is of its group"
    assert _run(tmp_path, change, names=names) == 0
    assert _said(capsys) == []


@pytest.mark.parametrize(
    ("kind", "name"),
    [
        *(("record-key", key) for key in ("basis", "status", "class", "agrees")),
        ("field", "known_bias"),
        ("field", "property.<name>"),
        ("claim-key", "Resolution-<n>"),
        ("word-reason", "sha256"),
        ("setting-value", "size_limit"),  # a value that names a key
        ("marker", "https://bact.github.io/pitloom/provenance/artifact-metadata/3"),
        ("comment-prefix", "Any Text:"),
    ],
)
def test_a_name_spelt_as_ruled_is_no_problem(
    kind: str, name: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert _run(tmp_path, names=(*_NAMES, Name(kind, name, ("m",)))) == 0
    assert _said(capsys) == []


def test_a_kind_nobody_knows_is_an_error() -> None:
    with pytest.raises(ValueError, match="no kind 'colour'"):
        kinds.kind_of("colour")


def test_stale_pages_and_orphans_are_said(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    pages = ["README.md", *kinds.PAGES]
    stale = "ERROR: {}: stale; run 'python scripts/generate_name_ledger.py'"
    assert _run(tmp_path, check=True) == 1  # nothing is there yet
    assert _said(capsys) == [stale.format(page) for page in pages]
    output = tmp_path / "t" / "name-ledger"
    assert not output.exists()

    assert _run(tmp_path) == 0
    updated = [f"INFO: {page}: updated" for page in pages]
    assert capsys.readouterr().err.splitlines() == updated
    assert _run(tmp_path) == 0 and _run(tmp_path, check=True) == 0
    assert capsys.readouterr().err == ""

    # A new ruling makes the page of the name and the index stale.
    assert _run(tmp_path, _RULED, check=True) == 1
    assert _said(capsys) == [stale.format("README.md"), stale.format("keys.md")]

    (output / "old.md").write_bytes(b"left over\n")
    assert _run(tmp_path) == 1
    orphan = "ERROR: old.md: the script does not produce it; remove it"
    assert _said(capsys) == [orphan]
    assert (output / "old.md").is_file()


@pytest.mark.parametrize("limit", ["MAX_LINES", "MAX_BYTES"])
def test_an_oversize_page_is_refused_and_not_written(
    limit: str,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(gen, limit, 50 if limit == "MAX_LINES" else 1_200)
    assert _run(tmp_path) == 1
    (line,) = _said(capsys)
    assert line.startswith("ERROR: README.md: ") and "split it" in line
    written = {path.name for path in (tmp_path / "t" / "name-ledger").iterdir()}
    assert written == set(kinds.PAGES)


def test_the_command_line(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    nl.tree(tmp_path, {"rows.tsv": nl.HEAD + "\n", "t/page.md": _PAGE})
    monkeypatch.setattr(gen, "collect", lambda root: Ledger(_NAMES))
    monkeypatch.setattr(gen, "RULINGS", tmp_path / "rows.tsv")
    monkeypatch.setattr(gen, "TAXONOMY", tmp_path / "t")
    assert gen.main(["--check"]) == 1
    assert gen.main([]) == 0 and gen.main(["--check"]) == 0
    capsys.readouterr()

    for text, problem in (
        ("name\tkind\n", "the first line is not kind, name"),
        (f"{nl.HEAD}\nsetting\tsize_limit\n", "rulings.tsv:2: 2 cells"),
        (
            f"{nl.HEAD}\n"
            + nl.row(*("setting", "size_limit", "taken"))
            + "caf\u00e9\n",
            "a character outside ASCII",
        ),
    ):
        (tmp_path / "rows.tsv").write_bytes(text.encode())
        assert gen.main(["--check"]) == 2
        (line,) = _said(capsys)
        assert line.startswith("ERROR: ") and problem in line


def test_the_rows_kept_by_hand_can_be_read() -> None:
    rows = rulings.parse(gen.RULINGS.read_text(encoding="utf-8"))
    assert len({row.key for row in rows}) == len(rows) > 100
