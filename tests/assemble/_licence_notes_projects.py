# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The notes of the rows of projects and packages in
``docs/licence-lists.md``: each whole, and a run of the reader that shows it.

See also: tests/assemble/test_licence_lists_notes.py (the table) and
tests/assemble/_licence_notes_models.py (models and datasets).
"""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from typing import Final

import pytest

from pitloom.assemble import (
    generate_model_sbom,
    generate_project_sbom,
    generate_wheel_sbom,
)
from tests._installed_dependency import (
    BSD,
    MIT,
    OSI,
    install,
    library_graph,
    package_id,
)
from tests._license_graph import dependency_graph, license_targets
from tests._raw_archive import write_raw_zip
from tests._root_licence import (
    APACHE_TEXT,
    MIT_TEXT,
    ROUTES,
    Said,
    Sources,
    graph_of_sbom,
    said,
    write_project,
    write_wheel,
)
from tests.extract.ai_model.gguf_builders import gguf_file

#: A row's kind -> its note, as pinned, and what shows that it is so.
Case = tuple[str, Callable[[Path], None]]

_CLASSIFIERS: Final = (
    f'classifiers = ["{OSI[12:]}MIT License", "{OSI[12:]}ISC License (ISCL)"]\n'
)
_DIFFER: Final = "License-Expression: MIT\nLicense: Apache-2.0\n"


def _said(tmp: Path, sources: Sources, route: str = "directory") -> Said:
    tmp.mkdir(parents=True, exist_ok=True)
    return said(ROUTES[route](tmp, sources))


def _declared(tmp: Path, files: dict[str, bytes], table: str = "") -> list[str]:
    return _said(tmp, Sources(table, "", files)).declared


def _project_files(tmp: Path, files: dict[str, str]) -> list[str]:
    """The licence of a project directory that holds *files* alone."""
    tmp.mkdir()
    for name, text in files.items():
        (tmp / name).write_bytes(text.encode())
    return said(graph_of_sbom(generate_project_sbom(tmp, offline=True))).declared


def _classifier_rule(tmp: Path) -> None:
    both = ["ISC", "MIT"]
    found = _said(tmp / "a", Sources(_CLASSIFIERS))
    assert (found.declared, found.concluded) == (both, [])
    # A field that names all they do replaces them.
    field = 'license = {text = "ISC AND MIT AND Zlib"}\n'
    found = _said(tmp / "b", Sources(field + _CLASSIFIERS))
    assert found.declared == ["ISC AND MIT AND Zlib"]
    poetry = (
        '[build-system]\nrequires = ["poetry-core"]\n'
        'build-backend = "poetry.core.masonry.api"\n'
        '[tool.poetry]\nname = "d"\nversion = "1"\n'
        f'classifiers = ["{OSI[12:]}MIT License"]\n'
    )
    assert _project_files(tmp / "p", {"pyproject.toml": poetry}) == ["MIT"]


def _expression_and_license(tmp: Path) -> None:
    wheel = generate_wheel_sbom(write_wheel(tmp, _DIFFER))
    found = [
        _said(tmp / "s", Sources("", _DIFFER, {}), "sdist"),
        said(graph_of_sbom(wheel)),
    ]
    for one in found:
        assert (one.declared, one.concluded) == (["MIT"], [])
        assert one.conflicts == [["Apache-2.0", "MIT"]]
    for graph in (
        dependency_graph(
            {"License-Expression": "MIT", "License": "Apache-2.0"}, offline=True
        ),
        dependency_graph(None, {"license_expression": "MIT", "license": "Apache-2.0"}),
    ):
        assert license_targets(graph, ("hasDeclaredLicense",)) == ["MIT"]
        assert license_targets(graph, ("hasConcludedLicense",)) == []


def _tables(tmp: Path) -> None:
    assert _declared(tmp / "t", {}, 'license = {text = "MIT"}\n') == ["MIT"]
    table = 'license = {file = "L.txt"}\n'
    assert _declared(tmp / "f", {"L.txt": MIT_TEXT}, table) == ["MIT"]


def _licence_files(tmp: Path) -> None:
    model = tmp / "model"
    model.mkdir(parents=True)
    (model / "m.gguf").write_bytes(gguf_file(0, 0))
    (model / "LICENSE-MIT").write_bytes(MIT_TEXT)
    graph = graph_of_sbom(generate_model_sbom(model))
    assert license_targets(graph, ("hasDeclaredLicense",)) == ["MIT"]
    for name in ("LICENSE.txt", "LICENCE.rst", "COPYING.md", "COPYRIGHT"):
        files = Sources("", "", {name: MIT_TEXT})
        assert _said(tmp / name, files).declared == ["MIT"], name
    assert _declared(tmp / "more", {"LICENSE-MIT": MIT_TEXT}) == ["MIT"]
    assert _declared(tmp / "other", {"LICENSE.pdf": MIT_TEXT}) == []
    both = APACHE_TEXT + b"\n\n" + MIT_TEXT
    assert _declared(tmp / "several", {"LICENSE": both}) == []
    own = Sources("", "", {"LICENSE": MIT_TEXT})
    assert _said(tmp / "sdist", own, "sdist").declared == ["MIT"]
    info = "demo-1.0.dist-info"
    wheel = write_raw_zip(
        tmp / "demo-1.0-py3-none-any.whl",
        {
            "LICENSE": MIT_TEXT,
            f"{info}/METADATA": b"Metadata-Version: 2.4\nName: demo\n"
            b"Version: 1.0\nLicense-File: LICENSE\n",
            f"{info}/WHEEL": b"Wheel-Version: 1.0\n",
            f"{info}/RECORD": b"",
            f"{info}/licenses/LICENSE": MIT_TEXT,
        },
    )
    assert said(graph_of_sbom(generate_wheel_sbom(wheel))).declared == ["MIT"]


def _dependency(
    tmp: Path, headers: str, files: dict[str, bytes], *, read_files: bool = False
) -> list[str]:
    """What is declared of a dependency of *headers* whose ``.dist-info``
    holds *files*, *read_files* the ``read-dependency-license-files``."""
    tmp.mkdir()
    with pytest.MonkeyPatch.context() as patch:
        patch.syspath_prepend(str(install(tmp / "site", headers, files)))
        graph = library_graph(tmp, read_files=read_files)
    return said(graph, package_id(graph)).declared


def _dependency_files(tmp: Path) -> None:
    held = {"licenses/LICENSE": MIT_TEXT}
    cases: list[tuple[str, dict[str, bytes], list[str]]] = [
        ("", held, ["MIT"]),  # no licence in the metadata
        ("License: see the file\n", held, ["MIT"]),
        ("License-Expression: Apache-2.0\n", held, ["Apache-2.0"]),
        ("License: Apache-2.0\n", held, ["Apache-2.0"]),
        (BSD + MIT, {"licenses/LICENSE": APACHE_TEXT},
         ["Apache-2.0", "BSD License", "MIT"]),
        (MIT + "Classifier: License :: Other/Proprietary License\n",
         {"licenses/LICENSE": APACHE_TEXT},
         ["Apache-2.0", "MIT", "Other/Proprietary License"]),
        (MIT + OSI + "ISC License (ISCL)\n", {"licenses/LICENSE": APACHE_TEXT},
         ["ISC", "MIT"]),
        ("", {"LICENSE": MIT_TEXT}, ["MIT"]),  # no License-File header
        ("", {"LICENSE-MIT": MIT_TEXT}, ["MIT"]),
        ("", {"licenses/NOTICE": MIT_TEXT}, []),
        ("", {"licenses/vendor/LICENSE": MIT_TEXT}, []),
    ]  # fmt: skip
    for number, (headers, files, declared) in enumerate(cases):
        assert _dependency(tmp / str(number), headers, files) == declared, number
    stated = "License-Expression: Apache-2.0\n"
    found = _dependency(tmp / "always", stated, held, read_files=True)
    assert found == ["Apache-2.0", "MIT"]


def _citation(tmp: Path) -> None:
    for number, (value, declared) in enumerate(
        [
            ("MIT", ["MIT"]),
            ("MIT OR ISC", []),
            ("MIT, ISC", []),
            ("\n- MIT OR ISC\n- Apache-2.0", ["Apache-2.0 OR ISC OR MIT"]),
        ]
    ):
        files = {"CITATION.cff": f"license: {value}\n".encode()}
        assert _said(tmp / str(number), Sources("", "", files)).declared == declared


def _codemeta(tmp: Path) -> None:
    for number, (value, declared) in enumerate(
        [
            ("MIT", ["MIT"]),
            ("https://opensource.org/licenses/MIT", ["MIT"]),
            ("https://spdx.org/licenses/MIT", ["MIT"]),
            ("MIT OR ISC", []),
            ("MIT, ISC", []),
            (["MIT"], []),
            ({"@id": "https://spdx.org/licenses/MIT"}, []),
        ]
    ):
        files = {"codemeta.json": json.dumps({"license": value}).encode()}
        found = _said(tmp / str(number), Sources("", "", files))
        assert found.declared == declared, value


def _file_tags(tmp: Path) -> None:
    root = write_project(tmp / "d", Sources())
    for name, ids in (("__init__", ("MIT", "ISC")), ("other", ("Zlib",))):
        tags = "".join(f"# SPDX-License-Identifier: {i}\n" for i in ids)
        (root / "demo" / f"{name}.py").write_bytes(tags.encode())
    graph = graph_of_sbom(generate_project_sbom(root, offline=True))
    found = {
        e["name"]: said(graph, e["spdxId"]).declared
        for e in graph
        if e["type"] == "software_File" and e["name"].endswith(".py")
    }
    assert found == {"demo/__init__.py": ["MIT"], "demo/other.py": ["Zlib"]}


def _slash(tmp: Path) -> None:
    def text(value: str) -> str:
        return f'license = {{text = "{value}"}}\n'

    assert _declared(tmp / "id", {}, text("MIT/Apache-2.0")) == ["Apache-2.0 OR MIT"]
    for number, value in enumerate(["mit/apache-2.0", "MIT/Foo"]):
        assert _declared(tmp / str(number), {}, text(value)) == [value]
    cff = [
        ("MIT/Apache-2.0", ["Apache-2.0 OR MIT"]),
        ("MIT/Foo", []),
        ("mit/apache-2.0", []),
        ("\n- mit/apache-2.0", ["mit/apache-2.0"]),
    ]
    for number, (value, declared) in enumerate(cff):
        data = f"license: {value}\n".encode()
        assert _declared(tmp / f"c{number}", {"CITATION.cff": data}) == declared, value
    for number, (value, declared) in enumerate(
        [("MIT/Foo", ["MIT/Foo"]), ("MIT/Apache License", [])]
    ):
        data = json.dumps({"license": value}).encode()
        assert _declared(tmp / f"j{number}", {"codemeta.json": data}) == declared, value


CASES: Final[dict[str, Case]] = {
    "trove-classifiers": (
        "beside a licence field, [one rule]"
        "(licence-decision-rules.md#a-licence-field-and-classifiers) says which "
        "are declared; Poetry's `tool.poetry.classifiers` too",
        _classifier_rule,
    ),
    "core-metadata-license": (
        "the specification tells tools to ignore `License` beside a "
        "`License-Expression`; Pitloom compares the two instead (its own rule): "
        "two that differ are a conflict, and none is concluded",
        _expression_and_license,
    ),
    "project-license": ("its `text` and `file` tables are read too", _tables),
    "licence-files": (
        "read in a project directory, an sdist, a wheel, a local model's folder "
        "and a Hub model's repository; also with more in the name "
        "(`LICENSE.txt`, `LICENSE-MIT`): see "
        "[its names](licence-files.md#names-of-licence-files). A file that "
        "holds the texts of several licences gives none",
        _licence_files,
    ),
    "dependency-licence-files": (
        "read beside what its metadata states; with "
        "[`read-dependency-license-files`]"
        "(licence-decision-rules.md#what-pitloom-concludes-for-a-dependency) off, "
        "only when that is no SPDX licence or expression, or one of several "
        "classifiers names only a [family]"
        "(metadata-provenance-licences.md#families-of-licences) (`BSD License`) "
        "or is `Other/Proprietary License`; "
        "without the header, files named as those of a project; a `NOTICE` and "
        "the licences of bundled code are left out",
        _dependency_files,
    ),
    "citation-cff": (
        "write each as an SPDX id: an expression is read only as an item of a "
        "list, and licences with commas outside a list are not read",
        _citation,
    ),
    "codemeta-json": (
        "write an SPDX id, or an address: a licence's known address, or one "
        "whose last part is the id. An expression, licences with commas, and an "
        "object or a list as `license` are not read",
        _codemeta,
    ),
    "spdx-license-identifier": ("the first tag of each file, for that file",
                                _file_tags),
    "slash-in-one-value": (
        "when each part is an SPDX id, in the spelling of the SPDX License List "
        "(`mit/apache-2.0` is not); else the value is not split: it stays one "
        "licence text, but `CITATION.cff` outside a list, and `codemeta.json` "
        "when a part is of several words, do not read it",
        _slash,
    ),
}  # fmt: skip
