# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Bounds a format reader answers to.

See also: :mod:`pitloom.extract.ai_model.formats._errors`.
"""

from __future__ import annotations

from dataclasses import dataclass


# One field per bound, each read by name (``getattr(limits, bound)``), so
# that an error names the field it exceeded.
@dataclass(frozen=True)
# pylint: disable-next=too-many-instance-attributes
class Limits:
    """Bounds on what one read may walk.

    Attributes:
        max_pickle_opcodes: Most opcodes in one pickle. A model's
            ``data.pkl`` holds thousands to a few hundred thousand.
        max_pickle_decimal_digits: Most digits in one decimal argument
            (``INT``, ``LONG``, ``GET``, ``PUT``). CPython's default
            ``int_max_str_digits``, so every number accepted converts under
            the default interpreter configuration. Real model pickles use
            the binary integer opcodes; a protocol 0 integer of a model
            has at most ~20 digits.
        max_crfsuite_labels: Most labels in one CRFsuite model. Real
            models hold a few to a few dozen.
        max_crfsuite_labels_chunk_bytes: Largest CRFsuite labels chunk,
            which is read whole: its hash tables and every label string.
        max_label_bytes: Longest label of a model (CRFsuite, fastText) a
            caller records, in UTF-8 bytes. Not checked by a format reader,
            which returns every label: what to do with a longer one is the
            caller's policy.
        max_gguf_parsed: Budget for what a GGUF header walk parses: a
            key/value pair or a tensor info costs 4, a tensor dimension or
            an array element asked for 1. Real models declare thousands of
            tensors and tens of pairs.
        max_gguf_skipped_elements: Most strings and nested arrays a GGUF
            walk hops over unparsed, one length prefix each (about 0.1 us
            a hop: a Gemma-4 tokeniser's 777,050 strings take 0.09 s).
            Elements of a fixed size are passed in one step and not counted.
        max_gguf_string_bytes: Longest GGUF key, tensor name or string
            value decoded.
        max_gguf_total_string_bytes: Most bytes of GGUF keys, tensor names
            and string values decoded in one header, all together.
        max_gguf_nesting: Deepest GGUF array of arrays followed.
        max_fasttext_subword_units: Most work fastText's native loader may
            do computing a dictionary's character n-grams, as the layout
            check bounds it (``fasttext_layout.subword_units``). The
            loader's time and memory grow with each word's length times
            ``maxn``; real models cost about a million (``lid.176.ftz``)
            to, by estimate, two billion units (two million words or more,
            ``maxn`` 6). The bound is on work, not memory: the loader keeps
            each n-gram's id, up to about 1.7 bytes per unit (``maxn`` 1,
            measured), so a file near the bound can need about 17 GB.
        max_fasttext_entries: Most dictionary entries (words and labels)
            the fastText layout check walks, about 1 us each: a sparse file
            takes no disk space and can hold 2**31 - 1 of them. The most
            fastText itself can write: ``MAX_VOCAB_SIZE`` in its
            ``src/dictionary.h`` (0.9.3). The walk's memory does not grow;
            the native loader's does, by about 375 bytes an entry
            (measured up to 10 million), so to about 11 GB.
        max_coreml_features: Most feature descriptions (inputs, outputs,
            states, training inputs) and function descriptions read in one
            Core ML model, each list on its own; the rest are passed over.
            Real models have a few.
        max_coreml_user_defined: Most ``userDefined`` metadata entries read
            in one Core ML model; the rest are passed over. Real models
            have up to about ten.
        max_coreml_string_bytes: Longest Core ML string decoded (a name, a
            description, a metadata value). Real values reach a few KiB
            (kraken's ``codec``, 4,377 characters).
        max_coreml_total_string_bytes: Most bytes of Core ML strings
            decoded in one file, all together, the ML Program walk's names
            included.
        max_coreml_shape_rank: Most dimensions read of one Core ML shape (a
            feature's, or an ML Program tensor's). Core ML ranks reach 5.
        max_coreml_message_parts: Most occurrences of one singular Core ML
            message field merged into one message (protobuf merges a
            message given more than once). Writers give each once.
        max_coreml_operations: Most operations an ML Program walk visits,
            in every block, nested ones included.
        max_coreml_functions: Most functions an ML Program walk keeps, and
            most block specializations of one function (which of them is
            walked is known only once all are read). Real programs have
            one function, or a few, of one specialization each.
        max_coreml_nesting: Deepest ML Program block walked, a function's
            block being level 1 (control flow nests blocks in operations),
            and deepest value looked into for a weight file reference (a
            tuple, list or dictionary value nests values).
        max_coreml_name_bytes: Longest ML Program name read: a function's
            name and ``opset``, a block specialization's key and a blob
            file name (an integer constant with a longer name is counted,
            its uses not followed). Real ones are identifiers and paths of
            a few tens of bytes (``@model_path/weights/weight.bin``). An
            operation type, an attribute key or an input's key is compared
            by its length first, and read whole only within the longest
            name looked for.
        max_coreml_type_members: Most field numbers of a ``Model.Type``
            member (or of an undeclared field in its range) listed for one
            Core ML model. Real models set one.
        max_coreml_weights: Most distinct weight blobs an ML Program walk
            records, each its element count (68 in a 33 M parameter
            embedding model; a large language model holds a few thousand).
        max_coreml_work: Budget for one Core ML read: each protobuf field
            and each packed element read costs 1, and each KiB of an inline
            value compared between two functions (2.7 us), so a file at the budget
            costs at most about 3 s of CPU (measured: 3.9 us a unit for
            the costliest shape, a list of tuples; 1.5 us for flat
            fields). A 33 M parameter ML Program (48,702 bytes) costs
            6,489, so the default covers an ML Program of over a hundred
            times that.
        max_tflite_read_bytes: Budget for what one TensorFlow Lite read
            looks at: every byte of a table, vtable slot, scalar, vector
            and string it reads counts, a table read twice twice, and
            opening a table 16 more, so a file whose offsets all lead to
            one large table (FlatBuffers lets one table be reached from
            any number of offsets) costs this at most: about 3 s of
            CPU. Tensor and buffer data are never read. A real model costs
            about 60 a tensor: some 6 MiB for an LLM of 100,000 tensors.
        max_tflite_subgraphs: Most subgraphs in one TensorFlow Lite model.
            Real ones hold 1 to a few dozen (65 in a LiteRT LLM).
        max_tflite_tensors: Most tensors in one subgraph, and most entries
            of a subgraph's inputs or outputs and of a signature's.
        max_tflite_buffers: Most entries of a model's buffers vector
            (17,085 in a 0.5 B LiteRT LLM).
        max_tflite_operator_codes: Most operator codes in one model; the
            schema names 210 built-in operators.
        max_tflite_metadata: Most ``metadata`` entries in one model.
        max_tflite_signatures: Most signature definitions in one model.
        max_tflite_string_bytes: Longest string read, in UTF-8 bytes: a
            name, a description, a metadata value.
        max_tflite_shape_rank: Most dimensions of one tensor's shape (real
            models use at most 8).
        max_tflite_weights: Most weight buffers (stored, or external)
            recorded by one read, each its element count: over three times
            the buffers of the largest real model measured (17,085, a 0.5 B
            LiteRT LLM), so that a file of many distinct buffers keeps at
            most a few MiB. Past it the read goes on and records no weight.
        max_onnx_messages: Most messages (nodes, attributes, tensors, metadata
            entries) in one ONNX file: five times the 201,000 of the largest of
            the 50 real models counted (a 70 B language model's graph: 23,000).
        max_onnx_strings: Most strings and byte strings in one ONNX file. A
            tree ensemble has one for each node (10 million for 200 trees of
            50,000), and the caller gives a large file more.
    """

    max_pickle_opcodes: int = 250_000
    max_pickle_decimal_digits: int = 4300
    max_crfsuite_labels: int = 1000
    max_crfsuite_labels_chunk_bytes: int = 1 << 20
    max_label_bytes: int = 4096
    max_gguf_parsed: int = 1_000_000
    max_gguf_skipped_elements: int = 4_194_304
    max_gguf_string_bytes: int = 8 * 1024 * 1024
    max_gguf_total_string_bytes: int = 64 * 1024 * 1024
    max_gguf_nesting: int = 4
    max_fasttext_subword_units: int = 10**10
    max_fasttext_entries: int = 30_000_000
    max_coreml_features: int = 4096
    max_coreml_user_defined: int = 4096
    max_coreml_string_bytes: int = 1 << 20
    max_coreml_total_string_bytes: int = 16 << 20
    max_coreml_shape_rank: int = 64
    max_coreml_message_parts: int = 256
    max_coreml_operations: int = 1_000_000
    max_coreml_functions: int = 4096
    max_coreml_nesting: int = 16
    max_coreml_name_bytes: int = 4096
    max_coreml_type_members: int = 16
    max_coreml_weights: int = 65_536
    max_coreml_work: int = 750_000
    max_tflite_read_bytes: int = 32 * 1024 * 1024
    max_tflite_subgraphs: int = 4096
    max_tflite_tensors: int = 1 << 20
    max_tflite_buffers: int = 1 << 20
    max_tflite_operator_codes: int = 65_536
    max_tflite_metadata: int = 4096
    max_tflite_signatures: int = 4096
    max_tflite_string_bytes: int = 1 << 20
    max_tflite_shape_rank: int = 64
    max_tflite_weights: int = 65_536
    max_onnx_messages: int = 1_000_000
    max_onnx_strings: int = 10_000_000

    def __post_init__(self) -> None:
        for name in (
            "max_pickle_opcodes",
            "max_pickle_decimal_digits",
            "max_crfsuite_labels",
            "max_crfsuite_labels_chunk_bytes",
            "max_label_bytes",
            "max_gguf_parsed",
            "max_gguf_skipped_elements",
            "max_gguf_string_bytes",
            "max_gguf_total_string_bytes",
            "max_gguf_nesting",
            "max_fasttext_subword_units",
            "max_fasttext_entries",
            "max_coreml_features",
            "max_coreml_user_defined",
            "max_coreml_string_bytes",
            "max_coreml_total_string_bytes",
            "max_coreml_shape_rank",
            "max_coreml_message_parts",
            "max_coreml_operations",
            "max_coreml_functions",
            "max_coreml_nesting",
            "max_coreml_name_bytes",
            "max_coreml_type_members",
            "max_coreml_weights",
            "max_coreml_work",
            "max_tflite_read_bytes",
            "max_tflite_subgraphs",
            "max_tflite_tensors",
            "max_tflite_buffers",
            "max_tflite_operator_codes",
            "max_tflite_metadata",
            "max_tflite_signatures",
            "max_tflite_string_bytes",
            "max_tflite_shape_rank",
            "max_tflite_weights",
            "max_onnx_messages",
            "max_onnx_strings",
        ):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, int) or value < 1:
                raise ValueError(f"Limits.{name} must be an int of at least 1")

    @property
    def max_pickle_decimal_bytes(self) -> int:
        """Longest decimal argument text: the digits, a sign and
        ``LONG``'s trailing ``L``."""
        return self.max_pickle_decimal_digits + 2
