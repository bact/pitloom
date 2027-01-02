# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Metadata-only readers for AI model file formats.

Reads the few header bytes that hold a model's metadata and nothing else,
under explicit :class:`Limits`. Standard library only, with no import from
the rest of Pitloom (a test enforces it), so the package can be lifted out
as it is. Inputs are bytes or binary file objects; outputs are plain
values; failures are :class:`FormatError` subclasses. No logging, no global
state.

Modules:

- :mod:`.coreml`: what a Core ML ``.mlmodel`` says about itself (its type,
  description, metadata, features), through :mod:`.protobuf_wire`, a
  schema-less protobuf reader with a work budget; :mod:`.coreml_features`
  (a feature description), :mod:`.coreml_program` (an ML Program's
  constant tensors, for its parameter count), :mod:`.coreml_tensor` (a
  tensor's size) and :mod:`.coreml_tables` (the schema's field numbers and
  enumerations).
- :mod:`.crfsuite`: the header and label strings of a CRFsuite model.
- :mod:`.fasttext_layout`: whether a fastText model holds every byte its
  header declares, checked before the native loader runs.
- :mod:`.gguf_header`: the key/value pairs and tensor infos of a GGUF file,
  arrays passed over unless asked for; :mod:`.gguf_types`: its value
  types.
- :mod:`.onnx_count`: how many messages and strings an ONNX file holds.
- :mod:`.pickle_walk`: the opcodes of a pickle, without converting its
  decimal numbers.
- :mod:`.tflite`: what a TensorFlow Lite model says about itself (its
  subgraphs' inputs and outputs, operator codes, metadata, one weight per
  stored buffer), through :mod:`.flatbuffers`, a bounded FlatBuffer view
  with a work budget; :mod:`.tflite_model` (the values) and
  :mod:`.tflite_tables` (the schema's enumerations).

See also: :mod:`pitloom.extract.ai_model._pickle_bounds`,
:mod:`pitloom.extract.ai_model.crfsuite`,
:mod:`pitloom.extract.ai_model.fasttext`,
:mod:`pitloom.extract.ai_model._gguf_bounds`,
:mod:`pitloom.extract.ai_model._onnx_bounds`,
:mod:`pitloom.extract.ai_model.tflite` and
:mod:`pitloom.extract.ai_model.coreml` (Pitloom's adapters).
"""

from __future__ import annotations

from ._errors import FormatError, LimitExceeded, Malformed, UnsupportedVersion
from ._limits import Limits

__all__ = [
    "FormatError",
    "LimitExceeded",
    "Limits",
    "Malformed",
    "UnsupportedVersion",
]
