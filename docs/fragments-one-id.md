---
Created: 2026-12-25
Last-Modified: 2026-12-25
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Two elements of one id

See also: [SBOM fragments](fragments.md#merge-fragments) for how a merge
unifies equal elements, and [Message codes: SBOM fragment
merges](message-codes-fragment-merges.md) for its lines.

A fragment element whose `spdxId` an element of another type
already holds is not unified with it: both are kept, and the fragment's
element gets a new id in the merged document's namespace, with
`WARNING: Merge: ELEMENT=<spdx-id>: id held by a '<holder-type>', also wanted by a '<type>'; both kept, the later is now <new-id> [fragment-id-conflict]`.
The same holds for the same `spdxId` and type with a different digest of the
same algorithm and kind (disjoint digest sets: the content differs): the earlier
element keeps the id, the later gets a new one, and the line says
`id held by two '<type>' elements of different <algorithm> digests`. A digest
differing only in case, in another algorithm, or absent is not a conflict.
Two `simplelicensing_` licences of one `spdxId`, as two runs of Pitloom may
number theirs, are two: one the merged document holds under another id is that
one, else the later gets a new id, and the line says
`id held by two '<type>' elements of different licences`. A `LicenseRef-` that
`customIdToUri` gives another text or address is another licence too.

Two elements of one type that share a name but state different SHA-256 digests
both stay, with
`WARNING: Merge: ELEMENT=<spdx-id>: a '<type>' named <name> has SHA-256 <digest>, another of that name <other-digest>; both kept [fragment-hash-conflict]`.

## Which packages are one

Digests are compared by what each is of, told by its `comment`: the Merkle
root of a package's files with another root, a wheel's hash with a wheel's, an
sdist's with an sdist's, and one with no such comment (a lock file's, another
tool's) with another of its sort; two packages of one file are not compared,
nor is one whose id is taken: `fragment-id-conflict` is said of it instead.

Two packages that share a digest, or that a third SBOM's digests join, are
one; two that state only digests of different things both stay, with no line,
or are one if they have one id. Two of one id that state other versions (`1.0`
and `1.0.0` are one), or package URLs of another type, namespace, name or
version, stay two when each states a digest and they share none: no third SBOM
joins them, and the later gets a new id, with the `fragment-id-conflict` line
(`with no digest algorithm in common` when that is so).
When one of the two states no digest, they are one, with a `fragment-conflict`
line for the version.

When an id is of several packages, a further one of that id is the one it
shares a digest of any algorithm with, else the one of its version, else of
its package URL, else the first by digest: a package with no digest and no
version of its own is a guess, so give it one.

A package is found under another id by its SHA-256 only. Which packages are
one is decided from all the files before the first merges, so their order does
not matter to it, but for a file that lists one content twice: it keeps both
if it is the first with that content, else they are one.

An id that a merge dropped or replaced is not in its result: merge the inputs
again, not the result with one of them, or a package that states no SHA-256,
or that its file lists beside another of the same digest, can come back as a
second one.

A wheel and an sdist of one release are two packages, unless an ID registry
gives them one id, and so are two wheels of different files: a package of
another tool that lists the hashes of both is unified with one of them.
