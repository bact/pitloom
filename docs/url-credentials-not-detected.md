---
Created: 2026-12-23
Last-Modified: 2027-01-02
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Credentials in URLs, not detected

What the check of an SBOM and the masking of log lines do not find, or find
though it is no secret.

See also: [Credentials in URLs](url-credentials.md) (what is found, the modes,
how to accept a value).

Pitloom reads the shapes [listed there](url-credentials.md#what-is-found); these
are not detected, so keep such credentials out of URLs:

- A `/` in a password after the user name `localhost` or one with a `.`
  (`https://a.b:p/w@host/x`), before a host with no `.` (`https://u:p/w@host`),
  or after digits, punctuation or a word for a port
  (`https://u:12/w@host.example`): it reads as a host, a port and a path
  (`https://github.com:owner/repo@v1`). Any other is found
  (`https://u:p/w@host.example`). A `|` or a backslash in a password is found:
  a provenance note holding
  `foo @ https://user:pa|ss@example.invalid/foo.whl` is read back as written
  and masked (`URL=foo @ https://***:***@example.invalid/foo.whl`).
- A password that starts with `?` or `#` right after `user:` and holds `=` or
  `&` (`https://u:?a=b@host/x`): it reads as a host, an empty port and a query.
  Conversely, `https://host:?mirror@cdn/x` is found, and a message masks
  `host`: nothing tells a host and an empty port from a user name and an empty
  password. Accept its fingerprint.
- In a text that is more than the URL, a password with a space that reads as a
  host's port, then words: it starts with digits and no letter
  (`https://u:12 pw@host/x`), a word for a port (`PORT`, `<port>`, `$PORT`) or
  punctuation, or holds more than three spaces, or more than one after a user
  name with a `.`. Any other is found (`https://u:pass word@host/x`).
- A password with a space or a `/` in a URL of another scheme than `http`,
  `https`, `ftp`, `ftps`, `sftp` and `ssh` (`postgres://u:a/b@host.example`), or
  one with a space and a quote.
- A password of digits, then a `,`, `;` or quote, and more
  (`https://u:12,pw@host/x`), in an author field or a licence expression: it
  reads as a host and its port, then another entry
  (`https://host:443,ann@example.org`). In a URL field it is found.
- A percent-encoded URL that is a whole licence or classifier
  (`https%3A%2F%2Fu%3Ap%40host%2Fx`).
- A `user:password@host:path` address in a comment, a name or a licence
  expression (`MIT OR u:p@host:o/r`).
- A URL inside the text of a licence of several lines, or of one line of more
  than 500 characters: it is prose. One in a shorter licence of one line
  (`See https://u:p@host/x`, `Acme (https://u:p@host/x)`) or in an expression
  (`MIT OR https://u:p@host/x`) is found.
- The form with no `//` of any other scheme (`svn:u:p@host`), one with a tab or
  a line break in it, and a user name alone before a host with no `.`
  (`https:TOKEN@host`, as in `http:parser@2.9`). `https:u:p@host` is found.
- A password whose `@host` was left out (`https://u:p/x`): a `URL=` in a
  message shows `***` for it, but in an SBOM, a `FILE=` or other text it reads
  as a host and a wrong port.
- A `setup.cfg` extras line that starts with an scp-style address
  (`u:p@host:o/r = foo`): `configparser` reads it as an extra `u`.
- An scp-style address whose user is a bare token (`TOKEN@host:o/r`), or whose
  password holds a `/`, or a `:` after letters, digits, `.`, `-` or `_` only
  (`user:a:b@host:o/r`).
- What follows an `@` as written in a password with a `/`, `:`, quote or space
  after it (`https://user:P@ss/word@host/x`): `ss` reads as the host. Write the
  `@` as `%40`.
- A credential in a query value or fragment percent-encoded more than five
  times (a redirect chain may encode an ordinary URL that often, so it is not
  flagged); a message prints such a value as `***`.
- A query value that decodes to a time and a host-like word
  (`?v=10%3A30%40ab%3Ac`, which reads `10:30@ab:c`) is found as an scp-style
  password: accept its fingerprint.
- A secret-named pair at the start of a query value, plain or encoded
  (`?next=access_token=T`, `?next=access_token%3DT`): a value is no query, and
  search and filter values hold such pairs (`?filter=auth%3Dbasic`,
  `?u=key%3Dvalue`). After a `?`, `&` or `;` inside the value it is found
  (`?next=%2Fcb%3Ftoken%3DT`), and so is `key`, `auth` or `sig` there even when
  it holds no secret (`?return_to=%2Fsettings%3Fkey%3Dtheme`): accept its
  fingerprint.
- `state=` (OAuth's anti-forgery value) and CloudFront's `Policy=` and
  `Key-Pair-Id=` are no secret by decision: the `Signature=` beside them is
  found.
- An scp-style address after a direct reference's `@`
  (`foo @ alice:pw@host:o/r`); a URL or a PURL there is found.
- An access token with a variation selector (U+FE0F) inside it.
- An old Slack workspace or bot token without the digit groups (`xoxa-`,
  `xoxr-`): a word fits its shape.
- A GitLab (`glpat-`) or Google (`AIza`) key that lacks a digit, an upper-case
  or a lower-case letter: a word fits the shape otherwise. A legacy
  OpenAI key (`sk-` without `proj-`, `svcacct-` or `admin-`).
- In a provenance note, an scp-style address that starts after the first white
  space of the value (`! user:pw@host:o/r`). Log lines mask it.
- A credential in prose (a README, a description), but for an access token: see
  [What is not read](url-credentials.md#what-is-not-read). In another string
  that is no URL field (a name, a version, a `hashValue`, a `DictionaryEntry`
  value, a model's metadata, a statement or comment that is not Pitloom's), only
  a URL with a credential and an access token are found.
- A URL with a space inside its `://` whose scheme is not one of the web, FTP,
  `ssh` or a repository, unless it is longer than one letter and a user and a
  password follow in one word; for those schemes, one whose user information also
  holds white space, unless it starts with a user, a colon and a password that is
  not all digits.
- An `ssh` user name that looks like a value (`ssh://abcdeftokenvalue@host`) is
  only warned of, as a weak value.
- A file name in a URL field that is scp-shaped (`meet-10:30@ab:c.txt`) is
  found: accept its fingerprint.
- In a log line, after `Bearer` or `Basic` with no `Authorization` header name
  before it (or after another scheme in one), a credential under 8 characters,
  of letters only with no single lower-case letter among capitals
  (`abcdefghij`, `Abcdefghijklmnop`), of one case or of words (`passw0rd`,
  `mySecretPassword`, `qwertyUIOP`), or with fewer digits at its end than
  letters; a `Basic` value that is not base64; a `Digest` or `AWS4-HMAC-SHA256`
  header spread over lines; a header name not in the list above
  (`X-Custom-Token:`), a second word of a listed header's value, or its value
  on the next line (masked where the text is put on one line, as an
  exception's is); a credential after a terminal colour sequence of more than
  16 parameter characters, or after another kind of terminal sequence; a
  credential after a control character that is no white space or line break
  (`Authorization: Bearer\x00...`). A known token shape is masked anywhere.
- In a log line or a statement read as text, a tab or line break inside an
  scp-style address (`u:`, a tab, `p@h:o/r`): the cells of a table look the
  same. One inside a token (`g`, a tab, `hp_...`) is masked in a log line.
  Text that follows a whole token after a tab or line break is not part of it; a
  conflict record still masks such text when it looks random.
- Logs that are not Pitloom's own: a third-party library's warning or log line
  is not masked (`urllib3` and `requests` log lines are, once Pitloom has set up
  its logging), nor is a traceback of a failure outside Pitloom's build hook (one
  of the hook's own ends with a masked text, without the exception it came from).
- The GitHub Action prints `::add-mask::` for the credential-shaped parts of a
  URL in its `project-path`, `model`, `args` and `accept-url-credentials`
  inputs (user information, password, query and fragment; a piece under 6
  characters is not masked) before anything else, but GitHub prints a step's
  inputs before the step runs: only a `${{ secrets.NAME }}` value is hidden
  from the start. The decoded form of a percent-encoded password is not masked.
- A Git URL's query and fragment are dropped before the clone URL is built, so
  a `?token=` never reaches `git`'s command line or the clone's
  `.git/config`, nor does user information (`https://user:token@host`).
  Neither is in the repository URL the SBOM writes, where a token's shape is
  masked.

A credential no rule here matches is written as in the source.

## Masked, but no secret

Over-masked, as a credential shown costs more than a word hidden: a backslash
typed before a letter (a Windows folder `C:\tghp_...`) reads as an escape, so
the name after it may be masked; after `Bearer` or `Basic`, a word that mixes
letters and digits as a key does (`Bearer x86_64-linux`, `Bearer
iPhone15Pro`, `Bearer t5-small`, `Bearer eCommerceSite`: one lower-case letter
before capitals or digits) is masked. A word after a listed header name is
masked as after `Authorization:` (`the X-Api-Key: header must be set` prints
`X-Api-Key: *** must be set`). After `Authorization: Bearer` and a line break,
the first word of the next line is masked even after a blank line, or when it
is a quoted JSON key (`"next": 1`). A multi-line text is read whole before it
is put on one line, so a URL on one line and an `@` on the next can read as
one address (`https://example.org` then `admin@example.org` prints
`https://***:***@example.org`; so do words joined only by no-break spaces),
and a secret-named parameter with an empty value at a line end takes the next
line as its value (`https://h/x?token=` then `fatal: repository not found`
prints `https://h/x?token=***`), since that line may be the secret wrapped.
Prose quoting a listed header name before another quoted word loses that word
(`the "X-Api-Key", "Accept" headers` prints `"X-Api-Key", "***"`).

In an SBOM, a PURL whose URL is written masked (`...=https://***:***%40host/x`) is no
credential. If the URL has a later `@` too (`.../@scope/x`), which could end a
password, the PURL is still warned of, or refused, after its original value is
accepted.

## A value it shortens

A value over a length limit is stated by its start: the name of a model or of
what a model brings in (1024 characters), a CRFsuite label in the model's
description (64), the name of a licence stated as a text (60), the description
from a Hugging Face model card (500), a Keras configuration kept as text (500)
and an author field (65536); so is the header of a file by its first 4096
bytes. A URL credential the cut would split no longer reads as one: the start
ends before it, with `***` in its place. One that stands before the cut is
stated as its source states it, and treated as in any other value.
