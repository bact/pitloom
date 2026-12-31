# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The rows of the table of licence lists for the fields Pitloom knows, of
projects and packages: the ones it reads, and the ones it leaves unread.

A quotation is verbatim, from the page its row names, read on the row's day.
A field that names a licence and holds one value has a row too (``one``), so
that the table answers for it.

See also: :mod:`pitloom.core.licence_list` (the public names),
:mod:`pitloom.core._licence_list_models` (AI models and datasets) and
:mod:`pitloom.core._licence_list_planned` (formats not read yet).
"""

from __future__ import annotations

from typing import Final

from pitloom.core._licence_list_models import MODEL_ROWS
from pitloom.core._licence_list_planned import PLANNED_ROWS
from pitloom.core._licence_list_types import (
    FIRST,
    NOT_READ,
    ONE,
    OR,
    SEPARATE,
    UNSTATED,
    ListReading,
    Spec,
)

_READ_ON: Final = "2026-12-24"
_OPEN: Final = "as before the table; the owner has not ruled"
_NO_SPEC: Final = "There is no official specification"

_CORE_METADATA: Final = (
    "https://packaging.python.org/en/latest/specifications/core-metadata/"
)
_PYPROJECT: Final = (
    "https://packaging.python.org/en/latest/specifications/pyproject-toml/"
)
_SETUPTOOLS: Final = "https://setuptools.pypa.io/en/latest/references/keywords.html"
_CFF: Final = (
    "https://github.com/citation-file-format/citation-file-format/"
    "blob/1.2.0/schema-guide.md"
)

_PYTHON_ROWS: Final = (
    ListReading(
        kind="trove-classifiers",
        source="Python classifiers (Trove)",
        field="License ::",
        reading=UNSTATED,
        applied=UNSTATED,
        note="beside a licence field, [one rule]"
        "(licence-decision-rules.md#a-licence-field-and-classifiers) says which "
        "are declared; Poetry's `tool.poetry.classifiers` too",
        spec=Spec(
            title="Core metadata specifications",
            url=_CORE_METADATA + "#classifier-multiple-use",
            read=_READ_ON,
            words="Each entry is a string giving a single classification value for "
            "the distribution.",
            version="2.6",
        ),
        reader="pitloom.extract._license_root.read_root_licences",
    ),
    ListReading(
        kind="core-metadata-license-expression",
        source="Core Metadata (PKG-INFO, METADATA), PyPI record",
        field="License-Expression",
        reading=ONE,
        applied=ONE,
        item_expression=True,
        spec=Spec(
            title="Core metadata specifications",
            url=_CORE_METADATA + "#license-expression",
            read=_READ_ON,
            words="Text string that is a valid SPDX license expression ...",
            version="2.6",
        ),
        reader="pitloom.extract._core_metadata_license.core_metadata_licences",
    ),
    ListReading(
        kind="core-metadata-license",
        source="Core Metadata (PKG-INFO, METADATA), PyPI record",
        field="License",
        reading=ONE,
        applied=ONE,
        item_expression=True,
        note="the specification tells tools to ignore `License` beside a "
        "`License-Expression`; Pitloom compares the two instead (its own "
        "rule): two that differ are a conflict, and none is concluded",
        spec=Spec(
            title="Core metadata specifications",
            url=_CORE_METADATA + "#license",
            read=_READ_ON,
            words="If both are specified, tools which parse metadata will "
            "disregard License and PyPI will reject uploads. ... Text indicating "
            "the license covering the distribution ...",
            version="2.6",
        ),
        reader="pitloom.extract._core_metadata_license.core_metadata_licences",
    ),
    ListReading(
        kind="project-license",
        source="pyproject.toml",
        field="project.license",
        reading=ONE,
        applied=ONE,
        item_expression=True,
        note="its `text` and `file` tables are read too",
        spec=Spec(
            title="pyproject.toml specification",
            url=_PYPROJECT + "#license",
            read=_READ_ON,
            words="Text string that is a valid SPDX license expression ...",
        ),
        reader="pitloom.extract.project._pyproject_license.pyproject_licences",
    ),
    ListReading(
        kind="project-license-files",
        source="pyproject.toml, Core Metadata of the project itself",
        field="project.license-files, License-File",
        reading=UNSTATED,
        spec=Spec(
            title="Core metadata specifications",
            url=_CORE_METADATA + "#license-file-multiple-use",
            read=_READ_ON,
            words="Each entry is a string representation of the path of a "
            "license-related file.",
            version="2.6",
        ),
        status=NOT_READ,
    ),
    ListReading(
        kind="poetry-license",
        source="pyproject.toml",
        field="tool.poetry.license",
        reading=ONE,
        applied=ONE,
        item_expression=True,
        spec=Spec(
            title="Poetry: the pyproject.toml file",
            url="https://python-poetry.org/docs/pyproject/#license-1",
            read=_READ_ON,
            words="The license of the package.",
        ),
        reader="pitloom.extract.project.poetry.extract_poetry_metadata",
    ),
    ListReading(
        kind="setuptools-license",
        source="setup.cfg, setup.py",
        field="license",
        reading=ONE,
        applied=ONE,
        item_expression=True,
        spec=Spec(
            title="Setuptools: keywords",
            url=_SETUPTOOLS + "#keyword-license",
            read=_READ_ON,
            words="A string specifying the license of the package.",
        ),
        reader="pitloom.extract.project.setuptools_py.read_setup_py",
    ),
)

_FILE_ROWS: Final = (
    ListReading(
        kind="licence-files",
        source="Licence files of a project or a local model",
        field="LICENSE, LICENCE, COPYING, COPYRIGHT",
        reading=UNSTATED,
        applied=SEPARATE,
        ruling="decision 7 of the main package's licence reading",
        note="read in a project directory, an sdist, a wheel and a local "
        "model's folder; also with more in the name (`LICENSE.txt`, "
        "`LICENSE-MIT`): see [its names](licence-files.md#names-of-licence-files). "
        "A file that holds the texts of several licences gives none",
        spec=Spec(
            title="Licence files",
            url=None,
            read=_READ_ON,
            words=f"{_NO_SPEC}: each file is a statement of its own.",
        ),
        reader="pitloom.extract._license_root.read_root_licences",
    ),
    ListReading(
        kind="dependency-licence-files",
        source="Licence files of a dependency",
        field="License-File",
        reading=UNSTATED,
        applied=SEPARATE,
        ruling="as the licence files of the project",
        note="read when its metadata gives no SPDX licence or expression, or "
        "one of several classifiers names only a "
        "[family](metadata-provenance-licences.md#families-of-licences) "
        "(`BSD License`) or is `Other/Proprietary License`, and "
        "always with [`read-dependency-license-files`]"
        "(licence-decision-rules.md#what-pitloom-concludes-for-a-dependency); "
        "without the header, files named as those of a project; a "
        "`NOTICE` and the licences of bundled code are left out",
        spec=Spec(
            title="Core metadata specifications",
            url=_CORE_METADATA + "#license-file-multiple-use",
            read=_READ_ON,
            words="Each entry is a string representation of the path of a "
            "license-related file.",
            version="2.6",
        ),
        reader="pitloom.assemble.spdx3._deps_license_files.dist_licences",
    ),
    ListReading(
        kind="huggingface-licence-files",
        source="Licence files of a Hugging Face model",
        field="LICENSE, LICENCE, COPYING, NOTICE, LICENSE.txt, LICENSE.md, "
        "LICENCE.txt, LICENCE.md, COPYING.txt, COPYING.md",
        reading=UNSTATED,
        applied=FIRST,
        ruling=_OPEN,
        note="read on the Hub, not in a local folder, when the model card "
        "names no licence; the first file, in this order, whose licence "
        "is recognised. A file that holds the texts of several licences ends the "
        "search with none",
        spec=Spec(
            title="Licence files",
            url=None,
            read=_READ_ON,
            words=f"{_NO_SPEC}: each file is a statement of its own.",
        ),
        reader="pitloom.extract.remote.huggingface_fetch._detect_license_from_hf_files",
    ),
    ListReading(
        kind="citation-cff",
        source="CITATION.cff",
        field="license",
        reading=OR,
        applied=OR,
        note="write each as an SPDX id: an expression is read only as an item "
        "of a list, and licences with commas outside a list are not read",
        spec=Spec(
            title="Citation File Format",
            url=_CFF + "#license",
            read=_READ_ON,
            words="When there are multiple licenses, it is assumed their "
            "relationship is OR, not AND.",
            version="1.2.0",
        ),
        reader="pitloom.extract._license_detect._license_from_citation_cff",
    ),
    ListReading(
        kind="citation-cff-license-url",
        source="CITATION.cff",
        field="license-url",
        reading=ONE,
        spec=Spec(
            title="Citation File Format",
            url=_CFF + "#license-url",
            read=_READ_ON,
            words="The URL of the license text under which the software or "
            "dataset is licensed (only for non-standard licenses not included "
            "in the SPDX License List).",
            version="1.2.0",
        ),
        status=NOT_READ,
    ),
    ListReading(
        kind="codemeta-json",
        source="codemeta.json",
        field="license",
        reading=UNSTATED,
        applied=ONE,
        ruling=_OPEN,
        note="write an SPDX id, or an address: a licence's known address, or "
        "one whose last part is the id. An expression, licences with "
        "commas, and an object or a list as `license` are not read",
        spec=Spec(
            title="Schema.org license, the term CodeMeta 3.0 uses",
            url="https://schema.org/license",
            read=_READ_ON,
            words="A license document that applies to this content, typically "
            "indicated by URL.",
        ),
        reader="pitloom.extract._license_detect._license_from_codemeta_json",
    ),
    ListReading(
        kind="spdx-license-identifier",
        source="SPDX tags in a file's header",
        field="SPDX-License-Identifier",
        reading=UNSTATED,
        applied=FIRST,
        ruling=_OPEN,
        item_expression=True,
        note="the first tag of each file, for that file",
        spec=Spec(
            title="SPDX short identifiers in source files",
            url="https://spdx.github.io/spdx-spec/v2.3.1/"
            "using-SPDX-short-identifiers-in-source-files/",
            read=_READ_ON,
            words="Multiple licenses can be represented using an SPDX license "
            "expression ...",
            version="2.3.1",
        ),
        reader="pitloom.extract._file_headers.parse_file_header",
    ),
    ListReading(
        kind="reuse",
        source="REUSE.toml",
        field="SPDX-License-Identifier",
        reading=UNSTATED,
        item_expression=True,
        spec=Spec(
            title="REUSE specification",
            url="https://reuse.software/spec-3.3/",
            read=_READ_ON,
            words="Each string MUST be a valid SPDX License Expression ...",
            version="3.3",
        ),
        status=NOT_READ,
    ),
)

_SLASH_ROW: Final = ListReading(
    kind="slash-in-one-value",
    source="One value with a slash, in any field above",
    field="MIT/Apache-2.0",
    reading=UNSTATED,
    applied=OR,
    ruling="owner, 2026-12-24",
    note="when each part is an SPDX id, in the spelling of the SPDX License "
    "List (`mit/apache-2.0` is not); else the value is not split: it stays one "
    "licence text, but `CITATION.cff` outside a list, and `codemeta.json` when "
    "a part is of several words, do not read it",
    spec=Spec(
        title="A slash between licences",
        url=None,
        read=_READ_ON,
        words=f"{_NO_SPEC} that covers every format; [Cargo once let a slash "
        "separate licences](https://doc.rust-lang.org/cargo/reference/"
        "manifest.html#the-license-and-license-file-fields), a use it calls "
        "deprecated.",
    ),
    reader="pitloom.extract._license_resolve.resolve_value",
)

ROWS: Final = (*_PYTHON_ROWS, *_FILE_ROWS, *MODEL_ROWS, _SLASH_ROW, *PLANNED_ROWS)
