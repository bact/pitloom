# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for what a loom dataset's own sources state
(:mod:`pitloom._loom_dataset_meta`): ``license_declared=``, a local
Croissant file (``croissant=``) and a directory dataset's card, written as
the dataset's ``hasDeclaredLicense`` and fields, with provenance.

See also: tests/extract/dataset/test_licence.py (the licence rules),
tests/extract/dataset/test_card.py (the card), tests/core/test_loom_dataset.py
(the package itself), test_loom_dataset_sources_rules.py (precedence, presence,
paths and robustness).
"""

from __future__ import annotations

import json
import logging
import os
import sys
import uuid
from pathlib import Path
from unittest.mock import patch

import pytest

from pitloom import loom
from pitloom.assemble.spdx3.fragments import merge_fragments
from pitloom.core.config import FragmentConfig
from pitloom.core.creation import CreationMetadata
from pitloom.export.spdx3_json import Spdx3JsonExporter
from pitloom.messages import code_of
from tests._spdx3_validate import assert_spdx3_valid
from tests.core._loom_dataset_sources_shared import (
    EXPRESSION,
    LINK,
    TEXT,
    Graph,
    croissant_file,
    declared,
    dir_dataset,
    enter_project,
    package_of,
    run_graph,
    warnings_of,
)


@pytest.fixture(name="project")
def _project(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    return enter_project(tmp_path, monkeypatch)


@pytest.mark.parametrize(
    ("licence", "expected"),
    [
        ({"license": "Apache-2.0"}, [(EXPRESSION, "Apache-2.0")]),
        ({"license": "Research use only"}, [(TEXT, "Research use only")]),
        ({"license": LINK}, [(TEXT, LINK)]),
        ({}, []),
        ({"license": "unknown"}, []),
        ({"license": "NOASSERTION"}, []),
        ({"license": "other"}, []),
        ({"license": " "}, []),
    ],
    ids=["expression", "text", "url", "absent", "unknown", "na", "other", "blank"],
)
def test_croissant_licence(
    project: Path,
    caplog: pytest.LogCaptureFixture,
    licence: dict[str, str],
    expected: list[tuple[str, str]],
) -> None:
    """A Croissant licence is the dataset's declared licence, its shape by
    its value, its provenance naming the file; a placeholder or no licence
    writes nothing and logs nothing. The declared name and type stay."""
    croissant = croissant_file(project / "c.json", **licence)
    with caplog.at_level(logging.DEBUG, logger="pitloom"):
        graph = run_graph(
            project / "out.json",
            lambda: loom.add_dataset("t.txt", "image", croissant=croissant),
        )
    assert declared(graph, "t.txt") == expected
    package = package_of(graph, "t.txt")
    assert package["dataset_datasetType"] == ["image"]
    stated = "license: Source: c.json | Kind: card | Location: #/license"
    assert (stated in package["comment"]) is bool(expected)
    assert not warnings_of(caplog)
    assert_spdx3_valid(project / "out.json")


@pytest.mark.parametrize(
    ("frontmatter", "expected"),
    [
        ("license: cc-by-4.0\n", [(EXPRESSION, "CC-BY-4.0")]),
        (
            f"license: other\nlicense_name: Foo\nlicense_link: {LINK}\n",
            [(TEXT, f"Foo ({LINK})")],
        ),
        (f"license: other\nlicense_link: {LINK}\n", [(TEXT, LINK)]),
        ("license: other\n", []),
        ("pretty_name: X\n", []),
        (None, []),
    ],
    ids=["expression", "other-name-link", "other-link", "other", "absent", "no-card"],
)
def test_card_licence(
    project: Path,
    caplog: pytest.LogCaptureFixture,
    frontmatter: str | None,
    expected: list[tuple[str, str]],
) -> None:
    """A directory dataset's card states its licence; its ``pretty_name``
    does not rename the declared dataset."""
    dir_dataset(project / "corpus", frontmatter)
    with caplog.at_level(logging.DEBUG, logger="pitloom"):
        graph = run_graph(project / "out.json", lambda: loom.add_dataset("corpus"))
    assert declared(graph, "corpus") == expected
    assert not warnings_of(caplog)


_SEVERAL = "lists several licences; it does not say whether they combine as AND or OR."


@pytest.mark.parametrize(
    ("license_declared", "expected", "comment"),
    [
        (None, [(TEXT, "Foo"), (EXPRESSION, "MIT")], "The Croissant file " + _SEVERAL),
        ("GPL-2.0-only", [(EXPRESSION, "GPL-2.0-only")], None),
    ],
    ids=["sources", "declared"],
)
def test_licence_list_is_taken_whole_from_one_source(
    project: Path,
    caplog: pytest.LogCaptureFixture,
    license_declared: str | None,
    expected: list[tuple[str, str]],
    comment: str | None,
) -> None:
    """A source's list is the dataset's licences, with one comment, all
    from that source (Croissant before the card); ``license_declared=``
    beats it whole."""
    dir_dataset(project / "corpus", "license: [cc-by-sa-3.0, gfdl]\n")
    croissant_file(project / "c.json", license=["Foo", "MIT", "foo"])
    with caplog.at_level(logging.DEBUG, logger="pitloom"):
        graph = run_graph(
            project / "out.json",
            lambda: loom.add_dataset(
                "corpus", croissant="c.json", license_declared=license_declared
            ),
        )
    assert sorted(declared(graph, "corpus")) == sorted(expected)
    text = package_of(graph, "corpus")["comment"]
    assert (_SEVERAL in text) is (comment is not None)
    if comment:
        assert text.startswith(comment)
    assert not warnings_of(caplog)
    assert_spdx3_valid(project / "out.json")


def test_declared_beats_croissant_beats_card(project: Path) -> None:
    """Field by field: ``license_declared=``, then Croissant, then the
    card; a field only a later source states is still taken from it."""
    corpus = dir_dataset(project / "corpus", "license: mit\nversion: '3'\n")
    croissant_file(
        project / "c.json",
        license="Apache-2.0",
        description="described",
        creator={"name": "ACME"},
    )

    def body() -> None:
        loom.add_dataset("corpus", croissant="c.json", license_declared="GPL-2.0-only")
        loom.add_validation_dataset("t.txt", croissant="c.json")

    graph = run_graph(project / "out.json", body)
    assert corpus.is_dir()
    assert declared(graph, "corpus") == [(EXPRESSION, "GPL-2.0-only")]
    assert declared(graph, "t.txt") == [(EXPRESSION, "Apache-2.0")]
    package = package_of(graph, "corpus")
    assert (package["software_packageVersion"], package["description"]) == (
        "3",
        "described",
    )
    comment = package["comment"]
    assert "Location: license_declared" in comment
    said = " | Asserter: originator | Basis: declared"
    for field, source in (
        ("version", "corpus/README.md | Kind: card | Location: #/version"),
        ("description", "c.json | Kind: card | Location: #/description"),
    ):
        assert f"{field}: Source: {source}{said}" in comment
    agents = {e["name"] for e in graph if e["type"] == "Agent"}
    assert "ACME" in agents


@pytest.mark.parametrize("value", ["NOASSERTION", "noassertion", " NoAssertion "])
def test_declared_placeholder_is_recorded(project: Path, value: str) -> None:
    """A caller's own ``NOASSERTION`` (any case) is their statement,
    written as the individual; it is not replaced by a source's licence."""
    croissant_file(project / "c.json", license="MIT")
    graph = run_graph(
        project / "out.json",
        lambda: loom.add_dataset("t.txt", croissant="c.json", license_declared=value),
    )
    assert declared(graph, "t.txt") == [("individual", "NOASSERTION")]


def test_a_later_declaration_adds_its_sources(project: Path) -> None:
    """One package per dataset: a repeat declaration's Croissant fills what
    the first did not state, once."""
    croissant_file(project / "c.json", license="MIT")

    def body() -> None:
        loom.add_input_dataset("t.txt")
        loom.add_output_dataset("t.txt", croissant="c.json")

    graph = run_graph(project / "out.json", body)
    assert declared(graph, "t.txt") == [(EXPRESSION, "MIT")]


@pytest.mark.parametrize(
    ("croissant", "match", "code"),
    [
        (
            "https://example.org/c.json",
            "^loom SDK: croissant: must be a local file, not a URL, got",
            "option-invalid",
        ),
        (
            "missing.json",
            "^Croissant document not found: 'missing.json'$",
            "input-not-found",
        ),
        pytest.param(
            "a\x00b.json",
            r"^Croissant document not found: 'a\\x00b.json'$",
            "input-not-found",
            marks=pytest.mark.platform,
        ),
        (
            "bad.json",
            "^FILE=bad.json: not valid JSON for the Croissant document; ",
            "json-malformed",
        ),
        (
            "noname.json",
            "^FILE=noname.json: Croissant document has no name; not read$",
            "dataset-name-missing",
        ),
        (
            "listname.json",
            "^FILE=listname.json: no dataset name: the Croissant name is a value "
            "of type list, not text; not read$",
            "dataset-name-missing",
        ),
        (
            "latin1.json",
            "^FILE=latin1.json: could not read for the Croissant document; not UTF-8: ",
            "file-unreadable/not-utf8",
        ),
        (
            "adir",
            "^FILE=adir: could not read for the Croissant document; "
            "not a regular file$",
            "file-unreadable",
        ),
        (
            "HTTPS://example.org/c.json",
            "must be a local file, not a URL",
            "option-invalid",
        ),
        (
            Path("https://example.org/c.json"),
            "must be a local file, not a URL",
            "option-invalid",
        ),
        (
            "ftp://u:SECRET@h/c.json",
            r"'ftp://\*\*\*:\*\*\*@h/c.json'$",
            "option-invalid",
        ),
    ],
    ids=[
        "url",
        "missing",
        "nul",
        "malformed",
        "no-name",
        "name-not-text",
        "not-utf8",
        "directory",
        "url-upper-case",
        "url-as-path",
        "url-other-scheme-masked",
    ],
)
def test_unreadable_croissant_raises(
    project: Path, croissant: str | Path, match: str, code: str | None
) -> None:
    """A ``croissant=`` the caller named but that cannot be read fails the
    declaration, naming it: nothing is silently dropped, and no network is
    read, whatever the URL's case or a ``Path`` made of it."""
    (project / "bad.json").write_bytes(b"{not json")
    (project / "latin1.json").write_bytes(b'{"name": "caf\xe9"}')
    (project / "adir").mkdir()
    (project / "noname.json").write_text('{"license": "MIT"}', "utf-8")
    (project / "listname.json").write_text('{"name": ["a", "b"]}', "utf-8")
    with patch("urllib.request.urlopen", autospec=True) as urlopen:
        with pytest.raises(ValueError, match=match) as raised:
            with loom.run(project / "out.json"):
                loom.add_dataset("t.txt", croissant=croissant)
    urlopen.assert_not_called()
    assert code_of(raised.value) == code
    assert "SECRET" not in str(raised.value)
    assert not (project / "out.json").exists()


#: A directory mode refusing a look inside: POSIX only.
_POSIX = sys.platform != "win32"


@pytest.mark.platform
@pytest.mark.skipif(not _POSIX, reason="a directory mode: POSIX only")
def test_a_croissant_the_system_hides_names_its_use(project: Path) -> None:
    """A directory above the file refusing a look is ``file-unreadable``
    for the Croissant document, as any read of it is."""
    locked = project / "locked"
    locked.mkdir()
    croissant_file(locked / "c.json", license="MIT")
    locked.chmod(0)
    try:
        if os.access(locked, os.X_OK):
            pytest.skip("the user may search a mode-000 directory (root)")
        with pytest.raises(ValueError) as raised:
            with loom.run(project / "out.json"):
                loom.add_dataset("t.txt", croissant="locked/c.json")
    finally:
        locked.chmod(0o755)
    assert code_of(raised.value) == "file-unreadable"
    assert str(raised.value).startswith(
        "FILE=locked/c.json: could not read for the Croissant document; "
    )


def test_display_controls_are_escaped_with_one_warning(
    project: Path, caplog: pytest.LogCaptureFixture
) -> None:
    croissant_file(project / "c.json", license="Terms\u202e", description="d\u200b")
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        graph = run_graph(
            project / "out.json",
            lambda: loom.add_dataset("t.txt", croissant="c.json"),
        )
    assert declared(graph, "t.txt") == [(TEXT, "Terms\\u202e")]
    assert package_of(graph, "t.txt")["description"] == "d\\u200b"
    (message,) = warnings_of(caplog)
    assert "dataset description" in message and "license " in message


def test_two_runs_give_identical_bytes(project: Path) -> None:
    """Same sources, same fragment, byte for byte (the run's random
    document uuid and clock held)."""
    croissant_file(project / "c.json", license="MIT", version="1")
    dir_dataset(project / "corpus", "license: [other, cc-by-4.0, gfdl]\n")
    fixed = uuid.UUID(int=7)
    outputs: list[bytes] = []
    for index in range(2):
        output = project / f"out{index}.json"
        with patch("pitloom._loom_active_run.uuid4", return_value=fixed):
            with loom.run(
                output,
                creation_metadata=CreationMetadata(
                    creation_datetime="2026-01-01T00:00:00Z"
                ),
            ):
                loom.add_dataset("t.txt", croissant="c.json")
                loom.add_dataset("corpus")
        outputs.append(output.read_bytes())
    assert b"hasDeclaredLicense" in outputs[0]
    assert b"lists several licences" in outputs[0]
    assert outputs[0] == outputs[1]


def test_merged_fragment_keeps_the_licence(project: Path) -> None:
    """A project build merging the run's fragment keeps the dataset's
    declared licence and its provenance."""
    croissant_file(project / "c.json", license="Apache-2.0")
    fragment = project / "frag.json"
    run_graph(fragment, lambda: loom.add_dataset("t.txt", croissant="c.json"))
    exporter = Spdx3JsonExporter()
    merge_fragments(project, [FragmentConfig(path="frag.json")], exporter)
    graph: Graph = json.loads(exporter.to_json())["@graph"]
    assert declared(graph, "t.txt") == [(EXPRESSION, "Apache-2.0")]
