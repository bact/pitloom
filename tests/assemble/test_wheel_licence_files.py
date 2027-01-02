# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What a wheel's own licence files say of its licence, beside its
``METADATA``: which files count, by folder and by name.

See also: test_root_licences.py (the rule that every project route shares, a
wheel's among them).
"""

from __future__ import annotations

import zipfile
from collections.abc import Mapping
from pathlib import Path

import pytest

from pitloom.assemble import generate_wheel_sbom
from pitloom.core.config import PitloomConfig
from pitloom.core.creation import CreationMetadata
from pitloom.embed import embed_wheel_sbom
from pitloom.logging_config import CODE_ATTR
from tests._lfs import lfs_pointer_bytes
from tests._licence_outcomes import outcomes_of
from tests._raw_archive import write_raw_zip
from tests._root_licence import (
    APACHE_TEXT,
    MIT_TEXT,
    Said,
    Sources,
    graph_of_sbom,
    main_package,
    said,
    write_project,
)

pytestmark = [pytest.mark.platform, pytest.mark.usefixtures("licenseid_db_path")]

_MIT = "License-Expression: MIT\n"
_INFO = "demo-1.0.dist-info/"


def _wheel(tmp: Path, headers: str, files: Mapping[str, bytes]) -> Path:
    """A wheel with *headers* in its ``METADATA`` and *files* in its
    ``.dist-info``."""
    head = f"Metadata-Version: 2.4\nName: demo\nVersion: 1.0\n{headers}"
    members = {"METADATA": head.encode(), "RECORD": b"", **files}
    members["WHEEL"] = b"Wheel-Version: 1.0\nTag: py3-none-any\n"
    return write_raw_zip(
        tmp / "demo-1.0-py3-none-any.whl",
        {f"{_INFO}{name}": data for name, data in members.items()},
    )


def _said(wheel: Path) -> Said:
    return said(graph_of_sbom(generate_wheel_sbom(wheel, offline=True)))


def _listed(*names: str) -> str:
    return "".join(f"License-File: {name}\n" for name in names)


@pytest.mark.parametrize(
    ("headers", "files", "declared"),
    [
        ("", {"licenses/LICENSE": MIT_TEXT}, ["MIT"]),
        ("", {"LICENSE": MIT_TEXT}, ["MIT"]),
        ("", {"licenses/LICENSE": MIT_TEXT, "LICENSE": APACHE_TEXT}, ["MIT"]),
        (_listed("legal.txt"), {"licenses/legal.txt": MIT_TEXT}, ["MIT"]),
        (_listed("legal.txt"), {"legal.txt": MIT_TEXT}, ["MIT"]),
        ("", {"licenses/legal.txt": MIT_TEXT}, []),
        (_listed("x/legal.txt"), {"licenses/x/legal.txt": MIT_TEXT}, []),
        (_listed("x/LICENSE"), {"licenses/x/LICENSE": MIT_TEXT}, []),
        (_listed("NOTICE"), {"licenses/NOTICE": MIT_TEXT}, []),
        (_listed("third_party.txt"), {"licenses/third_party.txt": MIT_TEXT}, []),
        (_listed("a.png.license"), {"licenses/a.png.license": MIT_TEXT}, []),
        (_listed("LICENSE"), {}, []),
        # names that differ in case in one folder are two files, and a file of no
        # licence name is one only as listed; in two folders they are one name
        (
            _listed("legal.txt"),
            {"licenses/legal.txt": MIT_TEXT, "licenses/LEGAL.TXT": b"x"},
            ["MIT"],
        ),
        (
            _listed("License.txt"),
            {"licenses/License.txt": MIT_TEXT, "licenses/LICENSE.TXT": APACHE_TEXT},
            ["Apache-2.0", "MIT"],
        ),
        ("", {"licenses/license": MIT_TEXT, "LICENSE": APACHE_TEXT}, ["MIT"]),
        (_listed("METADATA") + "\n" + APACHE_TEXT.decode(), {}, []),
    ],
    ids=[
        "licenses-folder",
        "dist-info",
        "one-name-in-both",
        "listed",
        "listed-in-dist-info",
        "not-listed",
        "listed-below",
        "licence-name-below",
        "notice",
        "third-party",
        "of-one-file",
        "listed-absent",
        "listed-and-another-case",
        "plain-name-and-another-case",
        "another-case-in-both",
        "its-own-metadata",
    ],
)
def test_which_files_of_a_wheel_state_its_licence(
    tmp_path: Path, headers: str, files: Mapping[str, bytes], declared: list[str]
) -> None:
    found = _said(_wheel(tmp_path, headers, files))
    concluded = declared if len(declared) == 1 else []
    assert (found.declared, found.concluded) == (declared, concluded)


_LINK = 0o120777 << 16


@pytest.mark.parametrize(
    ("data", "link", "declared", "reason"),
    [
        (b"LICENSE.real", True, ["MIT"], None),
        (b"gone", True, [], "file-unreadable"),
        (b"../../../x", True, [], "outside-project"),
        (b"..", True, [], None),
        (lfs_pointer_bytes(MIT_TEXT), False, [], "lfs-pointer"),
    ],
    ids=["link", "dangling", "outside", "to-a-folder", "pointer"],
)
def test_a_member_that_is_not_the_text_itself(
    tmp_path: Path,
    data: bytes,
    link: bool,
    declared: list[str],
    reason: str | None,
) -> None:
    """A link is the file it leads to; the words of a link's target, or of a
    pointer, are no licence. The same name in ``.dist-info`` is read instead."""
    files = {"licenses/LICENSE.real": MIT_TEXT} if declared else {}
    wheel = _wheel(tmp_path, "", files)
    with zipfile.ZipFile(wheel, "a") as archive:
        info = zipfile.ZipInfo(f"{_INFO}licenses/LICENSE")
        info.create_system = 3
        info.external_attr = _LINK if link else 0
        archive.writestr(info, data)
    graph = graph_of_sbom(generate_wheel_sbom(wheel, offline=True))
    assert said(graph).declared == declared
    records = outcomes_of(graph, main_package(graph))
    assert [f"Reason: {reason} |" in one for one in records] == [True] * bool(reason)
    with zipfile.ZipFile(wheel, "a") as archive:
        archive.writestr(zipfile.ZipInfo(f"{_INFO}LICENSE"), MIT_TEXT)
    assert _said(wheel).declared == ["MIT"]


def test_a_listed_citation_file_is_read_by_its_field(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    files = {"licenses/CITATION.cff": b"cff-version: 1.2.0\nlicense: ISC\n"}
    found = _said(_wheel(tmp_path, _listed("CITATION.cff"), files))
    assert (found.declared, found.concluded) == (["ISC"], ["ISC"])
    assert "CITATION.cff" not in capsys.readouterr().err


def test_a_file_that_differs_leaves_the_licence_open(tmp_path: Path) -> None:
    found = _said(_wheel(tmp_path, _MIT, {"licenses/LICENSE": APACHE_TEXT}))
    assert found.declared == ["Apache-2.0", "MIT"]
    assert found.concluded == []
    assert found.conflicts == [["Apache-2.0", "MIT"]]


@pytest.mark.parametrize("names", [("LICENSE-MIT", "LICENSE-APACHE"), ("LICENSE",)])
def test_the_texts_of_one_expression_agree(
    tmp_path: Path, names: tuple[str, ...]
) -> None:
    texts = dict(zip(names, (MIT_TEXT, APACHE_TEXT), strict=False))
    files = {f"licenses/{name}": text for name, text in texts.items()}
    headers = "License-Expression: MIT OR Apache-2.0\n"
    found = _said(_wheel(tmp_path, headers, files))
    assert found.concluded == ["Apache-2.0 OR MIT"]
    assert not found.conflicts


def test_a_placeholder_gives_way_to_the_file(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    wheel = _wheel(tmp_path, "License: UNKNOWN\n", {"licenses/LICENSE": MIT_TEXT})
    assert _said(wheel).concluded == ["MIT"]
    err = capsys.readouterr().err
    assert "INFO: ARCHIVE=" in err
    assert "stated as the placeholder 'UNKNOWN' in METADATA" in err


def test_the_file_of_the_wheel_and_of_its_project_are_one_licence(
    tmp_path: Path,
) -> None:
    """Embedding again gives the same SBOM."""
    root = write_project(tmp_path / "d", Sources(files={"LICENSE": MIT_TEXT}))
    wheel = _wheel(tmp_path, "", {"licenses/LICENSE": MIT_TEXT})
    when = "2026-01-02T03:04:05Z"
    texts = []
    for _ in range(2):
        config = PitloomConfig(offline=True)
        meta = CreationMetadata(creation_datetime=when)
        texts.append(
            embed_wheel_sbom(
                wheel, project_dir=root, pitloom_config=config, creation_metadata=meta
            )[2]
        )
    found = said(graph_of_sbom(texts[0]))
    assert (found.declared, found.concluded) == (["MIT"], ["MIT"])
    assert not found.conflicts
    assert texts[0] == texts[1]


@pytest.mark.parametrize("headers", ["", "License-Expression: ISC\n"])
@pytest.mark.parametrize(
    ("text", "codes"),
    [
        (MIT_TEXT + b"\n\n" + APACHE_TEXT, ["license-ambiguous/several-texts"]),
        (
            MIT_TEXT.replace(b"free of charge", b"for a small fee"),
            ["license-ambiguous/near-miss"],
        ),
    ],
    ids=["several-texts", "near-miss"],
)
def test_the_file_of_a_wheel_and_of_its_project_is_said_once(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    headers: str,
    text: bytes,
    codes: list[str],
) -> None:
    root = write_project(tmp_path / "d", Sources(files={"LICENSE": text}))
    wheel = _wheel(tmp_path, headers, {"licenses/LICENSE": text})
    sbom = embed_wheel_sbom(
        wheel, project_dir=root, pitloom_config=PitloomConfig(offline=True)
    )[2]
    warned = [r for r in caplog.records if r.levelname == "WARNING"]
    assert [getattr(r, CODE_ATTR, "") for r in warned] == codes
    (conflict,) = said(graph_of_sbom(sbom)).conflicts or [[]]
    assert len(conflict) == len(set(conflict))


def test_a_field_of_the_project_is_another_statement(tmp_path: Path) -> None:
    """The ``CITATION.cff`` of the project says the word that the wheel's file
    holds: two sources agree."""
    files = {"LICENSE": b"MIT\n", "CITATION.cff": b"license: MIT\n"}
    root = write_project(tmp_path / "d", Sources(files=files))
    wheel = _wheel(tmp_path, "", {"licenses/LICENSE": b"MIT\n"})
    sbom = embed_wheel_sbom(
        wheel, project_dir=root, pitloom_config=PitloomConfig(offline=True)
    )[2]
    found = said(graph_of_sbom(sbom))
    assert (found.concluded, found.rule) == (["MIT"], "statements-agree")
