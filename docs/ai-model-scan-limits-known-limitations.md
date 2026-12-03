---
Created: 2026-10-15
Last-Modified: 2026-12-03
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# AI model scan limits: known limitations

See also: [AI model scan limits](ai-model-scan-limits.md) for the wheel
gate and what a format cannot record,
[Size and count caps](ai-model-scan-limits-caps.md) for the caps
themselves, and
[AI model formats](ai-model-formats.md) for what each reader extracts.

The bounds keep a hostile file from being cheap to abuse; they do not make
it free. Figures are approximate, from measurements on one machine.

- **Memory and time of bounded input.** A pickle's decimal numbers are never
  converted, so a 1,000,000-digit number is refused in microseconds with the
  limit at its default or off (converting it with the limit off took 3.4 s on
  Python 3.10). The largest GGUF header accepted costs about 1.1 GB and 6
  seconds. A Safetensors header just under 16 MiB peaks near 0.8 GB. A pickle
  at the opcode cap costs about 100 MB and under a second in fickling. The
  `safetensors` library builds a model's whole `__metadata__` map, and the
  ONNX reader its whole result, before the entry cap trims them, so the cap
  bounds the SBOM, not one model's peak memory (about 0.6 GB for a 16 MiB
  `__metadata__`: 0.53 GB for one model, 0.58 GB for a wheel of 24 of them).
  The trimmed maps are rebuilt and the memory released, so a wheel's peak is
  its largest model's, not the sum of its models'.
- **Unbounded native parsers** (fastText, HDF5, ONNX). They are not
  bounded, only gated in wheels and for a model file or a project read from
  a Git URL. Where the gate is off (`--trust-model-files` on a wheel or a
  Git URL, a scan of a local project, or `loom model FILE` on a local file),
  a crafted file can use gigabytes (a 16 MiB ONNX measured about 3 GB) or
  crash or hang libhdf5.
- **fastText: a check before the native load, not a bound on it.** Before
  the loader runs, Pitloom walks the file's layout and refuses one shorter
  than its header declares (a 308-byte cut once reached 5 GB), one holding
  a value known to crash or hang the loader (a `bucket` of 0 with
  character n-grams, a dictionary count of 10**15 or more, a pruned index
  larger than `bucket`), and one whose n-grams are over the
  [subword cap](ai-model-scan-limits-caps.md#size-and-count-caps). A file
  that passes is then loaded in full, weights included, so its memory grows
  with its size: the dictionary's n-grams take about 16 times its size with
  `maxn` 3 and more for a larger `maxn` (43 times at 10, measured). The
  cap bounds the n-gram work, not this memory: a file of 1000-byte words
  with `maxn` 3 near the cap (about 670 MB) would need about 11 GB. Not
  checked: dictionary words crafted so their hashes collide, which the loader
  places one by one in the next free slot (time growing with the square of
  their number, not measured), and a file changed between the check and
  the load.
- **No Ctrl-C while a native parser runs.** A signal handler does not run
  inside native code, so interrupting waits for the parser; kill the
  process if it hangs.
- **Disk.** A wheel scan copies each model it reads to a temporary
  directory, up to the budget (2 GiB by default), and removes it after.
- **Planned.** Header-only readers that never pass a file to a native
  library are planned for a future release. They would let the gated
  formats be read in wheels without `--trust-model-files` and replace
  several of the [caps](ai-model-scan-limits-caps.md#size-and-count-caps).

## See also

- [AI model scan limits](ai-model-scan-limits.md) -- caps, gated formats
  in wheels, and what a format cannot record.
- [AI model formats](ai-model-formats.md) -- formats, extensions, install
  extras.
