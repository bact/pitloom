---
Created: 2026-12-24
Last-Modified: 2026-12-24
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# How a list of licences is read: one table, and the page generated from it

See also: [license-rules.md](license-rules.md) (sources and cascade),
[root-licence-conclusion.md](../implementation/root-licence-conclusion.md)
(decision 11: a `CITATION.cff` list is `OR`),
[output-plan.md](provenance-taxonomy/wiring-step-7/output-plan.md) (7.2c, 7.3b).

**Status:** slice A and the rulings on questions 1 and 2 are built
([as built](#as-built-slice-a)); the rest is a design. Asked for by the owner on 2026-12-24:
one place in the code that holds how each format's list of licences is read,
the user's page generated from it, each row with a link to the format's own
specification, and Hugging Face covered in full. Slices A and B change no SBOM
and are started. Questions 1, 2 and 4 are ruled (owner, 2026-12-24): each licence of
several classifiers, and of a model card list, is declared on its own and
nothing is concluded, before 0.26.0; `/` stays `OR` for 0.26.0. Questions 3 and
5 and the `codemeta.json` list are open.

**How this was checked.** Tree `root-licence-conclusion` at 365fcd5b0,
LicenseID 0.10.3 installed. **run**: a command on that tree (`loom project` on
a scratch project, or the reader function called directly); **read**: the code
only. Specifications were fetched on 2026-12-24 from the publisher's site or
its source repository's default branch; a quotation is verbatim.

## 1. Inventory: what Pitloom did before the table

Rows 1 and 13 and the model card rows have changed since ([as
built](#as-built-slice-a)). "Stated" is whether a user can learn the reading from a message or a `docs/`
page. Paths are under `src/pitloom/`.

| # | Source | Decided at | What happens | Stated to the user |
| --- | --- | --- | --- | --- |
| 1 | Several `License ::` classifiers (`pyproject.toml`, `setup.cfg`, `setup.py`, Hatchling, `METADATA`, `PKG-INFO`, PyPI JSON) | `extract/_core_metadata.py:214`, `extract/license_refs.py:85` | **AND**, sorted. run: `MIT License` + `ISC License (ISCL)` gives `ISC AND MIT` declared **and concluded** (`Rule: sole-statement`); with a name that is no id, declared only | `WARNING: ... assuming AND` (`license-ambiguous`) |
| 2 | Classifiers under `[tool.poetry]`, no `license` | `extract/project/poetry.py:369` | run: nothing declared | no (in "Not done here" only) |
| 3 | One text value with a separator (`project.license.text`, `License`, `setup.cfg`, GGUF, a card) | LicenseID `resolve`, called from `extract/_license_resolve.py` | run: `MIT/Apache-2.0` is **OR** and concluded (`separator`, "slash as OR", in every format); `and`/`or` words as written; `,` `;` `&` `\|` and a space are licence text, nothing concluded | `INFO: ... read as ... (separator, reorder)`; no docs page says `/` is OR |
| 4 | `[tool.poetry] license` as an array | `extract/project/_poetry_fields.py:54` | run: refused, ignored | `WARNING:` (`metadata-invalid`) |
| 5 | `setup(license=[...])` | `extract/project/setuptools_py.py:198` | run: refused, undeclared | `WARNING:` (`metadata-invalid`), printed twice |
| 6 | `CITATION.cff` `license` list | `extract/_license_detect.py:162` | run: **OR** (`Apache-2.0 OR MIT`), declared and concluded | `docs/licence-decision-rules.md` line 78 |
| 7 | `CITATION.cff` `license` as an expression | `extract/_license_detect.py:158` | run: ignored | no |
| 8 | `codemeta.json` `license` list or object | `extract/_license_detect.py:176` | run: ignored | no |
| 9 | Several licence files of the project (`LICENSE` and `COPYING`) | `extract/_license_root.py:346`, `extract/_license.py:198` | run: **separate**; each declared, nothing concluded when they differ | `docs/licence-decision-rules.md` |
| 10 | Several licence files of a dependency or a Hub model | `extract/_license.py:117` to `140`, `extract/remote/huggingface_fetch.py:326` | read: **first** file that reads; later files not declared | partly (file order is described) |
| 11 | One file holding several licence texts | `extract/_license_text_match.py:353` | run: nothing declared from it, the search stops | `INFO:` (`license-ambiguous/several-texts`) |
| 12 | `LICENSE-MIT` beside `LICENSE-APACHE`; PEP 639 `license-files`; `License-File` of the project's own wheel | `extract/_license_detect.py:39` (stems `LICENSE`, `LICENCE`, `COPYING`, `COPYRIGHT` only) | run: not read; nothing declared, also when `license-files` lists them | no |
| 13 | A dependency with several classifiers and licence files | `assemble/spdx3/_deps_license_files.py:143` | read: the files are not read ("a dual licence"), and row 1 still records AND | no |
| 14 | Hub model card `license` list | `extract/remote/huggingface_fetch.py:433` | run: `str()` of the list. `['mit', 'apache-2.0']` is declared as the licence text `['mit', 'apache-2.0']`; `['mit']` too. Since #852 a list of several is refused (`card-malformed`) and one of one item is read | no. A defect |
| 15 | Local model card `license` list (`README.md` beside a model) | `enrich/readme.py:328` | read: ignored, no line | no |
| 16 | Dataset card or Croissant `license` list | `extract/dataset/licence.py:177`, `assemble/spdx3/dataset.py:213` | run: **separate**; each declared, with a package comment "does not say whether they combine as AND or OR" | the comment in the SBOM |
| 17 | Card `license: other` with `license_name`, `license_link` | model: `extract/remote/huggingface_field.py:353`; dataset: `extract/dataset/licence.py:117` | model, run: no licence from the name (kept as `hf.license_name`), files tried; dataset, run: the name, or `name (link)`, is the licence | no |
| 18 | Hub tags `license:*` | `extract/remote/huggingface_field.py:128` | read: not read as a licence (kept among `hf.tags`) | no |
| 19 | A model's `config.json` | `extract/ai_model/hf_config.py` | read: no licence key is read | n/a |
| 20 | GGUF `general.license` | `extract/ai_model/_gguf_licence.py:39` | run: an array is not read; `mit, apache-2.0` (what llama.cpp writes for a card list) is licence text with a `WARNING:`; `other` gives way to `general.license.name` | `WARNING:` |
| 21 | Safetensors, ONNX, TFLite, Core ML, PT2 | each reader | read: one string, as written; row 3 applies | n/a |
| 22 | Two `SPDX-License-Identifier` tags in one file | `extract/_file_headers.py:188` | run: **first**; the second is dropped | no line; `license-rules.md` only |
| 23 | REUSE: `LICENSES/`, `REUSE.toml`, `x.license` | none | run: not read; a `c.py.license` file's tag is declared for that file itself, not for `c.py` | no |
| 24 | Lock files, conda | none | read: no reader takes a licence from one; Pitloom reads no conda file | n/a |

### Where one question has two answers

1. **Several classifiers.** `_core_metadata.py:214` records AND and, when
   every name is an id, concludes it. `_deps_license_files.py:143` treats the
   same classifiers as "a dual licence" (a choice) and for that reason leaves
   the files unread. One of the two is wrong for every package.
2. **A card's `license` list.** Three readers, three results: the Hub model
   route writes the Python list as text (row 14), the local card ignores it
   (row 15), a dataset card declares each (row 16).
3. **Several licence files.** The project declares each (row 9); a dependency
   and a Hub model take the first (row 10). Known: 7.2c is to align them.
4. **`other` with `license_name`.** A dataset takes the name as the licence,
   a GGUF file takes `general.license.name`, a Hub model takes neither.
5. **A separator.** `/` is OR in any field of any format because Cargo once
   said so (row 3); `,`, which llama.cpp writes for a list, is nothing.

## 2. What each format's own specification says

`unstated` means the text read says nothing on how a list combines; it is not
a guess that the format has no view. "Reads" is whether Pitloom reads it today.

| Format, field | Reads | The specification's words | Reading | Source (version or date read) |
| --- | --- | --- | --- | --- |
| Trove classifiers, `License ::` | yes | PEP 301 and the `Classifier` field define a list of values and no relation between them. PEP 639 calls them "ambiguous" and says they do not address projects that "offer a choice of licenses" | unstated | <https://peps.python.org/pep-0301/> (Final); <https://packaging.python.org/en/latest/specifications/core-metadata/#classifier-multiple-use> (2.6); <https://peps.python.org/pep-0639/> (Final) |
| Core Metadata `License-Expression`; `project.license` string | yes | "Text string that is a valid SPDX license expression" | one expression | core-metadata, as above |
| Core Metadata `License` | yes | "Text indicating the license covering the distribution"; free text | unstated | as above |
| Core Metadata `License-File`; `project.license-files` | no | "Each entry is a string representation of the path of a license-related file." PEP 639: files "could include license text, author/attribution information, or other legal notices" | unstated (a file list, not a licence list) | as above |
| `[tool.poetry] license` | yes | A string; under `[project]`, "An SPDX expression" | one value | <https://python-poetry.org/docs/pyproject/#license> (read 2026-12-24) |
| setuptools `license`, `license_files` | yes, no | `license`: `str`; `license_files`: `list-comma` | one value; unstated | <https://setuptools.pypa.io/en/latest/userguide/declarative_config.html> (read 2026-12-24) |
| `CITATION.cff` `license` | yes | "When there are multiple licenses, it is assumed their relationship is OR, not AND." | **OR** | <https://github.com/citation-file-format/citation-file-format/blob/1.2.0/schema-guide.md#license> (1.2.0) |
| `codemeta.json` `license` | one id | `license` is `schema:license`: "A license document that applies to this content, typically indicated by URL." | unstated | <https://github.com/codemeta/codemeta/blob/3.0/codemeta.jsonld> (3.0); <https://schema.org/license> |
| Hugging Face model card `license` | yes | `ModelCardData`: "license (`str`, *optional*)". A list is not documented | unstated | <https://huggingface.co/docs/hub/model-cards#specifying-a-license>; `huggingface_hub` `repocard_data.py` (read 2026-12-24) |
| Hugging Face dataset card `license` | yes | `DatasetCardData`: "license (`Union[str, list[str]]`, *optional*): License(s) of this dataset." | unstated | <https://huggingface.co/docs/hub/datasets-cards>; `repocard_data.py`, as above |
| Card `license_name`, `license_link` | partly | "If license = other ..., specify an id for it here"; "specify \"LICENSE\" or \"LICENSE.md\" to link to a file of that name inside the repo, or a URL to a remote file" | one value each | <https://github.com/huggingface/hub-docs/blob/main/modelcard.md> (read 2026-12-24) |
| Hub tags `license:*` | no | No specification: the Hub computes them from the card | no official specification | none |
| `config.json` of a model | no | No licence key is documented. Measured 2026-12-24: of the 60 most downloaded Hub models, 40 have a `config.json`; none has a key containing "licen" | no licence field | none |
| GGUF `general.license` | yes | "License of the model, expressed as a SPDX license expression (e.g. `\"MIT OR Apache-2.0`)." | one expression | <https://github.com/ggml-org/ggml/blob/master/docs/gguf.md> (GGUF v3, read 2026-12-24) |
| Croissant `license` | yes | Cardinality MANY: "The license of the dataset." | unstated | <https://docs.mlcommons.org/croissant/docs/croissant-spec.html> (read 2026-12-24) |
| `SPDX-License-Identifier` tag | first | Annex E.4: "Multiple licenses can be represented using an SPDX license expression". Several tag lines in one file are not described | unstated (several tags) | <https://spdx.github.io/spdx-spec/v2.3.1/using-SPDX-short-identifiers-in-source-files/> (2.3.1, informative) |
| REUSE header; `REUSE.toml` | no | "one or more `SPDX-License-Identifier` tag-value pairs"; in `REUSE.toml` "a string or list of strings. Each string MUST be a valid SPDX License Expression" | unstated | <https://reuse.software/spec-3.3/> (3.3, 2024-11-14) |
| Cargo `license` | planned | "Using OR indicates the user may choose either license. Using AND indicates the user must comply with both licenses simultaneously." Footnote: "Previously multiple licenses could be separated with a `/`, but that usage is deprecated." | one expression; `/` is **OR**, deprecated | <https://doc.rust-lang.org/cargo/reference/manifest.html#the-license-and-license-file-fields> (read 2026-12-24) |
| npm `licenses` array | planned | Shown under "Not valid metadata"; "Those styles are now deprecated." | unstated | <https://docs.npmjs.com/cli/configuring-npm/package-json#license> (read 2026-12-24) |
| Maven `<licenses>` | planned | "If multiple licenses are listed, it is assumed that the user can select any of them, not that they must accept all." | **OR** | <https://maven.apache.org/xsd/maven-4.0.0.xsd> (4.0.0) |
| Composer `license` array | planned | "when there is a choice between licenses (\"disjunctive license\"), multiple can be specified as an array" | **OR** | <https://getcomposer.org/doc/04-schema.md#license> (read 2026-12-24) |
| RubyGems `licenses` | planned | "Note that the array itself does not state how the licenses combine." | unstated, in the format's own words | `lib/rubygems/specification.rb`, <https://github.com/rubygems/rubygems> (read 2026-12-24) |
| Debian `copyright`, `License` | planned | "separated by `or` when the user can chose between different licenses, and by `and` when use of the work must simultaneously comply" | words in one value | <https://www.debian.org/doc/packaging-manuals/copyright-format/1.0/> (1.0) |
| conda recipe `about: license`, `license_file` | planned | `license`: examples of one string only; `license_file`: "a YAML list for multiple license files" | unstated | <https://docs.conda.io/projects/conda-build/en/latest/resources/define-metadata.html#about-section> (read 2026-12-24) |
| R `DESCRIPTION`, `License` | planned | "Alternatives are indicated via vertical bars." | `\|` is **OR** | <https://cran.r-project.org/doc/manuals/r-release/R-exts.html#Licensing> (read 2026-12-24) |
| Go `go.mod` | planned | No licence field; the reference names only the `LICENSE` file copied into a module zip | no licence field | <https://go.dev/ref/mod> (read 2026-12-24) |

Not verified: how the `reuse` tool combines several tags, and what the Hub's
own code does with a model card list. Neither is a specification.

## 3. The table

A new module `pitloom/core/licence_list.py` (no import from `extract/`), one
frozen dataclass per row:

```python
Reading = Literal["AND", "OR", "separate", "unstated", "one"]

@dataclass(frozen=True)
class Spec:
    title: str                 # "Citation File Format"
    url: str | None            # None: the format has no official specification
    version: str | None        # "1.2.0", or None with `read`
    read: str                  # "2026-12-24", the day the words were read
    words: str                 # the quotation; "" when the text says nothing

@dataclass(frozen=True)
class ListReading:
    kind: str                  # stable key: "trove-classifiers", "citation-cff"
    source: str                # as the user's page names it
    field: str                 # "license", "Classifier"
    reading: Reading           # what the format says
    applied: Reading           # what Pitloom does; differs only with a ruling
    basis: str                 # "specification" | "Pitloom's choice"
    ruling: str | None         # "owner, 2026-12-24", when applied != reading
    item_expression: bool      # may one item be an SPDX expression?
    separators: Mapping[str, Reading]  # {"/": "OR"} for Cargo; {} otherwise
    spec: Spec
    reads: bool                # False: planned; kept out of the user's page
    since: str                 # release that first applied it
```

`LIST_READINGS: Final[Mapping[str, ListReading]]`, in the order of the page.

**One function.** `read_list(kind, items) -> ListedLicences`, where
`ListedLicences` holds `statements: tuple[str, ...]`, `joined: str | None`,
`assumed: bool` and the row. A reader passes the items as its source wrote
them, in order, and its `kind`; it never builds an expression itself.

- `AND` or `OR` from a specification: `joined` is the expression
  (parentheses round an item that is itself an expression), `assumed` false.
- `separate` and `unstated`: `joined` is `None`; each item is one declared
  statement and nothing is concluded from the list. This is what row 16 does
  today, and what `conclude()` already does with statements that differ.
- A single item, or items that are all the same licence: one statement.
- `one` with a list given: the value is not of the format; the reader's
  existing `metadata-invalid` line stands.
- `applied != reading` needs `ruling`; a test refuses a row without one.

A separator inside one text value (row 3) stays LicenseID's, but the row's
`separators` says which the format defines. Whether Pitloom should pass the
format to LicenseID, so that `/` is OR only where a format says so, is
question 4.

**Rulings the table must keep.**

| Ruling | Date | Row |
| --- | --- | --- |
| A `CITATION.cff` list is `OR` | owner, 2026-12-24 | `citation-cff`: `OR`, basis specification |
| Two statements that differ: both declared, nothing concluded, conflict recorded | owner, 2026-12-24 | every `separate` and `unstated` row |
| Every declaring file is declared (decision 7) | root-licence-conclusion.md | `licence-files` |
| A value that names no licence stays licence text, nothing concluded | owner, 2026-12-24 | an item `read_list` cannot read |
| Several classifiers: AND, with `license-ambiguous` | AND in 0.25.2; ruled 2026-12-24: each declared | `trove-classifiers`: `reading` and `applied` `unstated` |

**Checks.**

- `tests/test_licence_list_lint.py`, an AST scan of `src/pitloom` in the
  manner of `tests/test_provenance_builders_lint.py`: a string constant that
  is ` AND ` or ` OR ` (any spacing) used in `.join`, `+`, `%` or an f-string
  fails outside `core/licence_list.py`. Allowed by name: message text.
- Completeness, both ways. Each row with `reads` names its reader (a dotted
  path); a parametrised test gives that reader a two-item fixture and
  compares with `read_list`. And every licence source label
  (`LicenceOrigin`, the dataset and model `Field:` labels) is either a row's
  or in `SINGLE_VALUED`; a new label in neither fails.
- For each `AND`/`OR` row one test where only the reading is wrong and one
  where only the item order is, so a mutant of either dies.
- `spec.url` is `None` or an `https` URL whose host is in an allowlist in the
  test; a row with `url=None` has non-empty words saying there is no official
  specification. The generator prints those words, never a link.

**Keeping the links valid.** `tests/test_docs_links.py` checks relative links
and `blob/main` links only; no test reaches an external page. Add one test
marked `network` (through `tests/_network.py`): each `spec.url` answers 200
and the page still contains `spec.words`. It finds a moved page and a changed
specification alike. It runs where `network` tests run, not on every pull
request; a failure there is a row to read again, and the offline tests cannot
fail from it.

### As built: slice A

`core/licence_list.py` (the names and `read_list`), `core/_licence_list_types.py`,
`_licence_list_rows.py` and `_licence_list_planned.py`. No SBOM changes. It
differs from the sketch above where the sketch could not say what is:

- `applied` may be `first` (only the first item is read: two tags in a file, the
  licence files of a Hub model) and `one` for a list that is
  not read as a list. A row that differs from its format has a `ruling`, which
  for a reading older than the table says so, until its ruling is built.
- `basis` is not a field but `ListReading.by_specification`, so it cannot
  disagree with the row. `reads` is `status`: `read`, `not read` (Hub tags,
  `config.json`, REUSE, `license-files`: on the page) or `planned` (not on it).
- `since` is left out: nothing reads it, and the CHANGELOG has it.
- `read_list` drops an exact repeat only. A dataset card's rule that ignores
  letter case stays with its reader, or two classifiers could change an SBOM.
- `applied` is empty for a field that is not read. A format without a
  specification has the reading `unstated` or `one`.
- The model and dataset rows are in `_licence_list_models.py`, with a row for
  each model format that holds one licence text (Safetensors, ONNX, Core ML,
  TensorFlow Lite, PT2). `license_name` has a row for a dataset card (read) and
  one for a model card (not read as a licence).
- `/` in one value has a row, `slash-in-one-value`, though LicenseID reads it.
- Each reader that can meet a list is run on a list of two and compared with
  its row (`tests/assemble/test_licence_list_readers.py`); a field that only
  holds one text is not run.
- The lints find the ways a join or a reader is usually written, not every one.
- Found on the way, fixed with questions 1 and 2: `codemeta.json`
  `"license": "MIT/Apache-2.0"` was taken for a URL and gave `Apache-2.0`.

### As built: questions 1 and 2

- `extract/_license_root_list.py`: the classifiers of the first source that
  lists several, each read alone and declared, when no other statement of the
  metadata names a licence. `license_name` holds the names joined by `, ` as a
  place holder; the root rule reads the classifiers. A dependency goes through
  the same rule, so its licence files are now read beside them. The conflict is
  judged against whichever of them agrees best: an MIT `LICENSE` beside `MIT`
  and `ISC` classifiers is no conflict.
- `extract/card_licence.py`: one reading of a model card's `license`, for a Hub
  card and a local one. A list is each of its texts, repeats dropped whatever
  their letter case; a vague item (`other`) beside a named one is left out
  (`hf.license_raw` keeps it for a Hub card). An item that is no text, and a
  value that is neither text nor list, are `card-malformed`, on a local card
  too.
- `extract/_license_compare.py`: the one comparison of two sources
  (`differing`), each its field and its classifiers; the readers call it through
  `extract/project/_licence_sides.py`, the root rule directly. Before, each
  reader picked one statement of its own to compare, and the answers differed by
  surface. `tests/assemble/test_license_two_sources.py` holds each pair on every
  surface in both orders: add a pair there first.

Known, not changed:

- A field that names no licence beside one that does (`Proprietary` and
  `Zlib`): a conflict between `setup.py` and `setup.cfg`, an `INFO:` elsewhere.
  Whether `Proprietary` is a claim waits for the owner.
- Two *fields* of which one says more (`MIT` and `MIT OR Zlib`): the source read
  first is used, and the other's further licence is not said.
- `mit/apache-2.0` in lower case is licence text, not a choice as
  `MIT/Apache-2.0` is; a model card's ids are lower case.

## 4. The generated page

- Name: `docs/licence-lists.md`, title "How a list of licences is read".
- `mkdocs.yml`: under the same group, after
  `Licence decision rules: licence-decision-rules.md`. That page's sentence
  on `CITATION.cff` (line 78) becomes a link to the new page.
- Generator: `scripts/generate_licence_lists.py`, written whole like a
  message topic page: LF, no date of generation, no line starting with `<`,
  `--check` exits 1 with a unified diff. CI runs it as its siblings are run,
  through a test (`tests/scripts/test_generate_licence_lists.py`, after
  `tests/scripts/test_generate_claim_schemas.py`).
- Only rows with `reads=True` are printed. Planned rows stay in section 2 of
  this page, which a second, marked block of the same generator could keep in
  step later.
- `skills/*/SKILL.md`: grep for "classifier" and "CITATION" and point to the
  page; no skill states a reading today (to confirm in the slice).

Sample:

```markdown
# How a list of licences is read

Some files can name several licences in one field. Whether all of them
apply (AND) or you may choose one (OR) depends on the file's format.
Pitloom follows the format's own specification. Where it says nothing,
Pitloom declares each licence on its own and concludes none.

| Source | Field | Read as | Basis | Specification |
| --- | --- | --- | --- | --- |
| `CITATION.cff` | `license` | `OR` | "When there are multiple licenses, it is assumed their relationship is OR, not AND." | [Citation File Format 1.2.0](https://github.com/citation-file-format/citation-file-format/blob/1.2.0/schema-guide.md#license) |
| Hugging Face dataset card | `license` | each on its own | The format does not say. | [Dataset cards](https://huggingface.co/docs/hub/datasets-cards), read 2026-12-24 |
| Hugging Face Hub tags | `license:*` | not read | The Hub computes these tags; there is no official specification. | none |
| Trove classifiers | `License ::` | `AND` (assumed) | Pitloom's choice; the format does not say. A `WARNING:` names the assumption. | [PEP 301](https://peps.python.org/pep-0301/) |

A model's `config.json` states no licence: look at the model card and the
repository's licence files on Hugging Face.
```

## 5. Rows that would change an SBOM

| Row | Before | After | Ruling needed |
| --- | --- | --- | --- |
| Hub model card list (14) | declared: licence text `['mit', 'apache-2.0']` | `MIT` and `Apache-2.0` each declared, none concluded; `['mit']` is `MIT` | no for one item (a defect); yes for the shape of several (question 2) |
| Local model card list (15) | nothing | as row 14 | question 2 |
| Several classifiers (1) | `ISC AND MIT` declared and concluded | each declared, none concluded; or AND kept | **yes** (question 1) |
| `codemeta.json` list (8) | nothing | each declared, none concluded | follows the default; confirm |
| GGUF `a,b` (20) | licence text `mit, apache-2.0` | each declared, none concluded | question 3 |
| Two tags in one file (22) | first declared | each declared for the file | yes, small (question 5) |
| `/` in a Python field (3) | `Apache-2.0 OR MIT` concluded | licence text, unless the row has `/` | **yes** (question 4) |
| Dependency licence files (10), `other` with a name (17) | first file; three results | as the project | already 7.2c and 7.3b; not this work |

No change: `CITATION.cff` list, dataset lists, a project's licence files.

**If this waits past 0.26.0**, the release fixes in SBOMs that users keep and
merge: a concluded `A AND B` from classifiers that the format never stated
(new with this branch: run on the `model-provenance-kit` checkout, the same
project only declares it); the text `['mit', 'apache-2.0']`
and its `LicenseRef-loom-text-` id for a Hub model; `/` as OR in every
format; and, in the docs, one sentence about `CITATION.cff` with no page on
the others. Message code `license-ambiguous` and its `assuming AND` line are
part of the catalogue contract and would need a variant later instead of an
edit now. Nothing here adds a word to the provenance vocabulary: the readings
are values, and `Rule: sole-statement` stays.

## 6. Slices

Rates from `main`: #833 (4 files) took 1.1 h and #836 (40 files) 6.2 h from
first commit to merge, with two reviews and CI on three systems.

| Slice | Content | Files | Elapsed | Owner |
| --- | --- | --- | --- | --- |
| A | `core/licence_list.py` with every row of section 2; `read_list`; classifiers, `CITATION.cff` and dataset lists routed through it; the lint and completeness tests. No output change (a before/after sweep over the fixture projects proves it) | about 12 | 2.5 to 4 h | 15 min |
| B | Generator, `docs/licence-lists.md`, `mkdocs.yml`, the `--check` test, the `network` link test, link from `licence-decision-rules.md`, skills grep | about 8 | 1.5 to 2.5 h | 15 min to read the page |
| C | The defect: Hub and local model card lists through `read_list` (rows 14, 15), `codemeta.json` list (8); CHANGELOG | about 10 | 2 to 3.5 h | 10 min |
| D | Whatever questions 1, 3, 4 and 5 rule: classifiers, GGUF comma, `/`, two tags; message catalogue and generated reference with it | 10 to 20 | 3 to 6 h | 20 min of rulings |

A then B can merge before 0.26.0 with no behaviour change (4 to 6.5 h). C is
a defect fix and fits too. D depends on the rulings; question 1 is the one
worth settling before the release.

## Questions for the owner

1. **Several classifiers.** *Ruled as recommended, 2026-12-24, before 0.26.0.* The format does not say AND or OR. Today:
   `A AND B`, concluded when both are ids. Recommended: each declared on its
   own, none concluded, the `WARNING:` reworded; this is the rule for every
   `unstated` row and ends the contradiction with the dependency reader.
   Alternative: keep AND as "Pitloom's choice" but never conclude it.
2. **A model card `license` list.** *Ruled as recommended, 2026-12-24, before
   0.26.0.* (undocumented by Hugging Face for
   models). Recommended: as a dataset card, each declared with the comment.
3. **GGUF `mit,apache-2.0`**, llama.cpp's spelling of a card list.
   Recommended: read the comma as a list in this field only, `unstated`.
4. **`/` as OR outside Cargo.** *Ruled as recommended, 2026-12-24.* Recommended: keep for 0.26.0, state it on the
   new page as Pitloom's choice through LicenseID, decide narrowing later.
5. **Two `SPDX-License-Identifier` tags in one file.** Recommended: each
   declared, none dropped; after 0.26.0.
