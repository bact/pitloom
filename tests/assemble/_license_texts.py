# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Short licence texts that are much like each other, for the tests of a file that
holds several.

See also: tests/_root_licence.py (longer ones, and the routes).
"""

from __future__ import annotations

from tests._root_licence import MIT_TEXT

#: ``MIT-0``: MIT without its condition.
MIT_0 = MIT_TEXT.replace(
    MIT_TEXT[MIT_TEXT.index(b", subject to") : MIT_TEXT.index(b"THE SOFTWARE IS")],
    b".\n\n",
)
_REDISTRIBUTION = b"""Copyright (c) 2020 %s
All rights reserved.

Redistribution and use in source and binary forms, with or without
modification, are permitted provided that the following conditions are
met:

%s
THIS SOFTWARE IS PROVIDED BY THE %s "AS IS" AND ANY
EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE IMPLIED
WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE ARE
DISCLAIMED. IN NO EVENT SHALL THE %s BE LIABLE FOR
ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR CONSEQUENTIAL
DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR
SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER
CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY,
OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE
OF THIS SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.
"""
_TWO = (
    b"%s Redistributions of source code must retain the above copyright notice,\n"
    b"   this list of conditions and the following disclaimer.\n"
    b"%s Redistributions in binary form must reproduce the above copyright notice,\n"
    b"   this list of conditions and the following disclaimer in the documentation\n"
    b"   and/or other materials provided with the distribution.\n"
)
BSD2 = _REDISTRIBUTION % (
    b"Ann Example",
    _TWO % (b"1.", b"2."),
    b"AUTHOR AND CONTRIBUTORS",
    b"AUTHOR OR CONTRIBUTORS",
)
BSD3 = _REDISTRIBUTION % (
    b"Acme Inc.",
    _TWO
    % (b"   *", b"   *")
    + b"   * Neither the name of Acme Inc. nor the names of its contributors may be\n"
    b"   used to endorse or promote products derived from this software without\n"
    b"   specific prior written permission.\n",
    b"COPYRIGHT HOLDERS AND CONTRIBUTORS",
    b"COPYRIGHT OWNER OR CONTRIBUTORS",
)
_BINARY = BSD2[BSD2.index(b"2. Redis") : BSD2.index(b"\nTHIS SOFTWARE")]
#: Without the condition on binary forms.
BSD1 = BSD2.replace(_BINARY, b"")
#: With the condition on advertising.
BSD4 = BSD3.replace(
    b"   * Neither",
    b"   * All advertising materials mentioning features or use of this software\n"
    b"   must display the following acknowledgement: This product includes software\n"
    b"   developed by Acme Inc.\n"
    b"   * Neither",
)
ISC = b"""Copyright (c) 2021 Ann Example

Permission to use, copy, modify, and/or distribute this software for any
purpose with or without fee is hereby granted, provided that the above
copyright notice and this permission notice appear in all copies.

THE SOFTWARE IS PROVIDED "AS IS" AND THE AUTHOR DISCLAIMS ALL WARRANTIES
WITH REGARD TO THIS SOFTWARE INCLUDING ALL IMPLIED WARRANTIES OF
MERCHANTABILITY AND FITNESS. IN NO EVENT SHALL THE AUTHOR BE LIABLE FOR
ANY SPECIAL, DIRECT, INDIRECT, OR CONSEQUENTIAL DAMAGES OR ANY DAMAGES
WHATSOEVER RESULTING FROM LOSS OF USE, DATA OR PROFITS, WHETHER IN AN
ACTION OF CONTRACT, NEGLIGENCE OR OTHER TORTIOUS ACTION, ARISING OUT OF
OR IN CONNECTION WITH THE USE OR PERFORMANCE OF THIS SOFTWARE.
"""
