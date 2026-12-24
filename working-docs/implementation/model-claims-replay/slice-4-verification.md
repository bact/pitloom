---
Created: 2026-12-17
Last-Modified: 2026-12-17
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Model claims replay, slice 4: verification

See also: [slice-4.md](slice-4.md) (what was built and why) and
[README.md](README.md) (the decision log).

How slice 4 was checked: what differs from the old stack and the parity
sweep that shows it, the mutants tried by hand, and the measurements of
what reading the files costs.

## What differs from the old branches

A user of the old stack tip sees, on the same inputs:

1. **Provenance in claim form**, and at `detail = "minimal"` only the
   count's claim: the plain statements of a file beside the model are
   left out, as those of a Hub repository's file are.
2. **Thirteen `ai_hyperparameter` keys are gone**: `model_family` and
   `tokenizer.class` / `tokenizer.vocab_size` are properties now; the
   other ten `tokenizer.*` keys are not written ([table](slice-4.md#what-the-old-stack-read-and-what-became-of-each)).
3. **Two more files listed**: `config.json` and `generation_config.json`.
4. **A source outcome** for a file that gave nothing; the old stack said
   the `WARNING:` only.
5. **A config file between 4 MiB and 16 MiB**, or of more than 100,000
   arrays and objects, gives no fact and says
   `[over-cap/reader-model-limit]`.
6. **A Git LFS pointer in the place of a parsed file** is quiet and
   listed without hashes (in a project scan the project's own element
   of the file has the pointer text's); the old stack said
   `[json-malformed]`.
7. **A directory under a file's name** is quiet; the old stack said
   `[file-unreadable]` ("not a regular file").
8. **A NumPy file and a trainer's state files** take nothing from the
   folder ([slice-4.md](slice-4.md#which-file-a-folder-describes)).
9. **`loom enrich`** reads no file beside the model; the old stack read
   them, could warn, and wrote nothing of them.
10. **A bracket inside a string** no longer counts toward the limit of
    arrays and objects, in `is_model_config` too.
11. **A vocabulary's duplicate key counts as written**, and a
    `tokenizer.json` that is not UTF-8 gives no count: the old stack
    parsed the file.

Unchanged, and checked by the sweep: which files are models, names,
hashes, purls, `ai_typeOfModel`, the kept hyperparameters with their
values (also `NaN`, `INF`, a boolean), exit codes.

## The parity sweep

33 runs through the old stack tip and this tree (`loom model` on a file
and on a folder, `generate`, `project`, `wheel`, `enrich`): a folder with
every file; with none; with each file empty; malformed (cut, no object,
not UTF-8, a byte order mark); values of wrong types; a `config.json` of
5 MiB, of 17 MiB and of over 100,000 arrays; a `tokenizer.json` of 65 MiB; a
Unigram vocabulary (a list); a directory and a dangling link under
`config.json`; a Git LFS pointer as `tokenizer.json`; a GGUF file, a
TensorFlow Lite file and a SavedModel beside the files; two model files in
one folder; a card beside them; a project and its wheel holding five of
these folders; two runs at `detail = "full"`. Compared per run: exit code,
stderr codes by file, each AI package's facts with its hyperparameters key
by key, file elements, relationships.

- 1 run is equal on every point: the folder with no file.
- The wheel differs only in the code of its two `INFO:` lines, which
  `main` renamed (`reader-missing` to `no-reader`; so do the other seven
  runs with a model that has no reader): its members' files are read by
  neither tree. `enrich` differs only in one `INFO: [field-not-recordable]`
  the old stack said for an architecture its fragment did not hold (point
  9): the fragment is the same.
- 30 runs differ, each only in the points 1 to 7 above. Beyond points 1
  to 3, which every run with a file shows: the two over-limit configs
  (point 5: no `ai_typeOfModel`, one more `WARNING:`), the pointer (6),
  the directory (7), and the runs with a failed file (4).
- Re-run after the review's fixes: the output is the earlier one but for
  the renamed code and the `enrich` line. No sweep input holds a NumPy
  file or a trainer's file; those are in the before-and-after probe
  ([slice-4.md](slice-4.md#which-file-a-folder-describes)).
- `loom model` on the GGUF folder differs by the GGUF file's own
  `tokenizer.*` hyperparameters, which are `main`'s reader's and not this
  slice's ([table](slice-4.md#what-the-old-stack-read-and-what-became-of-each)).
- No run differs in exit code, in which models exist, or in a kept
  value.
- Not in the sweep: a Git URL's clone (no network, and the old tree's
  clone route differs); its kind and its link rule are held by tests
  (`test_in_a_git_url_s_clone_the_files_are_the_repository_s`,
  `test_a_link_out_of_a_clone_is_not_followed`).

The script, inputs and output are kept outside the repository, in a
scratch folder (`replay/s4/sweep/`: `mk_inputs.py`, `sweep.sh`,
`compare2.py`, `sweep-diff.txt`).

## Mutants tried by hand

40 mutants, each applied in a scratch copy of the tree and run against
`tests/extract/model_sidecars/`, `tests/extract/ai_model/test_hf_config_fields.py`,
`test_hf_tokenizer.py` and `tests/extract/scanner/test_scanner_unread_formats.py`.

- **37 killed at the first run**: the cascade (an empty statement of the
  model file no longer stands, for the type and for the architecture; a
  hyperparameter overwritten; a property checked in `properties` only and
  in `raw_metadata` only); the vocabulary's claim made a plain statement;
  the self-describing check removed; `listed` ignored; `companion-file` in
  a clone, and the clone's label the bare name; `NAMELESS` kept as a
  container; the pointer without its `#`; `>` to `>=` on the byte limit
  and on the count of arrays and objects; `refused` to `failed`; a file
  that is no object accepted; the Git LFS check removed; `present`
  ignored; the last architecture for the first; any value for a scalar; a
  blank `model_type` kept; the `generation.` prefix dropped; a list
  vocabulary not counted; a directory under a name listed; a link out of
  a clone made an outcome; a missing file made a failure; the digests a
  producer holds ignored; the cache not kept; the outcome of a failed
  file dropped; a file that cannot be opened not listed; a file over the
  limit not listed; the role `weights`; the claim field of a
  hyperparameter without its key; the fill removed from the scanner, from
  a model with no reader and from a model directory; the project's
  directory not passed as the root.
- **Survived, test added**: hashing only the bytes read for the parse
  (the file over the limit was one byte over; a file far over it is
  hashed and compared now); the member files left unsorted (the order is
  asserted on a model directory, which has files of two roles).
- **Survived, equivalent, code removed**: an `lexists` probe before a
  read in `SidecarCache.read`; the read of a name that is not there is
  quiet by itself (`test_an_absent_file_is_quiet`).

After the review, 26 more (run with `-o pythonpath=<copy>/src`, which
the repository's `pythonpath = ["src"]` otherwise overrides):

- **The review's eight**, five of which had survived: a truthy first
  `architectures` entry that is no string; the cache keyed by name; the
  text settling removed on the no-reader file and on the directory
  route; digests taken from a producer that holds no SHA-512; the LFS
  check in the hash removed; the fill moved after the cut; a directory's
  own folder read for its parent's. All die now.
- **Eighteen on the fixes**: NumPy and the trainer names described;
  `enrich` reading on each of three routes; the interpreter's text in
  the two parse failures; the document kept in place of its facts; the
  strings counted; an escaped quote closing a string; a pointer asked of
  any length; a problem listing a directory; `once` given back to two
  lines; one file's hyperparameters replacing another's; a buffer of the
  limit's size; a file that grew not read on. 17 died at once; the walk
  that does not stop at the limit survived and its test was corrected.


After the second review, 36 more on its fixes, run the same way against
those tests plus `test_hf_tokenizer_agreement.py` and
`test_model_sidecar_scan.py`: 26 of a first 33 died at once.

- **The review's survivor dies**: a new `SidecarCache` in
  `fill_from_sidecars` for each model
  (`test_one_scan_reads_and_says_each_file_once_for_every_model_beside_it`).
- **Pre-fix shapes reinstated, each fails by assertion**: the fill moved
  back into the reader's guard (`DID NOT RAISE MemoryError` on the file
  route; the directory and project routes already propagated; a first
  try put it where it never ran and survived); the folder's own name in
  `Container` whatever was shown; the trainer names matched by case and
  without `rng_state_<rank>.pth`; `beside_directory` without
  `config_describes`; every `[` and `{` byte walked as UTF-8 in a UTF-16
  config; the tokenizer counted from `json.loads` (the `tracemalloc`
  test: 37.6 MB traced for a 4.4 MB file, over the half of its size it
  allows). The review's mypy error was checked on the base tree (one
  error) and on this one (none).
- **Survived, equivalent on valid JSON, code removed**: a colon between
  a key and its value checked (in an object a container's key is always
  the string before it), and the `model` flag cleared when its value
  closes (the next value of the top level sets it). With the colon check
  gone, a `model` array told from an object survived; a case
  (`{"model": ["vocab", [1, 2]]}`) kills it, and one
  (`{"model": {"x": 1}, "y": {"vocab": [1]}}`) the flag kept from an
  earlier value.
- **Survived, test sharpened**: a missing current directory taken as the
  folder named (the folder and the name given had the same last part).
- **Survived, equivalent**: `normcase` dropped from the comparison of the
  place given and the folder (it changes nothing on Linux; Windows
  only); the quiet fast path (an array or object opened and closed below
  the vocabulary without the checks of `open` and `close`) removed,
  which changes the time only.

After the third review, 21 more on its fixes (the grammar inside the
vocabulary, the quiet path for values not looked for, the token limit, a
bare name), run the same way with `test_vocab_entries.py` added: 17 died
at once, among them the review's survivor (`>` to `>=` on the key's
length, killed by `model` and `vocab` spelt all in `\u` escapes, 32
bytes). Three survived as equivalent on valid JSON and their code went:
the check that every array or object inside the vocabulary closed before
it (the walk balances them), the key at depth 1 kept for the quiet path
only when it is not `model`, and the key at depth 2 cleared when a value
of the top level opens. One survives by design: the skip of an empty gap
(time only).

Every new regression test fails by assertion on the tree before the
fixes (`98cbae20`): 24 grammar cases `DID NOT RAISE TokenizerMalformed`,
the token limit, the refused reading over it, and a bare name's
`Container` (`'hf' is None`).

### The broken-input sweep

The review's mutation sweep (`review3/w/broken.py`, seed 1, 30,000
random mutations plus every deletion, insertion and substitution of one
byte of a small file), classified by `review3/vocablevel.py`, which
parses the vocabulary's own text alone for each document `json.loads`
refuses and the walk counts. Before the fixes about 3,000 of them got a
count (the review's figure). After, over seeds 1 to 3:
none counted with the vocabulary's text broken; 1,564 to 1,668 of about
33,000 counted with the breakage elsewhere (a stray comma at the top
level, a literal no parser reads in `merges`), which the walk does not
check. `agree2.py` (the documented semantics) and the scratch fuzz
(`fix3/fuzz_tok.py`) found no difference on 30,000 and 20,000 valid
documents.

## What reading tokenizer.json costs

Measured on the final code (CPython 3.13.18, Linux, 4 cores at a load
average of about 5 from a parallel run). Peak memory with `fix3/meas.py`
(`RLIMIT_AS` 1,500 MiB; `read_sidecar` of one file; the process's peak
resident set, the interpreter's 56 MiB and the file's bytes included);
time of `count_vocabulary` alone for the review's shapes
(`review3/w/timing3.py`). Every file but the first is 64 MiB, the byte
limit; the token limit is 16,777,216:

| Shape | Peak | Time | Result |
| --- | --- | --- | --- |
| Real (15 MB: 256,000 entries, 500,000 merges as pairs; 2.26 million tokens) | 73 MiB | 1.0 s | 256,000 |
| Vocabulary of numbers, `[1,1,...]` | 124 MiB | 5.1 s | 33,554,421 |
| Vocabulary of short keys, `{"":0,...}` (13.4 million tokens) | | 13.5 s | 13,421,768 |
| Vocabulary keyed by escapes, `{"\n":1,...}` | 122 MiB | 11.0 s | 9,586,977 |
| Vocabulary of empty objects, `[{},...]` | | 14.1 s | over the token limit |
| Repeated `"vocab":[]` in `model` | | 11.9 s | over the token limit |
| Values of the top level, `{"":[],"":[],...}` | | 9.7 s | over the token limit |
| Arrays side by side at the top level, `{"":[][]...}` | | 7.2 s | over the token limit |
| Arrays nested 60 deep, 60 at a time | 122 MiB | 6.1 to 6.4 s | over the token limit |
| Empty arrays in a list, `[],` | 122 MiB | 6.7 s | over the token limit |
| Short strings, `"a",` | 122 MiB | 5.3 s | over the token limit |
| Short escaped strings, `"\n",` | 122 MiB | 5.1 s | 0 |
| Astral characters in short strings | 123 MiB | 3.4 s | 0 |
| One string of escapes, `"\n\n..."` | 122 MiB | 1.0 s | 0 |
| One run of backslashes, `"\\\\..."` | 122 MiB | 1.0 s | 0 |
| `[][]` in the vocabulary (not JSON) | | 0.05 s | `json-malformed` |

The memory is flat: the file's bytes, one `bytes` slice of at most a
short key or 1 MiB of UTF-8 checking, and a list per array or object
open inside the vocabulary. The time grows with the tokens: about
0.4 microseconds a token on the quiet path, about 0.85 inside the
vocabulary, where each token is checked against the grammar. The worst
case is the most work per token up to the token limit (see the fourth
review below): about 30 s. Before the third review the review
measured `{"":[][][]...}` at about 65 s at 64 MiB (a key decoded with
`json.loads` per bracket at depth 1): such a value is now walked on the
quiet path once its key is found to name nothing looked for. The old
stack parsed the file: 236 MiB for a real one and 1,031 to 1,244 MiB for
shapes at its 40 MiB limit, per the review. The config files' counter
(`over_containers`, 4 MiB) takes 0.15 to 0.40 s at its limit.

### After the fourth review

The fourth review found `_PAIR` quadratic when a comma is missing (two
runs of whitespace touched: `{"a":1` + 80,000 spaces + `2}` took 33 s,
and a 150 KB file did not finish in 60 s; whitespace is no token, so the
token limit did not help). The comma group now nests, so no two runs of
whitespace touch; every pattern of `_vocab_entries.py` and
`hf_tokenizer.py` was checked for two adjacent unbounded or overlapping
repeats (each repeat is followed by a byte it cannot match: a comma, a
colon, a quote, a backslash, or the end of a bounded group). 200,000
spaces before a fault in six shapes (a pair, literals and tabs, a list,
a nested object, a comma then a colon, `model`'s own level) are refused
in about 0.01 s; on the tree before the fix the first failed its 5 s
bound after minutes. The same machine now follows `model`'s own level
(key, colon, value, comma), so a stray byte at the vocabulary's edge
(`"vocab":0[1,2]`, `"vocab" [1,2]`, `[1,2] 5`, a trailing comma) gives no
count.

Times at 64 MiB of `count_vocabulary` with the review's shapes
(`review4/w/tm.py`, `tm2.py`; load average 4 to 6):

| Shape | Time | Result |
| --- | --- | --- |
| `model` holding `"\u0061":[],` (a key in escapes, decoded at each value) | 24.0 s, 29.6 s | over the token limit |
| `model` holding `"aaaaa":[],` | 18.0 s | over the token limit |
| Top level holding `"\u0061":[],` | 17.0 s | over the token limit |
| Vocabulary `["",...]` | 20.1 s | over the token limit |
| Vocabulary `[0,"",...]` | 20.0 s | 26,843,537 |
| Vocabulary `{"":"",...}` | 16.9 s | over the token limit |
| Vocabulary `{"":0,...}` | 16.1 s | 13,421,768 |
| Vocabulary `[{},...]` | 15.8 s | over the token limit |
| Vocabulary `["\n",...]` | 14.3 s | 13,421,769 |
| Vocabulary `[0,...]` | 4.4 s | 33,554,421 |
| 64 MiB of whitespace in the vocabulary | 4.3 s | 0 |
| One long string of escapes | 0.5 to 0.8 s | 1 |

The real file of 15 MB takes 1.1 s and peaks at 73 MiB; a file at the
byte limit peaks at 124 MiB (`fix3/meas.py`). The worst is about 30 s:
`model` holding short keys written in escapes, each decoded with
`json.loads` when its value opens.
