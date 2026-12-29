---
Created: 2026-11-30
Last-Modified: 2026-12-29
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wheel SBOMs from Python

See also: [Wheel SBOMs and PEP 770 embedding](wheel-sbom.md) for the
command line (`embed-wheel`, `verify-wheel`, `validate-wheel`), and
[Python API](python-api.md) for the rest of the library.

## From Python

Programmatic PEP 770 post-build wheel injection. Exact signatures: [API
reference](api.md#wheel-embedding).

```python
from pathlib import Path
from pitloom.assemble import ConfigOverrides, embed_sbom_in_wheel, embed_wheel_sbom

# 1. Generate and embed SBOM in one step
modified_wheel, arcname, sbom_json, removed, floored = embed_wheel_sbom(
    wheel_path=Path("dist/mypackage-1.0.0-py3-none-any.whl"),
    project_dir=Path("."),
    overrides=ConfigOverrides(offline=True),  # optional
    # ConfigOverrides also accepts build_options=BuildOptions(...) (no
    # [tool.pitloom] equivalent) -- see [`--allow-build`](allow-build.md#from-python).
)

# 2. Or embed an externally-generated, pre-written SBOM file (checked)
modified_wheel, arcname, sbom_json, removed, floored = embed_wheel_sbom(
    wheel_path=Path("dist/mypackage-1.0.0-py3-none-any.whl"),
    sbom_path=Path("sbom.spdx3.json"),
    allow_mismatch=False,  # default: raise ValueError on a name/version mismatch
)

# 3. Or embed arbitrary pre-generated SBOM content (unchecked, lower-level)
modified_wheel, arcname, removed, floored = embed_sbom_in_wheel(
    wheel_path=Path("dist/mypackage-1.0.0-py3-none-any.whl"),
    sbom_content=sbom_json_string,
    sbom_filename="custom.spdx3.json",  # optional
    creation_datetime="2026-01-15T10:00:00Z",  # optional: dates the ZIP entries
)
```

`removed` lists any prior Pitloom-embedded SBOM entries cleaned up as part
of the embed; `floored` is `True` when the wheel's ZIP entry timestamp had
to be floored to 1980-01-01 (see [Configuration](configuration-subtables.md#toolpitloomcreation)).
`creation_datetime` (ISO 8601) dates the entries written, before
`SOURCE_DATE_EPOCH`; with neither, they keep the date of the wheel's `RECORD`.
The SBOM itself is not changed.

With `sbom_path=` (form 2, the equivalent of the CLI's `embed-wheel --sbom`),
the SBOM's declared subject name/version (PEP 503/440-normalised) is
cross-checked against the wheel's own `.dist-info/METADATA` *before*
anything is written: a mismatch raises `ValueError` and nothing is
written (a name and a version both differing log the first as an `ERROR:`
and raise the last), unless `allow_mismatch=True` downgrades it to a
`WARNING:` log and lets the embed proceed. A listed file hash that is not the
wheel's is a `WARNING:` too, as is a SHA-256 of the wheel itself, which the
embed changes, and CycloneDX JSON is stored as `.cdx.json`, SPDX 2
JSON as `.spdx.json` (also in form 3 with no `sbom_filename`). Form 1 (a Pitloom-generated SBOM)
is never checked -- it's built from the same wheel metadata, so it can't
diverge.
A Pitloom-generated SBOM lists the wheel's payload only (see
[Wheel SBOMs](wheel-sbom.md#what-an-sbom-lists)). A wheel with a
`RECORD` signature (`RECORD.jws`, `RECORD.p7s`) raises `WheelRefused` (a
`ValueError`) and is left untouched, unless `allow_signed_wheel=True` removes
the signature the rewrite invalidates (the removed names are returned with any
stale SBOMs). Embed before
signing, attesting, uploading or hashing the wheel file.
A wheel's name and version come from its own top-level `.dist-info` (see
[Wheel SBOMs](wheel-sbom.md#what-an-sbom-lists)). A wheel with one
of the problems below raises
`pitloom.core.wheel_dist_info.WheelRefused`, a `ValueError` whose message is
the `ERROR:` line without its tag and code, and whose `pitloom_code`
attribute is that code ([`wheel-unreadable`](message-codes-wheels.md#wheel-unreadable),
[`wheel-invalid`](message-codes-wheels.md#wheel-invalid),
[`dist-info-missing`](message-codes-wheels.md#dist-info-missing),
[`dist-info-ambiguous`](message-codes-wheels.md#dist-info-ambiguous),
[`wheel-unusable`](message-codes-wheels.md#wheel-unusable)), naming the
archive (and the member, where one is at fault), and nothing is written:

- a member that cannot be read;
- two members with one name;
- a NUL in a member name;
- a file that is not a ZIP archive, or that `zipfile` cannot open;
- no single own `.dist-info`;
- (embed only) a member of its own `.dist-info` under a non-conforming name,
  or no `RECORD` in it.

From the generate and embed functions, a wheel that is not there, an empty
`wheel_path` included, raises `FileNotFoundError` (`input-not-found`); an empty `project_dir=""` raises
`ValueError` (`option-invalid`), never read as the current directory. A wheel
under a directory Pitloom may not search raises `ValueError`
(`file-unreadable`) from the generate and embed functions, `OSError` from
`read_wheel()`; one whose own permissions refuse the open raises `OSError`.
Pass `identity=(name, version)` to `embed_sbom_in_wheel()` where
you have already read them from the wheel's `METADATA`: the default file
name is made from it and `METADATA` is not read, or warned about, again.
`pitloom.extract.wheel.wheel_identity(metadata)` gives that pair from the
`ProjectMetadata` of `read_wheel()`, or of `generate_wheel_sbom_with_metadata()`
(see [Python API](python-api.md)): `None` for a field the wheel did not declare.
Form 3, `embed_sbom_in_wheel()`, is the lower-level, unchecked archive
primitive both forms 1 and 2 converge on -- calling it directly (bypassing
`embed_wheel_sbom()`) skips the cross-check entirely, same as it skips
SBOM *generation*.

### Batch embedding with `EmbedFileCache`

Embedding into several wheels from the same *project_dir* in a loop --
what the CLI's `embed-wheel dist/*.whl --project-dir .` does -- should
share one `EmbedFileCache` across the whole batch instead of calling
`embed_wheel_sbom()` per wheel with no cache: without it, each call
independently resolves *project_dir*'s file list (and, with
`--allow-build`, reruns the real PEP 517 build) once per wheel instead of
once for the batch, and repeats each ineffective build flag's
`WARNING:` once per wheel.

```python
from pathlib import Path
from pitloom.embed import EmbedFileCache, embed_wheel_sbom

wheels = [
    Path("dist/mypackage-1.0.0-py3-none-any.whl"),
    Path("dist/mypackage-1.0.0-py2-none-any.whl"),
]

with EmbedFileCache() as cache:
    for wheel in wheels:
        embed_wheel_sbom(
            wheel_path=wheel,
            project_dir=Path("."),
            file_cache=cache,
        )
```

`EmbedFileCache` must be used as a context manager around the whole
batch: it resolves *project_dir*'s file list (and any `--allow-build`
build) once, on the batch's first call, and removes its temporary
directories on exit -- including on SIGTERM/SIGHUP or Ctrl-C, via the
same `TerminationGuard` the `--allow-build` docs describe. Every call
in one batch must use the same *project_dir*, file-scan settings, build
options and ID registry -- a call that doesn't raises
`pitloom.core.internal_error.InternalError` (a `ValueError`). Passing
`file_cache=` to `embed_wheel_sbom()` outside the `with` block raises
`pitloom.core.internal_error.InternalError` (a `ValueError`, not a
`RuntimeError`).
Advanced/batch use only -- a single `embed_wheel_sbom()` call needs no
`file_cache` and manages its own resolve-then-cleanup cycle.
