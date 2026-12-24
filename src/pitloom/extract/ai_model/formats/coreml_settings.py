# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Which constants of an ML Program are settings, not weights: the MIL data
types that hold no weight, and the operation inputs that take an integer
setting (a shape, an axis, a stride, a padding).

An integer constant can be a weight: the quantised data of ``dequantize``
and ``conv_quantized``, the indices into a lookup table of a palettised
weight (``gather``), an integer tensor turned into floats (``cast``, then
arithmetic). So its type does not tell, and neither does an input that takes
integers only (``dequantize``'s ``input`` does). :data:`SETTING_INPUTS`
lists inputs, each by its operation, whose value says how the operation is
done and is never part of what it computes with.

The table was made from the operation registry of coremltools 9.0 (every
opset, ``iOS15`` to ``iOS26``): each tensor input that takes integer types
only in every opset, less those that hold data:

- ``indices``, ``index``, ``box_indices`` and ``lengths``, ``dequantize``'s
  ``input`` and the ``zero_point`` of it and of ``quantize``;
- every input of ``conv_quantized``, whose ``weight`` and ``bias`` are
  integers, and of the ``constexpr_`` operations, which stop the count.

An operation or an input the table does not name takes data: a constant used
there is counted.

See also: :mod:`pitloom.extract.ai_model.formats.coreml_constants` (the
user).
"""

from __future__ import annotations

from collections.abc import Mapping
from types import MappingProxyType
from typing import Final

__all__ = ["INTEGER_TYPES", "LONGEST_NAME", "NO_WEIGHT_TYPES", "SETTING_INPUTS"]

#: ``DataType`` (MIL.proto) values of no weight: ``BOOL`` and ``STRING``.
NO_WEIGHT_TYPES: Final = frozenset({1, 2})
#: The signed (``INT8`` to ``INT64``, ``INT4``) and unsigned (``UINT8`` to
#: ``UINT64``, ``UINT4``, ``UINT2``, ``UINT1``, ``UINT6``, ``UINT3``)
#: integer ``DataType`` values.
INTEGER_TYPES: Final = frozenset({*range(21, 26), *range(31, 40)})

#: Operation type -> its inputs that take an integer setting.
SETTING_INPUTS: Final[Mapping[bytes, frozenset[bytes]]] = MappingProxyType(
    {
        b"affine": frozenset({b"output_height", b"output_width"}),
        b"argsort": frozenset({b"axis"}),
        b"avg_pool": frozenset({b"kernel_sizes", b"pad", b"strides"}),
        b"band_part": frozenset({b"lower", b"upper"}),
        b"batch_to_space": frozenset({b"block_shape", b"crops"}),
        b"concat": frozenset({b"axis"}),
        b"conv": frozenset({b"dilations", b"groups", b"pad", b"strides"}),
        b"conv_transpose": frozenset(
            {b"dilations", b"groups", b"output_shape", b"pad", b"strides"}
        ),
        b"crop": frozenset({b"crop_height", b"crop_width"}),
        b"crop_resize": frozenset({b"target_height", b"target_width"}),
        b"cumsum": frozenset({b"axis"}),
        b"depth_to_space": frozenset({b"block_size"}),
        b"dequantize": frozenset({b"axis"}),
        b"expand_dims": frozenset({b"axes"}),
        b"fill": frozenset({b"shape"}),
        b"flatten2d": frozenset({b"axis"}),
        b"gather": frozenset({b"axis", b"batch_dims"}),
        b"gather_along_axis": frozenset({b"axis"}),
        b"gather_nd": frozenset({b"batch_dims"}),
        b"l2_pool": frozenset({b"kernel_sizes", b"pad", b"strides"}),
        b"layer_norm": frozenset({b"axes"}),
        b"local_response_norm": frozenset({b"size"}),
        b"make_list": frozenset({b"init_length"}),
        b"max_pool": frozenset({b"kernel_sizes", b"pad", b"strides"}),
        b"non_maximum_suppression": frozenset({b"max_boxes"}),
        b"one_hot": frozenset({b"axis", b"one_hot_vector_size"}),
        b"pad": frozenset({b"pad"}),
        b"pixel_shuffle": frozenset({b"upscale_factor"}),
        b"pixel_unshuffle": frozenset({b"downscale_factor"}),
        b"quantize": frozenset({b"axis"}),
        b"random_bernoulli": frozenset({b"seed", b"shape"}),
        b"random_categorical": frozenset({b"seed", b"size"}),
        b"random_normal": frozenset({b"seed", b"shape"}),
        b"random_uniform": frozenset({b"seed", b"shape"}),
        b"reduce_argmax": frozenset({b"axis"}),
        b"reduce_argmin": frozenset({b"axis"}),
        b"reduce_l1_norm": frozenset({b"axes"}),
        b"reduce_l2_norm": frozenset({b"axes"}),
        b"reduce_log_sum": frozenset({b"axes"}),
        b"reduce_log_sum_exp": frozenset({b"axes"}),
        b"reduce_max": frozenset({b"axes"}),
        b"reduce_mean": frozenset({b"axes"}),
        b"reduce_min": frozenset({b"axes"}),
        b"reduce_prod": frozenset({b"axes"}),
        b"reduce_sum": frozenset({b"axes"}),
        b"reduce_sum_square": frozenset({b"axes"}),
        b"reshape": frozenset({b"shape"}),
        b"resize": frozenset({b"resized_dims", b"shape"}),
        b"resize_bilinear": frozenset({b"target_size_height", b"target_size_width"}),
        b"resize_nearest_neighbor": frozenset(
            {b"target_size_height", b"target_size_width"}
        ),
        b"reverse": frozenset({b"axes"}),
        b"reverse_sequence": frozenset({b"batch_axis", b"seq_axis"}),
        b"scatter": frozenset({b"axis"}),
        b"scatter_along_axis": frozenset({b"axis"}),
        b"slice_by_index": frozenset({b"begin", b"end", b"stride"}),
        b"slice_by_size": frozenset({b"begin", b"size"}),
        b"slice_update": frozenset({b"begin", b"end", b"stride"}),
        b"sliding_windows": frozenset({b"axis", b"size", b"stride"}),
        b"softmax": frozenset({b"axis"}),
        b"space_to_batch": frozenset({b"block_shape", b"paddings"}),
        b"space_to_depth": frozenset({b"block_size"}),
        b"split": frozenset({b"axis", b"num_splits", b"split_sizes"}),
        b"squeeze": frozenset({b"axes"}),
        b"stack": frozenset({b"axis"}),
        b"tile": frozenset({b"reps"}),
        b"topk": frozenset({b"axis", b"k"}),
        b"transpose": frozenset({b"perm"}),
    }
)
#: The length in bytes of the longest name in :data:`SETTING_INPUTS`.
LONGEST_NAME: Final = max(
    len(name) for op, inputs in SETTING_INPUTS.items() for name in (op, *inputs)
)
