# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The rows of the table of licence lists for the fields Pitloom knows: the
ones it reads, and the ones it leaves unread.

A quotation is verbatim, from the page its row names, read on the row's day.
A field that names a licence and holds one value has a row too (``one``), so
that the table answers for it.

See also: :mod:`pitloom.core.licence_list` (the public names),
:mod:`pitloom.core._licence_list_planned` (formats not read yet).
"""

from __future__ import annotations

from typing import Final

from pitloom.core._licence_list_planned import PLANNED_ROWS
from pitloom.core._licence_list_types import (
    AND,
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
#: A reading older than the table, which a ruling replaces.
_KEPT: Final = "as before the table; to change by the owner's ruling of 2026-12-24"
_OPEN: Final = "as before the table; the owner has not ruled"
_NO_SPEC: Final = "There is no official specification"

_CORE_METADATA: Final = (
    "https://packaging.python.org/en/latest/specifications/core-metadata/"
)
_PYPROJECT: Final = (
    "https://packaging.python.org/en/latest/specifications/pyproject-toml/"
)
_SETUPTOOLS: Final = (
    "https://setuptools.pypa.io/en/latest/userguide/declarative_config.html"
)
_MODEL_CARD_FIELDS: Final = (
    "https://github.com/huggingface/hub-docs/blob/main/modelcard.md"
)
_CARD_DATA: Final = (
    "https://github.com/huggingface/huggingface_hub/blob/main/src/"
    "huggingface_hub/repocard_data.py"
)

_PYTHON_ROWS: Final = (
    ListReading(
        kind="trove-classifiers",
        source="Trove classifiers",
        field="License ::",
        reading=UNSTATED,
        applied=AND,
        ruling=_KEPT,
        spec=Spec(
            title="PEP 639",
            url="https://peps.python.org/pep-0639/",
            read=_READ_ON,
            words="the ambiguous classifiers (such as License :: OSI Approved :: "
            "BSD License)",
        ),
        reader="pitloom.extract._core_metadata.license_from_classifiers",
    ),
    ListReading(
        kind="core-metadata-license-expression",
        source="Core Metadata",
        field="License-Expression",
        reading=ONE,
        applied=ONE,
        item_expression=True,
        spec=Spec(
            title="Core metadata specifications",
            url=_CORE_METADATA + "#license-expression",
            read=_READ_ON,
            words="Text string that is a valid SPDX license expression",
            version="2.6",
        ),
        reader="pitloom.extract._core_metadata_license.core_metadata_licences",
    ),
    ListReading(
        kind="core-metadata-license",
        source="Core Metadata",
        field="License",
        reading=ONE,
        applied=ONE,
        item_expression=True,
        spec=Spec(
            title="Core metadata specifications",
            url=_CORE_METADATA + "#license",
            read=_READ_ON,
            words="Text indicating the license covering the distribution",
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
        spec=Spec(
            title="pyproject.toml specification",
            url=_PYPROJECT + "#license",
            read=_READ_ON,
            words="Text string that is a valid SPDX license expression",
        ),
        reader="pitloom.extract.project._pyproject_license.pyproject_licences",
    ),
    ListReading(
        kind="project-license-files",
        source="pyproject.toml, Core Metadata",
        field="project.license-files, License-File",
        reading=UNSTATED,
        applied=UNSTATED,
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
            url="https://python-poetry.org/docs/pyproject/#license",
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
            title="Setuptools: declarative configuration",
            url=_SETUPTOOLS + "#metadata",
            read=_READ_ON,
        ),
        reader="pitloom.extract.project.setuptools_py.read_setup_py",
    ),
)

_FILE_ROWS: Final = (
    ListReading(
        kind="licence-files",
        source="Licence files of the project",
        field="LICENSE, LICENCE, COPYING, COPYRIGHT",
        reading=SEPARATE,
        applied=SEPARATE,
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
        applied=FIRST,
        ruling=_OPEN,
        spec=Spec(
            title="Core metadata specifications",
            url=_CORE_METADATA + "#license-file-multiple-use",
            read=_READ_ON,
            words="Each entry is a string representation of the path of a "
            "license-related file.",
            version="2.6",
        ),
        reader="pitloom.assemble.spdx3._deps_license_files.license_from_dist_files",
    ),
    ListReading(
        kind="huggingface-licence-files",
        source="Licence files of a Hugging Face model",
        field="LICENSE, LICENCE, COPYING, COPYRIGHT",
        reading=SEPARATE,
        applied=FIRST,
        ruling=_OPEN,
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
        spec=Spec(
            title="Citation File Format",
            url="https://github.com/citation-file-format/citation-file-format/"
            "blob/1.2.0/schema-guide.md#license",
            read=_READ_ON,
            words="When there are multiple licenses, it is assumed their "
            "relationship is OR, not AND.",
            version="1.2.0",
        ),
        reader="pitloom.extract._license_detect._license_from_citation_cff",
    ),
    ListReading(
        kind="codemeta-json",
        source="codemeta.json",
        field="license",
        reading=UNSTATED,
        applied=ONE,
        ruling=_OPEN,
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
        spec=Spec(
            title="SPDX short identifiers in source files",
            url="https://spdx.github.io/spdx-spec/v2.3.1/"
            "using-SPDX-short-identifiers-in-source-files/",
            read=_READ_ON,
            words="Multiple licenses can be represented using an SPDX license "
            "expression",
            version="2.3.1",
        ),
        reader="pitloom.extract._file_headers.parse_file_header",
    ),
    ListReading(
        kind="reuse",
        source="REUSE.toml",
        field="SPDX-License-Identifier",
        reading=UNSTATED,
        applied=UNSTATED,
        item_expression=True,
        spec=Spec(
            title="REUSE specification",
            url="https://reuse.software/spec-3.3/",
            read=_READ_ON,
            words="Each string MUST be a valid SPDX License Expression",
            version="3.3",
        ),
        status=NOT_READ,
    ),
)

_MODEL_ROWS: Final = (
    ListReading(
        kind="huggingface-model-card",
        source="Hugging Face model card",
        field="license",
        reading=UNSTATED,
        applied=ONE,
        ruling=_KEPT,
        spec=Spec(
            title="Model cards",
            url="https://huggingface.co/docs/hub/model-cards#specifying-a-license",
            read=_READ_ON,
        ),
        reader="pitloom.extract.remote.huggingface_fetch._resolve_license",
    ),
    ListReading(
        kind="huggingface-dataset-card",
        source="Hugging Face dataset card",
        field="license",
        reading=UNSTATED,
        applied=UNSTATED,
        spec=Spec(
            title="huggingface_hub, DatasetCardData",
            url=_CARD_DATA,
            read=_READ_ON,
            words="License(s) of this dataset.",
        ),
        reader="pitloom.extract.dataset.card.read_dataset_card",
    ),
    ListReading(
        kind="huggingface-license-name",
        source="Hugging Face model or dataset card",
        field="license_name, license_link",
        reading=ONE,
        applied=ONE,
        spec=Spec(
            title="Model card metadata",
            url=_MODEL_CARD_FIELDS,
            read=_READ_ON,
            words="specify an id for it here",
        ),
        reader="pitloom.extract.dataset.licence.dataset_licence",
    ),
    ListReading(
        kind="huggingface-hub-tags",
        source="Hugging Face Hub tags",
        field="license:*",
        reading=UNSTATED,
        applied=UNSTATED,
        spec=Spec(
            title="Hub tags",
            url=None,
            read=_READ_ON,
            words=f"{_NO_SPEC}: the Hub makes these tags from the card.",
        ),
        status=NOT_READ,
    ),
    ListReading(
        kind="huggingface-config-json",
        source="config.json of a model",
        field="none",
        reading=UNSTATED,
        applied=UNSTATED,
        spec=Spec(
            title="config.json",
            url=None,
            read=_READ_ON,
            words=f"{_NO_SPEC}, and no licence key is documented.",
        ),
        status=NOT_READ,
    ),
    ListReading(
        kind="gguf",
        source="GGUF",
        field="general.license",
        reading=ONE,
        applied=ONE,
        item_expression=True,
        spec=Spec(
            title="GGUF",
            url="https://github.com/ggml-org/ggml/blob/master/docs/gguf.md",
            read=_READ_ON,
            words="License of the model, expressed as a",
            version="3",
        ),
        reader="pitloom.extract.ai_model._gguf_licence.read_gguf_license",
    ),
    ListReading(
        kind="croissant",
        source="Croissant",
        field="license",
        reading=UNSTATED,
        applied=UNSTATED,
        spec=Spec(
            title="Croissant format specification",
            url="https://docs.mlcommons.org/croissant/docs/croissant-spec.html",
            read=_READ_ON,
            words="The license of the dataset.",
        ),
        reader="pitloom.extract.dataset.croissant.read_croissant",
    ),
)

_SLASH_ROW: Final = ListReading(
    kind="slash-in-one-value",
    source="One value with a slash, in any field above",
    field="MIT/Apache-2.0",
    reading=UNSTATED,
    applied=OR,
    ruling="owner, 2026-12-24",
    spec=Spec(
        title="A slash between licences",
        url=None,
        read=_READ_ON,
        words=f"{_NO_SPEC} that covers every format; Cargo once used it for OR.",
    ),
    reader="pitloom.extract._license_resolve.resolve_value",
)

ROWS: Final = (*_PYTHON_ROWS, *_FILE_ROWS, *_MODEL_ROWS, _SLASH_ROW, *PLANNED_ROWS)
