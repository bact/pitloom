---
Created: 2026-12-30
Last-Modified: 2026-12-30
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Field notes: reading setup.py and setup.cfg without running them

See also: [README.md](README.md) (index of these notes),
[determinism-and-parsing.md](determinism-and-parsing.md) (`%` in `setup.cfg`,
one-line lists, a keyword over an option),
[evidence-levels-and-provenance-of-absence.md](evidence-levels-and-provenance-of-absence.md)
(why a value is missing), [../setuptools-support.md](../setuptools-support.md)
(the design and the table of differences from setuptools),
[../../design/setuptools-config-followups.md](../../design/setuptools-config-followups.md)
(open gaps).

A `setup.py` is a program and a `setup.cfg` is data with two small
directives. Pitloom reads both as text: `ast` for the first, `configparser`
for the second. These items are what that gives, what it cannot give, and
what the SBOM should say then.

How each item was checked is marked:

- **Run**: a throwaway project, `loom project <dir> --offline`, on `main` at
  eaae11b53 (2026-12-30, Python 3.13.18), against the `METADATA` that
  setuptools 84.2.1's `prepare_metadata_for_build_wheel` writes for the same
  files. 56 projects; three of them (a constant name, an over-cap version in
  `setup.py` and in `[project]`) have no `METADATA` to compare.
- **Read**: the code or a test on that commit.
- **Record**: a PR body, a commit message or an as-built page only.

## 1. What a literal reader gets, and how it can be wrong

1. **One unreadable element costs the whole list.** (Run.)
   `install_requires=["six>=1", *X]` gives no dependency at all, not `six`:
   a list missing its unreadable part would be stated as complete. The same
   for `["six>=1"] + ["click"]`, though both halves are literals, and for
   `classifiers=[...] + []`. Each has one `WARNING:` (`setup() keyword
   install_requires is not a literal; treated as undeclared
   [metadata-invalid]`).
   Do: take a container whole or not at all, and say which keyword was lost.

2. **"Not read" and "none" differ by one provenance entry.** (Run.)
   The SBOM of the project above and that of one with
   `install_requires=[]` hold the same packages and relationships. They
   differ in one entry: the empty list has a `dependency` claim (`Source:
   setup.py | ... | Location: install_requires`), the unread one has none.
   The warning is on stderr only, so a reader of the file alone must know
   that a missing claim means "not known".
   Do: write an unread field into the document as such; stderr does not
   travel with an SBOM.

3. **The fallback can state a list the build never uses.** (Run.)
   With the same unreadable `install_requires` in `setup.py` and
   `install_requires = old-dep` in `setup.cfg`, the SBOM has `old-dep`.
   The built wheel has `six>=1` and `b` and no `old-dep`: the keyword
   overrides the option, whatever its form. Treating an unreadable keyword
   as undeclared is documented and warned of, but the value that takes its
   place is one setuptools drops.
   Do: tell "the keyword is absent" from "the keyword is present and not
   readable"; in the second case the lower source is a guess.

4. **The first call named `setup` is not always the right one.** (Run.)
   `iter_setup_calls` matches the name only, in `ast.walk` order.
   - `log.setup(name="notit")` above the real call gives a package `notit`
     with no version and no dependency; the wheel is `demo` 1.0 with `six`.
   - `ast.walk` is breadth-first: a real `setup(name="real", version="1.0")`
     inside two nested `if` blocks loses to a never-called
     `def old(): setup(name="old", version="0.1")` below it. The SBOM says
     `old` 0.1.

   Neither run prints a line. The first form is a listed gap in
   [../setuptools-support.md](../setuptools-support.md); the second is
   not.
   Do: with more than one match, say so; "first" in a tree walk is a depth
   order, not a source order.

5. **A number loses its last zero before anyone sees it.** (Run.)
   `version=1.10` is the float 1.1, so Pitloom writes `1.1`, and so does the
   wheel. Correcting it to `1.10` would disagree with the artefact.
   Do: convert as the build tool does, faults included.

6. **A blank and an empty string are two cases.** (Run.) `description=""` and `license=""` defer to
   `setup.cfg`, as in setuptools. `description="  "` is taken as given by
   setuptools, which writes a blank `Summary`; Pitloom warns and uses
   `setup.cfg`'s. `version=""` is not a way to defer in a build: setuptools
   84.2.1 stops with `InvalidVersion`, where Pitloom uses `setup.cfg`'s.
   Do: test the empty value of each field alone; one rule does not fit
   `version`.

7. **A parser limit is not a syntax error.** (Run, but for 3.10.)
   A description in 300 brackets gives `Python not parsed; nested too deeply
   for this Python's parser [metadata-malformed]`, and `setup.cfg` is read
   alone. Before #974 the line said "not valid Python", and on Python 3.10 a
   deeper expression ended the process (record: the CHANGELOG and
   [extraction-and-fragments-fixed.md](../../design/known-bugs/extraction-and-fragments-fixed.md)).
   3.10 checks no depth while it builds the tree, so a long text is parsed
   there on a thread with a larger stack (read: `python_parse.py`).
   Do: name the limit of your own parser as yours, and test hostile nesting
   on the oldest supported version.

## 2. `file:` and `attr:`

1. **A version in a docstring is taken for the version.** (Run.) `version =
   attr: demo.__version__`, with this module:

   ```python
   """Set it as:

       __version__ = "9.9.9"
   """
   __version__ = "1.0.0"
   ```

   The SBOM says 9.9.9; the wheel is 1.0.0. The same through
   `[tool.setuptools.dynamic] version = {attr = ...}`. Nothing is printed.
   The reader looks for lines that assign the name and parses each alone
   (`_assignment_starts`, at most 256 characters a line), so that a hostile
   module is never parsed whole. That is safe against depth, but a line
   taken alone does not know that it is inside a string. A commented-out
   line is handled (run: 1.0.0).
   Do: a line scanner needs the tokenizer's state from the start of the
   file, or a check that the line is not in a string.

2. **An indented assignment is not the module's.** (Run.) `__version__ =
   "9.9.9"` as a local of a function above the real one also wins. In
   `try: from ._v import v as __version__` / `except ImportError:
   __version__ = "0.0.0"`, the SBOM says 0.0.0 and the wheel 4.5.6: the
   fallback for a broken checkout is recorded as the release. setuptools'
   static reader looks at the top level of the module only
   (`StaticModule._find_assignments`, read in 84.2.1). The test
   `test_attr_directive_reads_each_assignment_form` has an `indented` case
   and its docstring says that setuptools reads every form statically; for
   that case it does not. The older follow-ups page lists the `def` form.
   Do: compare a static reader with the tool's own static reader, form by
   form, not with the value alone.

3. **Unread and said is the better failure.** (Run.) A tuple version
   (`VERSION = (1, 2, 3)`) and a `package_dir` of `lib` are not read. Each
   gives `dynamic version (metadata.version) not read without a build; the
   SBOM states none, one of a built wheel does [dynamic-field-needs-build]`.
   So does `use_scm_version=True`. Before #971 the version was missing or
   wrong "and nothing said so" (record: the PR body).
   Do: prefer no version and a line to a likely version and none.

4. **One directive is resolved, its neighbour is not.** (Run.)
   `description = file: d.txt` gives a package described as `file: d.txt`,
   with no line; the wheel's `Summary` is the text. The conflict check knows
   it: a `file:` description is not compared with `setup.py`'s, since its
   text is not known (#815). `version`, `classifiers`, `long_description` and
   requirements do read `file:`.
   Do: where a directive is not supported, drop the value; its syntax is
   not a description.

5. **A version file is copied unchecked.** (Run.) `1.2.3 # rel` and
   `\ufeff1.2.3` (a byte-order mark) become the package version. Both builds
   fail, "does not comply with PEP 440". The only lines printed are of file
   discovery (`Setuptools file discovery failed; ...`), which name the cause
   but not that the SBOM has the value. A requirements file with the same
   mark gives its requirements (run), though setuptools fails on that too.
   Do: validate a version where it is read, whatever route it took.

6. **A one-line requirement loses its marker.** (Run.)
   `install_requires = six; python_version < "3"` on one line is a list of
   two, split at `;`. setuptools fails on it ("Ambiguous requirement
   marker"). Pitloom keeps `six`, now with no condition, and skips
   `python_version < "3"` as "not a PEP 508 requirement". On a line of its
   own under the key, the marker is kept. The same split applies to the text
   of a one-line `file:`.
   Do: when a skipped entry looks like a marker, the entry before it is
   wrong too.

## 3. Which file speaks

1. **Three files, two rules.** (Run.) `setup.py` over `setup.cfg` is decided
   per option. `pyproject.toml` over both is decided by its `[project]`
   table: with a name there, the others are not read, as in a build. A
   `setup.cfg` that states version 1.0, a description, MIT and `six` beside
   `[project]` 3.0 adds nothing to the SBOM or to the wheel, and Pitloom
   prints nothing of it.
   Do: write the two rules down apart; "pyproject wins" hides the first.

2. **`dynamic` opens the door again, and not all of it is read.** (Run.)
   With `dynamic = ["version", "description", "license", "dependencies",
   "authors", "urls"]` and all six in `setup.cfg`, the wheel has all six.
   The SBOM has the version (since #971) and the dependencies; the
   description, licence, author and URL are missing with no line. A dynamic
   version stated by both files is `setup.py`'s (2.0 over 1.0), as built.
   Do: for each field that a manifest hands on, read it or say that it was
   not read; a warning for the version alone hides the rest.

3. **The two options of one person can come from two files.** (Run.)
   `setup.py` has `author="Bob"`, `setup.cfg` has `author = Ann` and
   `author_email = ann@example.org`. The wheel, and so the SBOM, has Bob at
   Ann's address: a person neither file states. The SBOM shows it, since the
   `author` field has two claims, one per file, and a conflict record of the
   names.
   Do: follow the artefact, and keep a claim per source, so that a reader
   can see how the pair was made.

4. **The lower file can win, by label.** (Run.) `url` in `setup.py` and a
   `Homepage` in `setup.cfg`'s `project_urls` are two options to setuptools,
   and the wheel has both. The SBOM has one home page, `setup.cfg`'s: the
   conflict record has it `selected` and `setup.py`'s `passed-over`. In the
   same way a `license` field in `setup.cfg` beats a classifier in
   `setup.py`.
   Do: state the kept source in each record; do not derive it from a file
   order.

5. **Two spellings of a key are not one.** (Run.) `author-email`,
   `home-page` and `install-requires` are still read by setuptools 84.2.1.
   Pitloom ignores all three, silently: the wheel has the address, the home
   page and `six`; the SBOM has none. `setup(license_expression="MIT")` is
   ignored in the same way.
   Do: list the keys of a section that you do not know, at least once.

## 4. Agreement, conflict, placeholder

1. **Three fields were compared, the others dropped in silence.**
   (Record: #815; run.) Name, version and licence had conflict records;
   a different description, author or URL in `setup.cfg` was dropped with no
   word. An inventory had listed the description and the URL, from one scratch
   project where every option differs
   ([joined-fields.md](../../design/provenance-taxonomy/wiring-step-4/joined-fields.md)).
   Now one project with five differences gives five `WARNING:` lines and five
   `conflict/1` records, each with one `selected` and one `passed-over`
   candidate and the rule `source-order`.
   Do: keep a fixture where every field differs, and count the records.

2. **What must not be a conflict took the review.** (Record: a commit of
   #815, "Fix setuptools conflict cases found in review"; both cases run.)
   `author_email = "Ann <ann@example.org>"` against `author = Ann` and
   `author_email = ann@example.org` differ option by option and name one
   person: no record. The mirror was also wrong: an invalid address that
   hides a real one (`not an address` over `ann@example.org`) is a
   difference, and is now recorded.
   Do: compare what the fields mean together, then look for the case where
   that comparison hides something.

3. **Agreement is silent, and leaves no trace.** (Run.) `Demo_x`, `1.0.0`,
   `"A  b"` and `MIT License` in `setup.py` agree with `demo-x`, `1.0`,
   `A b` and `mit` in `setup.cfg`: no record, no conflict line, and
   `setup.py`'s spelling is written. The claim names `setup.py` alone; that
   a second file says the same is not in the SBOM.
   Do: compare by each field's own equality; decide on purpose whether
   corroboration is worth a record.

4. **A difference can be left out on purpose.** (Run.) A different
   `python_requires` gives no record, since no element of the SBOM holds the
   value. A different `install_requires` gives none either: `six==1.10` in
   `setup.py` over `six==1.16` and `click` in `setup.cfg` leaves `six` 1.10
   and no mention of `click`. The wheel is the same.
   Do: document which fields are compared, not only how.

5. **`UNKNOWN` is a missing value, not a rival.** (Run; record: #732, #796,
   #800.) Old setuptools wrote `UNKNOWN` for an unset field. Pitloom had
   taken it from `setup.py` over a real `1.0.0`, with a PURL
   `pkg:pypi/p@UNKNOWN` that names no release and a conflict record. Now a
   name, version and licence of `UNKNOWN` in `setup.py` give way to
   `setup.cfg`'s, with no record and no line. Both corpora of the #732 proof
   had no such version: 151 and 312 runs showed no difference, so the
   hand-made table was the only evidence
   ([placeholder-version-as-built.md](../../design/provenance-taxonomy/wiring-step-8/placeholder-version-as-built.md)).
   Do: a sweep that shows no change proves nothing of a case the corpus does
   not hold.

6. **Letter case decides whether it is a placeholder.** (Run.) `unknown` in
   lower case is a real version here: it wins over `1.0`, with a conflict
   record, and is written. A build refuses both words (`InvalidVersion`).
   Do: a word table needs its letter case per field, and a value that no
   build accepts should not win over one that it does.

7. **Three sources, one record.** (Run; record: #725.) With `setup.py` 2.0,
   `setup.cfg` 1.0 and an in-tree `.egg-info` 3.0, one record has three
   candidates, but two `WARNING:` lines are printed, one per comparison.
   Do: join comparisons that have one winner and one rule.

## 5. Requirements that go missing

1. **Same requirement, two fates.** (Run.) `a==1.<700 digits>` is over the
   640-digit cap. In `[project]` the package `a` is kept with no version. In
   `setup.py` or `setup.cfg` it is left out. The line is the same for both
   (`larger than the 640-digit version-number cap; not parsed [over-cap]`)
   and does not say that a dependency is gone. It is an open bug
   ([extraction-and-fragments.md](../../design/known-bugs/extraction-and-fragments.md)),
   found, by its own entry, while reading the user pages.
   Do: a line about a cap says what the output lost.

2. **A build failure becomes a skipped line.** (Run.) `foo bar`, `-r
   more.txt` and `-e .` in a listed file each stop setuptools. Pitloom skips
   them, one `WARNING:` for the option lines and one for `foo bar`, and does
   not follow `-r`. File discovery, which asks setuptools, then fails, with
   two more lines.
   Do: an SBOM of a project that cannot be built is still useful; say each
   thing that was left out.

3. **A URL with no name is not a package.** (Run; #962.)
   `https://user:password@host/x.whl` as a requirement had put the password
   in a package's name, PURL and comment (record: the CHANGELOG). It is now
   skipped, and the line shows `https://***:***@h.example/x.whl`.
   Do: check a string before it becomes a name; the name is copied into
   every identifier.

4. **A split list needs a source per requirement.** (Run; #889.)
   `install_requires` from `setup.py` and extras from `setup.cfg` had named
   both files for each package (record: the PR body). Now `six==1.10` has
   claims from `setup.py` only and `click==8.0` from `setup.cfg` only.
   Do: carry the source with the item, not with the list.

## Not checked

From records alone, not run or read in code again:

- the behaviour before each PR (sections 1.7, 2.3, 4.1, 4.2, 4.5, 5.3 and
  5.4): no old version was installed;
- the crash on Python 3.10 (section 1.7);
- the run counts of the #732 proof (section 4.5);
- the scratch project of the inventory (section 4.1).

Read in code, not run: the parse on a larger stack (section 1.7), and
setuptools' own top-level reader (section 2.2).

Not checked at all:

- Windows, macOS, and any Python other than 3.13;
- setuptools other than 84.2.1;
- how often each form occurs in real projects: every project here is made by
  hand;
- the sdist, wheel and Hatchling hook routes, which do not merge these two
  files;
- `setup()` keywords that only list files (`packages`, `package_data`): see
  [../backend-file-discovery-validation-setuptools.md](../backend-file-discovery-validation-setuptools.md).
