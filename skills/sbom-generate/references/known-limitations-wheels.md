---
Created: 2026-12-03
Last-Modified: 2027-01-01
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Pitloom known limitations: wheels

See also: [known-limitations.md](known-limitations.md) (the general
cases and the index of these pages) and `../SKILL.md` ("Known limitations",
which holds the rule for each case: say so plainly, do not paper over it).

## Wheel SBOM contents and signing

A wheel SBOM (`loom wheel`, `generate <whl>`, `embed-wheel`, `wheel --embed`)
lists the payload only: nothing under the wheel's own `.dist-info`, `licenses/`
included. `embed-wheel` and `wheel --embed` refuse a wheel with `RECORD.jws` or
`RECORD.p7s` unless `--allow-signed-wheel` (deletes the signature files, one
`INFO:` each; re-sign afterwards). Pitloom cannot see signatures or hashes over
the wheel file itself (GPG `.asc`, Sigstore, PEP 740, lock-file hash); any embed
invalidates them, so embed first, then sign, attest, upload and hash.

### Signed wheels: what to tell the user

Use when `python3 -I -m zipfile -l <wheel>` shows `RECORD.jws` or `RECORD.p7s`,
or `embed-wheel` / `wheel --embed` refused with a signature `ERROR:`.

1. **Plain explanation.** The wheel carries a signature over its file list
   (`RECORD`). Embedding adds the SBOM and rewrites that list, so the old
   signature would no longer verify. Pitloom stops rather than leave a broken
   signature or delete one silently.
2. **The choice.** `--allow-signed-wheel` deletes the signature file(s) (one
   `INFO:` each) and embeds. Afterwards the wheel is unsigned until the user
   re-signs it. Or skip embedding, or embed before the wheel is first signed.
3. **Order of operations.** Build, embed, then sign, attest (Sigstore, PEP 740),
   upload and record hashes (lock file, `pip --hash`): anything made over the
   whole `.whl` stops matching after an embed, and Pitloom cannot detect it.
4. **Context.** For wording matching the wheel's situation (publishing, an
   internal index, verifying someone else's wheel), fetch
   <https://bact.github.io/pitloom/wheel-sbom/#signed-wheels>
   with WebFetch or `curl` and relay the relevant part; fall back to 1-3.
5. **Never** add the flag on your own. Non-interactive: report the refusal, the
   explanation and the exact re-run command with the flag.

### Refused wheels and unknown identity

A wheel's name and version come from its own top-level `.dist-info` only.
`wheel`, `generate`, `wheel --embed`, `embed-wheel`, `verify-wheel` and
`validate-wheel` refuse a file that is not a ZIP, or a wheel with a member
they cannot read (damaged, encrypted, a name that is not UTF-8:
`wheel-unreadable`; `verify-wheel` and `validate-wheel` read the names and the
embedded SBOM only, so a damaged or encrypted other member does not fail them:
no check of the payload), two members of one name (or of one install name,
`a/M` and `a\M`: `same install name as later entry '<later>'`) or a NUL in a name
(`wheel-invalid`): one `ERROR:`, exit 1, nothing written (in a batch the other
wheels run). A wheel with members, names or a size far beyond any real one's ends
`; archive refused [over-cap]`: report it, never repack or split the wheel. The
others end `; wheel refused` and the code, and read (each command
puts its own name before `ARCHIVE=`)
`ERROR: loom wheel: ARCHIVE='demo-1.0-py3-none-any.whl' ENTRY='demo/a.py':
duplicate member name; wheel refused [wheel-invalid]`.
Every wheel line ends with a code: `references/messages-wheels.md` lists each
one, what it means and what to tell the user.

`verify-wheel`, `validate-wheel` and the two embeds also refuse a wheel with no
single own `.dist-info` (`dist-info-missing`, `dist-info-ambiguous`); the
embeds also refuse one whose own `.dist-info` has a member stored under a
non-conforming name (`./`, `\`), or no `RECORD`
(`not in the wheel; wheel refused`; both `wheel-unusable`): tell the user to
build the wheel again, and never write a `RECORD` for them. `wheel` and `generate`
refuse neither: with no single own `.dist-info`, or a `METADATA` that is
missing or over a cap, they only warn (`WARNING: ARCHIVE='<archive>': no
top-level .dist-info directory; identity unknown [dist-info-missing]`) and
write an SBOM (exit 0) that names the wheel `unknown`; an ID registry neither
looks up nor records that placeholder (one `INFO:` when a registry is
declared); its ids derive from the wheel's file name and payload, so a renamed
copy gets new ids. The embeds do the same (one registry `INFO:` per batch) for
a `METADATA` that is missing or over a cap. Where the file name names no top-level
`.dist-info` but one other exists, every one of these commands uses it and logs
`WARNING: ... the file name names no top-level .dist-info; using ...`
(`dist-info-conflict`): report that line, as the name and version then come
from a directory the file name does not name.

A member that does not install where its name says (a `\` separator, a `./`,
an absolute path, a `..` segment) is not a refusal: the SBOM lists it under its
install name (`; listed as '<install-name>'`), or leaves it out (`; not
listed`; on the `--allow-build` route `; not copied`), each with a `WARNING:`
(`archive-member-invalid`, `archive-member-unsafe`, `archive-member-conflict`).
Say which member and why, as the line does; never repack the archive for the
user.
