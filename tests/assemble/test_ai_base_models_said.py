# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What the lineage says of base models a fold cannot merge as stated: a
statement of no page whose own page names several releases (no tie,
said once as shared), a locator of a statement naming several releases
that none of them takes (owner ruling R-07), and a card's local path, of
any platform's spelling and as stated, beside a GGUF entry (owner ruling
R-03).

See also: :mod:`tests.assemble.test_ai_base_models_several` (the fold's
other lines), :mod:`tests.core.test_base_model_fold` (the fold) and
:mod:`tests.core.test_base_model_path` (the entry gguf-py writes).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
import logging
import sys
from pathlib import Path

import pytest

from pitloom import __main__
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.base_model_display import BaseDetail
from pitloom.core.credential_policy import fingerprint
from pitloom.export.spdx3_json import Spdx3JsonExporter
from tests._author_routes import isolate

from ._base_lineage import gguf_with_bases, lineage, said, stub_packages, stubs

pytestmark = pytest.mark.platform  # files written and read

_HUB = "https://huggingface.co"
_SHARED = "model-field-conflict/base-model-spelling"
_TIE = "model-field-conflict/base-model-tie"
_PATH = "model-field-conflict/base-model-path"


def _model(stated: list[tuple[str, BaseDetail | None]]) -> AiModelMetadata:
    return AiModelMetadata(
        name="acme/model",
        base_models=[text for text, _ in stated],
        base_model_details={i: d for i, (_, d) in enumerate(stated) if d},
    )


def _drawn(exporter: Spdx3JsonExporter) -> list[str]:
    """The base model packages *exporter* holds, by name, sorted."""
    return [name for name in stubs(exporter) if name != "acme/model"]


def _loom(monkeypatch: pytest.MonkeyPatch, *argv: str) -> None:
    monkeypatch.setattr(sys, "argv", ["loom", *argv])
    assert __main__.main() == 0


def _base_names(path: Path) -> list[str]:
    graph = json.loads(path.read_text("utf-8"))["@graph"]
    return sorted(
        e["name"]
        for e in graph
        if e.get("type") == "ai_AIPackage" and e.get("name") != "acme/model"
    )


def test_a_tie_whose_own_page_names_two_releases_is_said_as_shared(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """The review's GGUF file: ``Llama`` of no page joins the page
    ``a/llama``, whose two releases it then names: no tie is said, the
    model is drawn (it raised ``KeyError`` before)."""
    isolate(tmp_path, monkeypatch)
    pages = [{"name": "Llama", "url": f"{_HUB}/{o}/llama"} for o in "abc"]
    releases = [
        {"name": "Llama", "version": v, "url": f"{_HUB}/a/llama"} for v in ("v1", "v2")
    ]
    gguf_with_bases(tmp_path, "acme/model", [{"name": "Llama"}, *pages, *releases])
    caplog.set_level(logging.INFO, logger="pitloom")
    _loom(monkeypatch, "model", "m.gguf", "-o", "m.json")
    assert _base_names(tmp_path / "m.json") == ["Llama"] * 4
    assert not said(caplog, _TIE)
    assert [line.split(": ", 1)[1] for line in said(caplog, _SHARED)] == [
        "base model Llama (from m.gguf) names each of Llama (version v1), "
        "Llama (version v2); no package of its own"
    ]


_V12 = [("Llama", BaseDetail(True, v, "Meta")) for v in ("v1", "v2")]
_OTHER = "https://e.org/other/llama"
_BARE = [("Llama", BaseDetail(True, v)) for v in ("v1", "v2")]


@pytest.mark.parametrize(
    ("stated", "lines"),
    [
        (
            [*_V12, ("meta/llama", None)]
            + [("Llama", BaseDetail(True, None, "Meta", _OTHER))],
            [
                f"base model Llama at {_OTHER} (from acme/model) names each of "
                "Llama (version v1, organization Meta), Llama (version v2, "
                "organization Meta); no package of its own, and its locator is "
                f"on none: they take the one of meta/llama at {_HUB}/meta/llama",
                "base model meta/llama (from acme/model) names each of Llama "
                "(version v1, organization Meta), Llama (version v2, "
                "organization Meta); no package of its own",
            ],
        ),
        (
            [*_BARE, ("Llama", None)]
            + [("Llama", BaseDetail(True, url=f"{_HUB}/{o}/llama")) for o in "abc"],
            [
                f"base model Llama at {_HUB}/{o}/llama (from acme/model) names "
                "each of Llama (version v1), Llama (version v2); no package of "
                f"its own, and its locator is on none: they take the one of "
                f"Llama at {_HUB}/Llama"
                for o in "abc"
            ]
            + [
                "base model Llama (from acme/model) names each of Llama "
                "(version v1), Llama (version v2); no package of its own"
            ],
        ),
    ],
    ids=["card-id-and-entry", "bare-card-text-and-three-entries"],
)
def test_a_locator_no_release_takes_is_said_with_the_one_taken(
    stated: list[tuple[str, BaseDetail | None]],
    lines: list[str],
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Owner ruling R-07: each release takes the locator of the statement
    naming a package best; each other statement's is said, at its
    locator, with the one taken: none is dropped silently."""
    caplog.set_level(logging.INFO, logger="pitloom")
    lineage(_model(stated))
    assert sorted(line.split(": ", 1)[1] for line in said(caplog, _SHARED)) == sorted(
        lines
    )


def test_a_card_path_is_read_as_gguf_py_reads_it(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """``gguf-py`` writes ``./M`` from the card's `` ./m`` (it does not strip
    the text): the two are one base model, the card's text recorded as
    stated, its white space kept, and compared stripped."""
    isolate(tmp_path, monkeypatch)
    gguf_with_bases(tmp_path, "acme/model", [{"name": "./M"}])
    front = '---\nbase_model: " ./m"\n---\n'
    (tmp_path / "README.md").write_text(front, "utf-8")
    caplog.set_level(logging.INFO, logger="pitloom")
    _loom(monkeypatch, "model", "m.gguf", "--enrich", "-o", "m.json")
    assert _base_names(tmp_path / "m.json") == ["./M"]
    assert not said(caplog, _PATH)


@pytest.mark.parametrize(
    ("text", "entry"),
    [
        (".\\m", (".\\M", None, None)),
        ("..\\org\\m", ("..\\Org\\M", None, None)),
        ("C:/x/m", ("X/M", "C:", f"{_HUB}/C:/x/m")),
        ("~user/m", ("M", "~User", f"{_HUB}/~user/m")),
        ("file:x/m", ("M", "File:X", f"{_HUB}/file:x/m")),
        ("\\\\srv\\share\\m", ("\\\\Srv\\Share\\M", None, None)),
    ],
    ids=["dot", "dot-dot", "drive", "user-home", "file-url", "unc"],
)
def test_a_local_path_of_any_platform_joins_its_entry(
    text: str,
    entry: tuple[str, str | None, str | None],
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Owner ruling R-03, for a Windows path, ``~user/`` and a ``file:``
    URL too: one package with the entry ``gguf-py`` writes from it (each
    entry as gguf 0.19.0 writes it), named by the entry; beside another
    entry, a base model of its own, said."""
    name, organization, repo_url = entry
    written = BaseDetail(
        True, None, organization, repo=repo_url is not None, repo_url=repo_url
    )
    caplog.set_level(logging.INFO, logger="pitloom")
    _, exporter = lineage(_model([(text, None), (name, written)]))
    assert _drawn(exporter) == [name]
    assert not said(caplog, _PATH)
    _, exporter = lineage(_model([(text, None), ("Other", BaseDetail(True))]))
    assert len(_drawn(exporter)) == 2
    assert len(said(caplog, _PATH)) == 1


def test_a_path_whose_entry_is_two_releases_is_its_own(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Owner ruling R-03 (2026-12-21): ``./llama`` beside the releases
    ``Llama`` v1 and v2 joins neither and names neither: a base model of its
    own, said with the count."""
    caplog.set_level(logging.INFO, logger="pitloom")
    releases = [("Llama", BaseDetail(True, v)) for v in ("v1", "v2")]
    _, exporter = lineage(_model([("./llama", None), *releases]))
    assert _drawn(exporter) == ["./llama", "Llama", "Llama"]
    assert not said(caplog, _SHARED)
    assert [line.split(": ", 1)[1] for line in said(caplog, _PATH)] == [
        "base model ./llama (from acme/model) is a local path; 2 GGUF entries "
        "are the one gguf-py writes from it, so a base model of its own"
    ]


def test_no_code_or_model_key_value_is_written(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Owner ruling R-05 (2026-12-21): a ``code`` or ``model_key`` value is
    masked in the locator a card's URL or a GGUF entry's ``url`` gives, and
    in every line said of them."""
    caplog.set_level(logging.INFO, logger="pitloom")
    stated: list[tuple[str, BaseDetail | None]] = [
        ("https://e.org/get?code=SECRETA&model_key=SECRETB", None),
        ("https://e.org/get?code=SECRETC&model_key=SECRETD", None),
        ("Llama", BaseDetail(True, url="https://e.org/l?modelKey=SECRETE")),
    ]
    _, exporter = lineage(_model(stated))
    locators = [
        str(loc)
        for package in stub_packages(exporter)
        for ref in package.externalRef
        for loc in getattr(ref, "locator", [])
    ]
    assert sorted(locators) == [
        "https://e.org/get?code=***&model_key=***",
        "https://e.org/l?modelKey=***",
    ]
    assert caplog.records
    assert not any("SECRET" in r.getMessage() for r in caplog.records)


@pytest.mark.parametrize(
    "card", [["./m", " ./m"], [" ./m", "./m"], ["./m ", "./m", "~user/m"]]
)
def test_a_padded_path_is_one_statement_in_any_order(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    card: list[str],
) -> None:
    """A path and the same path with white space around it are one
    statement: it joins the entry one spelling gives (``./M`` from
    `` ./m``), whatever the card's order, and is not said kept apart."""
    isolate(tmp_path, monkeypatch)
    gguf_with_bases(tmp_path, "acme/model", [{"name": "./M"}])
    front = f"---\nbase_model: {json.dumps(card)}\n---\n"
    (tmp_path / "README.md").write_text(front, "utf-8")
    caplog.set_level(logging.INFO, logger="pitloom")
    _loom(monkeypatch, "model", "m.gguf", "--enrich", "-o", "m.json")
    names = _base_names(tmp_path / "m.json")
    assert names == (["./M", "~user/m"] if "~user/m" in card else ["./M"])
    lines = said(caplog, _PATH)
    assert all("~user/m" in line for line in lines)


def test_a_path_drawn_with_a_display_name_is_not_said_apart(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A display name spelt as the path joins it by its spelling: one
    package, so no line says the path is a base model of its own."""
    caplog.set_level(logging.INFO, logger="pitloom")
    _, exporter = lineage(_model([("./llama", None), ("./llama", BaseDetail(True))]))
    assert _drawn(exporter) == ["./llama"]
    assert not said(caplog, _PATH)


def test_a_masked_locator_is_said_masked_in_the_sbom(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Owner ruling R-05 (2026-12-21): the credential line for a base
    model's locator whose ``code`` and ``model_key`` values are masked says
    they are masked in the SBOM, once per locator, not that the SBOM states
    them as written."""
    stated: list[tuple[str, BaseDetail | None]] = [
        ("https://e.org/get?code=SECRETA&model_key=SECRETB", None),
        ("https://e.org/get?code=SECRETC&model_key=SECRETD", None),
    ]
    _, exporter = lineage(_model(stated))
    caplog.clear()
    caplog.set_level(logging.INFO, logger="pitloom")
    assert "SECRET" not in exporter.to_json()
    assert len(said(caplog, "credentials-unsafe/masked")) == 1
    assert not said(caplog, "credentials-unsafe")


@pytest.mark.parametrize("prose", [False, True], ids=["values", "prose"])
def test_a_locator_also_written_unmasked_keeps_the_written_line(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    prose: bool,
) -> None:
    """The enrichment's ``changes`` annotation states the card's value masked
    as the locator is; a description holding the URL states it as read: the
    URL is then said as written, never as masked too."""
    isolate(tmp_path, monkeypatch)
    url = "https://e.org/get?code=SECRETA"
    about = f"Made from {url} by hand." if prose else ""
    gguf_with_bases(tmp_path, "acme/model", [], description=about)
    front = f"---\nbase_model: {url}\n---\n"
    (tmp_path / "README.md").write_text(front, "utf-8")
    caplog.set_level(logging.INFO, logger="pitloom")
    _loom(monkeypatch, "model", "m.gguf", "--enrich", "-o", "m.json")
    assert ("code=SECRETA" in (tmp_path / "m.json").read_text("utf-8")) is prose
    assert len(said(caplog, "credentials-unsafe")) == int(prose)
    assert len(said(caplog, "credentials-unsafe/masked")) == int(not prose)


def test_a_path_beside_a_hub_entry_says_why_it_is_its_own(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Owner ruling R-03 (2026-12-21): a GGUF entry at a Hub page (no
    display name) is none ``gguf-py`` writes from ``./other``: the path is
    a base model of its own, said once, as beside a display name."""
    caplog.set_level(logging.INFO, logger="pitloom")
    hub = BaseDetail(False, "v1", "Org", repo=True)
    stated: list[tuple[str, BaseDetail | None]] = [
        ("./other", None),
        ("./other", None),
        ("org/llama-v1", hub),
    ]
    _, exporter = lineage(_model(stated))
    assert _drawn(exporter) == ["./other", "org/llama-v1"]
    assert [line.split(": ", 1)[1] for line in said(caplog, _PATH)] == [
        "base model ./other (from acme/model) is a local path; no GGUF entry "
        "is the one gguf-py writes from it, so a base model of its own"
    ]


_CODE = "https://e.org/m?code="


@pytest.mark.parametrize(
    ("stated", "code"),
    [
        ([(f"{_CODE}{v}", None) for v in ("A1", "B2", "C3", "D4")], _SHARED),
        (
            [
                *(
                    (f"{_CODE}A1", BaseDetail(False, v, repo=True))
                    for v in ("v1", "v2")
                ),
                (f"{_CODE}B2", None),
                (f"{_CODE}C3", None),
            ],
            _SHARED,
        ),
        (
            [("./m?code=A1", None), ("./m?code=B2", None), ("M", BaseDetail(True))],
            _PATH,
        ),
    ],
    ids=["spelling", "shared", "path"],
)
def test_texts_that_differ_only_in_a_masked_value_say_one_line(
    caplog: pytest.LogCaptureFixture,
    stated: list[tuple[str, BaseDetail | None]],
    code: str,
) -> None:
    """Statements that differ only in a ``code`` value would say one line
    word for word: each line is said once per text as it shows it."""
    caplog.set_level(logging.INFO, logger="pitloom")
    lineage(_model(stated))
    lines = said(caplog, code)
    assert len(lines) == 1
    assert "***" in lines[0]
    assert not any(v in lines[0] for v in ("A1", "B2", "C3", "D4"))


@pytest.mark.parametrize(
    "card",
    ["https://e.org/m?code=SECRETA&token=T0K", "https://u:pw@e.org/m?code=SECRETA"],
    ids=["token", "password"],
)
def test_a_url_s_one_fingerprint_accepts_its_locator(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    card: str,
) -> None:
    """A card URL holding a token besides its ``code`` is accepted by the
    fingerprint of the URL as the source writes it, in the ``refuse``
    mode: its locator is that URL, not a second value of its own."""
    isolate(tmp_path, monkeypatch)
    gguf_with_bases(tmp_path, "acme/model", [])
    (tmp_path / "README.md").write_text(
        f"---\nbase_model: {json.dumps(card)}\n---\n", "utf-8"
    )
    caplog.set_level(logging.INFO, logger="pitloom")
    accept = fingerprint(card)
    _loom(
        monkeypatch,
        *("model", "m.gguf", "--enrich", "-o", "m.json", "--refuse-url-credentials"),
        *("--accept-url-credential", accept),
    )
    assert len(said(caplog, "credentials-unsafe/accepted")) == 1
    assert not said(caplog, "credentials-unsafe/refused")
    assert card in (tmp_path / "m.json").read_text("utf-8")
