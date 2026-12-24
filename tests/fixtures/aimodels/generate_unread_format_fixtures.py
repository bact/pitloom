# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: CC0-1.0
"""Generate the fixtures of the formats Pitloom recognises and has no reader for
(Flax, Core ML, OpenVINO IR, ``rust_model.ot``) and of the directory formats
(a Core ML ``.mlpackage`` and ``.mlmodelc``, a TensorFlow SavedModel, an Orbax
checkpoint step).

Not imported by tests; the committed files are the reference, and each is only
the leading bytes its recogniser looks at (``pitloom.extract.ai_model.
unread_formats``, ``pitloom.extract.ai_model.directory_formats``) and a few
placeholder files: none is a loadable model. The specification in the Core ML
package, which Pitloom reads, is the one of ``tests/fixtures/coreml_build.py``
(``rich()``). Needs only the standard
library;
run from the repository root:

    python tests/fixtures/aimodels/generate_unread_format_fixtures.py
"""

import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parents[2]))

# pylint: disable-next=wrong-import-position
from tests.fixtures.coreml_build import rich  # noqa: E402

#: MessagePack ``{"params": {"w": 1}}``: fixmap 1, fixstr ``params``, fixmap 1,
#: fixstr ``w``, positive fixint 1.
FLAX = b"\x81\xa6params\x81\xa1w\x01"
#: Core ML ``Model`` protobuf: ``specificationVersion = 4`` (field 1, varint),
#: then an empty ``description`` (field 2, length-delimited, length 0).
COREML = b"\x08\x04\x12\x00"
#: An OpenVINO IR graph: XML declaration, then the root element ``net``.
OPENVINO_XML = (
    b'<?xml version="1.0"?>\n'
    b'<net name="tiny" version="11">\n'
    b"\t<layers/>\n"
    b"\t<edges/>\n"
    b"</net>\n"
)
#: Placeholder weights: 16 zero bytes, which the entry only hashes.
OPENVINO_BIN = bytes(16)


def _rust_ot() -> bytes:
    """A stored ZIP with entries under ``<root>/``, dated 1980-01-01 so the
    bytes do not depend on when it was made."""
    target = HERE / "rust_ot" / "rust_model.ot"
    with zipfile.ZipFile(target, "w", zipfile.ZIP_STORED) as archive:
        for name, data in (
            ("archive/data.pkl", b"\x80\x02}q\x00."),
            ("archive/version", b"3\n"),
        ):
            archive.writestr(zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0)), data)
    return target.read_bytes()


#: A Core ML package's manifest, shaped as the one of
#: ``google-bert/bert-base-uncased`` ``coreml/fill-mask/float32_model.mlpackage``.
MANIFEST = b"""{
    "fileFormatVersion": "1.0.0",
    "itemInfoEntries": {
        "00000000-0000-0000-0000-000000000001": {
            "author": "com.apple.CoreML",
            "description": "CoreML Model Specification",
            "name": "model.mlmodel",
            "path": "com.apple.CoreML/model.mlmodel"
        },
        "00000000-0000-0000-0000-000000000002": {
            "author": "com.apple.CoreML",
            "description": "CoreML Model Weights",
            "name": "weights",
            "path": "com.apple.CoreML/weights"
        }
    },
    "rootModelIdentifier": "00000000-0000-0000-0000-000000000001"
}
"""
#: A compiled Core ML model's metadata, its keys as in the
#: ``argmaxinc/whisperkit-coreml`` ``AudioEncoder.mlmodelc/metadata.json``.
COMPILED_METADATA = b"""[
  {
    "metadataOutputVersion" : "3.0",
    "storagePrecision" : "Float16",
    "specificationVersion" : 7,
    "isUpdatable" : "0",
    "modelType" : {
      "name" : "MLModelType_mlProgram"
    },
    "userDefinedMetadata" : {
      "com.github.apple.coremltools.source" : "torch==2.2.1",
      "com.github.apple.coremltools.version" : "7.1"
    },
    "generatedClassName" : "Tiny",
    "method" : "predict"
  }
]
"""
#: The opening of a compiled model's ``coremldata.bin``, as both real ones
#: read; not checked by the recogniser.
COREMLDATA = b"\xf6\x01\x00\x00\x05\x00\x00\x00" + bytes(8)
#: ``saved_model.pb``: schema version 1, then an empty ``meta_graphs``.
SAVED_MODEL = b"\x08\x01\x12\x00"
#: An Orbax ``CheckpointManager`` step's metadata, as the real one of
#: ``dffarr/gemma-3-1b-pt-orbax``.
ORBAX_METADATA = (
    b'{"item_handlers": "orbax.checkpoint._src.handlers.standard_checkpoint_'
    b'handler.StandardCheckpointHandler", "metrics": {}, "performance_metrics":'
    b' {}, "init_timestamp_nsecs": 0, "commit_timestamp_nsecs": 0, '
    b'"custom_metadata": {}}'
)


def _write(root: Path, files: dict[str, bytes]) -> None:
    """Write each of *files* (POSIX path from *root*: bytes)."""
    for name, data in files.items():
        target = root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)


def _directories() -> None:
    """The directory formats: a few small files each."""
    _write(
        HERE / "coreml_package" / "tiny.mlpackage",
        {
            "Manifest.json": MANIFEST,
            "Data/com.apple.CoreML/model.mlmodel": rich(),
            "Data/com.apple.CoreML/weights/weight.bin": bytes(16),
        },
    )
    _write(
        HERE / "coreml_compiled" / "tiny.mlmodelc",
        {
            "metadata.json": COMPILED_METADATA,
            "coremldata.bin": COREMLDATA,
            "model.mil": b"program(1.0)\n",
            "model.mlmodel": COREML,
            "weights/weight.bin": bytes(16),
        },
    )
    _write(
        HERE / "tf_savedmodel" / "tiny_savedmodel",
        {
            "saved_model.pb": SAVED_MODEL,
            "variables/variables.index": bytes(8),
            "variables/variables.data-00000-of-00001": bytes(16),
        },
    )
    _write(
        HERE / "orbax" / "1",
        {
            "_CHECKPOINT_METADATA": ORBAX_METADATA,
            "default/_METADATA": b'{"tree_metadata": {}}',
            "default/manifest.ocdbt": bytes(8),
        },
    )


def main() -> None:
    (HERE / "flax" / "flax_model.msgpack").write_bytes(FLAX)
    (HERE / "coreml" / "tiny.mlmodel").write_bytes(COREML)
    (HERE / "openvino" / "openvino_model.xml").write_bytes(OPENVINO_XML)
    (HERE / "openvino" / "openvino_model.bin").write_bytes(OPENVINO_BIN)
    _rust_ot()
    _directories()


if __name__ == "__main__":
    main()
