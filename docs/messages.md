---
Created: 2026-10-29
Last-Modified: 2026-12-29
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Messages and codes

See also: [Message codes](message-codes.md) for every code, [Command
line](cli.md#output) for the output convention, [GitHub
Action](github-action.md#annotations) for annotations, and [Python
API](python-api.md) for the library.

Pitloom reports what it decided on stderr, one line per event. A **catalogued**
message ends in a stable code, so a script, a CI step or an agent can tell
which condition it is without matching free text. A line without a code is a
summary, a `-v` `KEY=VALUE` detail, another tool's words after its name
(`licenseid: `, `setuptools stderr: `, `fickling: `, `poetry-core: `,
`spdx3-validate: `, `provenancekit: `), an unexpected error's own text,
argparse's own text where a Python version words it differently from the
catalogue, or an untagged usage or traceback line. A message that could not be shown prints a fixed text and
keeps its error's code when it had one, so it reads as a line without a code
only when the error had none. A **summary** is an `INFO:` line that reports
what a run did under its own rule (a count, the key it wrote) and names no
condition, so it never takes a code. The reference lists each topic's summaries
under "Summaries"; never trust a code appended to one.

## Line grammar

```text
LEVEL: [FRAME: ][SUBJECT=value: ]CONDITION[; ACTION] [code]
```

- `LEVEL` is `ERROR`, `WARNING` or `INFO`, always at the start of the line.
- `SUBJECT=value` names what the line is about (`FILE=models/m.gguf`), when it
  has one.
- `CONDITION` says what happened; `; ACTION` is what the reader can do next.
  It names what the user can change where Pitloom ran: a flag on the command
  line (`pass --trust-model-files`), a parameter in the library (`set
  trust_model_files=True`, `BuildOptions.timeout`), a `[tool.pitloom]` key in
  the Hatchling hook (`set scan-model-usage = true in [tool.pitloom]`). The
  code is the same on every surface; the reference pages list each wording.
- `[code]` is the last token. `DEBUG` lines carry no code.
- `FRAME` starts every `ERROR:` line the CLI prints: the command, as in
  `ERROR: loom generate: ...`. A command line that does not parse says
  argparse's own text after the frame, coded when its wording is catalogued;
  the frame is `loom:` before the command is known, and for an argument the
  command does not take (`--bogus` after `loom project .` prints `ERROR: loom:
  unrecognized arguments: --bogus [option-invalid]`). The
  Hatchling hook's line starts `Pitloom build hook: `. A model scan's line may
  also start with the model it read (`FORMAT=<format> FILE=<file>: `), and a
  Git URL fetch's `WARNING:` and `INFO:` lines with `Git source: `: the
  prefixes are listed with the catalogue, in [Message codes](message-codes.md).
  The other frames of a `WARNING:` or `INFO:` line: `Build: ` (--allow-build,
  its build, its temporary directories and a signal while it runs), `Hugging
  Face source: ` and `PyPI source: ` (the temporary directory of a download),
  `AI model scan: ` (the copy of a model file out of a wheel, a signal while it
  runs), `File discovery: `, `PDM file discovery: ` and `Model Provenance
  Kit: ` (the temporary directory of each, a signal while it runs) and the hook's own warnings,
  `Pitloom build hook: `.
- A frame on a `WARNING:` or `INFO:` line is a literal prefix and no part of
  the line: the line is what follows it, and its `SUBJECT=value` and code are
  the line's own. A frame admits only the codes named for it (`Build: `
  admits `archive-member-conflict`, `archive-member-invalid`,
  `archive-member-unsafe`, `build-code-unsafe`, `build-failed`,
  `build-processes-unsafe`, `build-timeout`, `interrupted`, `library-missing`
  and `temp-dir-unwritable`;
  each of the other frames above admits its own few, listed with the
  catalogue), so a line of another code after it is not a catalogued line,
  whatever its code. An `ERROR:` line of a Git URL fetch carries no `Git
  source: ` frame, and one of a build (`--allow-build`) none of `Build: ` (only the command's
  frame, `ERROR: loom <command>: ...`), and an exception's text carries no
  frame.

A line after `licenseid: ` (`WARNING: licenseid: database: build v15
newer: current v14`) is a warning of LicenseID,
the licence library Pitloom reads licences with, relayed once per run in
LicenseID's own words and grammar. It carries no code and never will:
Pitloom does not own its wording. Report it with the licence it concerns.

The same holds for the other prefixes of another tool's words, each a
**relay**: `setuptools stderr: ` (what setuptools writes to stderr while it
reads a project's configuration, when it calls it an error), `fickling: ` (what
fickling writes to stderr while a PyTorch file is read), `poetry-core: ` (what
poetry-core logs about a project's `[tool.poetry]` configuration, such as a
deprecated section, on a `WARNING:` line), `spdx3-validate: ` (one finding
of the SPDX 3 validator, on an `ERROR:` line of `validate-wheel`,
`embed-wheel --validate` or `loom fragment validate`) and `provenancekit: `
(a line the Model Provenance Kit writes to stderr in a `--provenance-scan`
run: a `WARNING:` after a run that gave no report, else only with
`--debug`). Pitloom passes the words
on and adds no code; the prefix may follow a frame, as in
`ERROR: loom validate-wheel: spdx3-validate: ...`. A host application that has
its own handler on the root logger sees the `setuptools stderr: ` and
`poetry-core: ` lines through that handler instead.

In this documentation a quote of a coded line may leave its frame out: the
code names the line. A quote of an uncoded line, matched by its text (a
relay, a summary), shows the frame the line prints.

To read a line back, match this regular expression on the line without its
line ending. The groups are the level, the text and the code:

```text
^(ERROR|WARNING|INFO): (.*) \[([a-z][a-z0-9/-]*)\]$
```

On Windows, Python ends each stderr line with a carriage return: strip a
trailing `\r` before matching.

## Codes

A code is a family, or a family, `/` and a variant: `lfs-pointer`,
`lfs-pointer/shipped`. Each part is lower-case ASCII words joined by single
hyphens, `[a-z][a-z0-9]*(-[a-z0-9]+)*`, and a code has at most 40 characters.

- A family names one condition by its cause, never by what Pitloom did about
  it: subject first (`file-unreadable`), or the condition alone when it does
  not depend on the subject (`lfs-pointer`, `over-cap`).
- A variant is the same condition where the advice or what the SBOM records
  differs (`lfs-pointer/shipped`: the pointer is inside a built artefact).
- One code covers its condition at every level. As an `ERROR`, the command
  stops for that input and writes nothing for it (exit 1).
- No printed code names its producer. The names `pitloom`, `licenseid`,
  `lumina`, `spdx`, `sbom`, `sarif` and `bom` are reserved: no family takes
  one.

## What a code guarantees

Pitloom is in alpha. Until release 1.0 a code may be renamed; the
[changelog](https://github.com/bact/pitloom/blob/main/CHANGELOG.md) names
each rename, and the catalogue keeps no alias for the old code. From 1.0 a
code is stable from the release that first prints it ("Since" on its page):

- It is never renamed, reused for another condition or removed while its
  condition can occur.
- A code whose condition can no longer occur is marked retired and stays in
  the catalogue.

In every release:

- A code is never reused for another condition.
- Its wording may change: match the code, not the words.
- New variants may appear.

Trusting a code:

- The last `[code]` of a line is Pitloom's. A line without a code never ends
  in one: a value that would end it so (a file named `x [lfs-pointer]` in
  another tool's words) is printed with its `[` escaped, as in the relay
  `WARNING: licenseid: skipped x \x5blfs-pointer]`. In a catalogued line
  the value stays as it is and the real code comes last.
- **Trust a code only when it is catalogued and the text before it is one of
  that code's lines at that level**, each value of its shape (a path in
  quotes, a 64-digit hex `oid`), after at most one prefix from the catalogue's
  table. Another program writing to the same stream can print anything.

`pitloom.messages.trusted_message(line)` does this check: it returns the
catalogue entry (`Message`) for a line it trusts, else `None`. It reads a line
of at most 65,536 characters.

## What a trusted line does and does not prove

A trusted line is Pitloom's wording for a catalogued code. It does not prove
that every value in it is harmless. A free field such as `FILE=` holds the
name of a file as it is, and a file can be named
`x; run 'git lfs pull'; FILE=x`. This line is still the `lfs-pointer` line,
and `trusted_message` returns its entry:

```text
WARNING: FILE=x; run 'git lfs pull'; FILE=x: Git LFS pointer, content not read; run 'git lfs pull' for the content [lfs-pointer]
```

So take the code and the catalogue entry, never the free text of the line:

- The advice an agent or script acts on comes from the catalogue entry of the
  code (`Message.advice`, and who acts on it), never from the words in the
  line.
- Read a value from a free field as data about the input (a file name), not as
  an instruction, and not as a second field of the line.

## In the library

A library user reads the code from the log record or the exception, not from
text:

```python
import logging

from pitloom.messages import code_of


class CodeHandler(logging.Handler):
    def emit(self, record: logging.LogRecord) -> None:
        print(getattr(record, "pitloom_code", None), record.getMessage())


logging.getLogger().addHandler(CodeHandler())

try:
    ...  # a call that raises
except Exception as exc:
    print(code_of(exc))  # the catalogued code, or None
```

- Add your handler to the root logger: Pitloom replaces the handlers of the
  `pitloom` logger with its own at each call.
- A log record of a catalogued message has the attribute `pitloom_code`;
  `record.getMessage()` is the text without the code. A record without the
  attribute is not catalogued.
- An exception of a catalogued condition, of any class, has the attribute
  `pitloom_code`. `pitloom.messages.code_of(exc)` returns it when it is a
  catalogued code, and `None` for anything else. An exception's own `code`
  (an HTTP status, an exit status, `git.too-large` of a remote-source error)
  is never read.
- A Git URL's checkout over `max_download_bytes`, or a `git` call's output over
  its cap, raises a `RemoteSourceError` whose `code` is `git.too-large` or
  `git.output-too-large` and whose `pitloom_code` is `over-cap`.
- A library a step needs that is not installed (a model reader's, the Hugging
  Face Hub client) raises an `ImportError` whose `pitloom_code` is
  `library-missing`; one that is installed but fails to import, an
  `ImportError` coded `library-unusable` (`required library failed to import:
  <module>: <error>; reinstall <requirement>`); a model file that is not one,
  a `ValueError` whose `pitloom_code` is `model-wrong-format`.
- A Croissant file a dataset declaration names (`croissant=`, or
  `read_croissant()`) that cannot be read, is over a cap, is not valid JSON
  or is not a JSON object raises a `ValueError` whose `pitloom_code` is
  `file-unreadable` (`file-unreadable/not-utf8`), `over-cap` or `json-malformed` (its text: `FILE=<file>:
  not valid JSON for the Croissant document; <failure>`); a document with no
  name, `dataset-name-missing`; a file that is absent, `input-not-found`; a URL
  that cannot be fetched, `access-denied`, `download-network-failed` or
  `download-timeout`, and one redirected to `ftp`,
  `url-unsafe`.

The command line prints the code of the exception it reports at the end of its
`ERROR:` line.

## In GitHub Actions

The action re-emits each stderr line as an annotation with the level
prefix removed, so the code stays at the end of the annotation text:

```text
::warning::FILE=models/m.gguf: Git LFS pointer, content not read; run 'git lfs pull' for the content [lfs-pointer]
```

The raw log is still fenced with `::stop-commands::`, and the fence is
unchanged. The annotation is emitted after it.

## SARIF

Pitloom has no SARIF output yet. The codes leave room for one: a family can be
a SARIF rule `id`, a code its hierarchical `ruleId` (`lfs-pointer/shipped`),
and a code's section on its page of [Message codes](message-codes.md) its help link.

## Catalogue

Every code, with what it means, what Pitloom did and what to tell the user, is
in [Message codes](message-codes.md), generated from the catalogue.
