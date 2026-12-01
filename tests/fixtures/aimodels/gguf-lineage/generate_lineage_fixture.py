# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0
"""Generate the metadata-only GGUF lineage fixture (gguf Python package).

Not imported by tests; the committed ``lineage-metadata-only.gguf`` is the
reference. The file has no tensors, so its bytes depend only on the key
order and values written here. Run from the repository root, in a throwaway
venv that is never a Pitloom dependency:

    python -m venv .gguf-venv
    .gguf-venv/bin/pip install gguf==0.19.0
    cd tests/fixtures/aimodels/gguf-lineage
    ../../../../.gguf-venv/bin/python generate_lineage_fixture.py
"""

from pathlib import Path

import gguf  # pyright: ignore[reportMissingImports]  # pyrefly: ignore[missing-import]

HERE = Path(__file__).parent
OUTPUT = HERE / "lineage-metadata-only.gguf"

#: The two base models, as ``general.base_model.<i>.*`` keys, in index order.
BASE_MODELS: tuple[dict[str, str], ...] = (
    {
        "name": "distilgpt2",
        "organization": "distilbert",
        "repo_url": "https://huggingface.co/distilbert/distilgpt2",
        "version": "1.0",
    },
    {
        "name": "gpt2",
        "organization": "openai-community",
        "repo_url": "https://huggingface.co/openai-community/gpt2",
    },
)


def write(path: Path) -> None:
    """Write the metadata-only GGUF file to *path*."""
    writer = gguf.GGUFWriter(path, arch="gpt2")
    writer.add_name("lineage fixture")
    writer.add_uint32("general.base_model.count", len(BASE_MODELS))
    for index, base in enumerate(BASE_MODELS):
        prefix = f"general.base_model.{index}"
        for field, value in base.items():
            writer.add_string(f"{prefix}.{field}", value)
    writer.add_source_url("https://huggingface.co/example/lineage-fixture")
    writer.add_source_repo_url("https://huggingface.co/example/lineage-fixture")
    writer.add_string("general.quantized_by", "fixture")
    writer.write_header_to_file()
    writer.write_kv_data_to_file()
    writer.close()


if __name__ == "__main__":
    write(OUTPUT)
