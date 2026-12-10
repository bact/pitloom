# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Built texts of the corpus: the notice a licence gives for the head of
a file, with what rule X of D8a has to tell apart.

The header of the Apache License 2.0 with a benign line or a restriction
added (what each costs), fragments of the text that holds the same
header (``FSL-1.1-ALv2``), and the headers of other licences, some of
which tie at the top and some of which no licence text holds.

Where a licence gives a notice for the head of a file, that is the
text (Apache 2.0, ECL 2.0, MPL 1.1 and 2.0, the GNU "How to Apply"
notices, Exhibit A of the EPL 2.0). The others are the header a
steward recommends or a common wording, not the licence's own: the
Eclipse Foundation's EPL headers, the OpenSolaris CDDL header, the
Linux kernel's "version 2 as published by", the Boost sentence and the
"either of" pointer. All were typed here, none fetched.

See also: ``_sweep_probes.py`` (every probe, by name),
``_sweep_probe_texts.py`` (texts that match nothing).
"""

from __future__ import annotations

#: The header the Apache License 2.0 gives in its appendix, with no
#: copyright line: the cleanest whole-file notice there is.
_HEADER = (
    'Licensed under the Apache License, Version 2.0 (the "License");\n'
    "you may not use this file except in compliance with the License.\n"
    "You may obtain a copy of the License at\n\n"
    "    http://www.apache.org/licenses/LICENSE-2.0\n\n"
    "Unless required by applicable law or agreed to in writing, software\n"
    'distributed under the License is distributed on an "AS IS" BASIS,\n'
    "WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or "
    "implied.\nSee the License for the specific language governing "
    "permissions and\nlimitations under the License.\n"
)
_COPYRIGHT = "Copyright 2024 Example Authors\n"
_TWO_COPYRIGHTS = "Copyright 2020 Jane Doe\n" + _COPYRIGHT


def _header(before: str = "", after: str = "") -> tuple[str, ...]:
    return (f"literal:{before}{_HEADER}{after}",)


#: Rule X of D8a, on the clean header: what a copyright line, a benign
#: line and a restriction each cost.
HEADER_PROBES: dict[str, tuple[str, ...]] = {
    "header": _header(),
    "header+copyright": _header(_COPYRIGHT + "\n"),
    "header+two-copyrights+title": _header(
        "Example Project\n\n" + _TWO_COPYRIGHTS + "\n"
    ),
    "header+copyright-crlf": (
        "literal:" + (_COPYRIGHT + "\n" + _HEADER).replace("\n", "\r\n"),
    ),
    "header+trailing-blank": _header(after="\n\n   \n"),
    "header+title": _header("Example Project\n\n"),
    "header+project-name": _header(
        "This product includes software developed by the Example project.\n\n"
    ),
    "header+url": _header("https://example.org/project\n\n"),
    "header+all-rights-reserved": _header("All rights reserved.\n\n"),
    "header+copyright-all-rights-reserved": _header(
        _COPYRIGHT + "All rights reserved.\n\n"
    ),
    "header+ban-no-commercial-use": _header(after="\nNo commercial use.\n"),
    "header+ban-not-for-military-use": _header(after="\nNot for military use.\n"),
    "header+ban-commercial-use-is-prohibited": _header(
        after="\nCommercial use is prohibited.\n"
    ),
    "header+ban-one-word": _header(after="\nNon-commercial.\n"),
    "header+ban-two-letters": _header(after="\nNC\n"),
    "header+copyright+ban-no-commercial-use": _header(
        _COPYRIGHT + "\n", "\nNo commercial use.\n"
    ),
}

_FSL_GRANT = (
    "Grant of Future License\n\nWe hereby irrevocably grant you an additional "
    "license to use the Software under the Apache License, Version 2.0 that "
    "is effective on the second anniversary of the date we make the Software "
    "available. On or after that date, you may use the Software under the "
    "Apache License, Version 2.0, in which case the following will apply:\n\n"
)
_FSL_OPENING = (
    "literal:# Functional Source License, Version 1.1, ALv2 Future License\n\n"
    "## Abbreviation\n\nFSL-1.1-ALv2\n\n## Notice\n\nCopyright 2024 Example "
    'Inc.\n\n## Terms and Conditions\n\n### Licensor ("We")\n\nThe party '
    "offering the Software under these Terms and Conditions.\n\n### The "
    'Software\n\nThe "Software" is each version of the software that we make '
    "available under these Terms and Conditions, as indicated by our "
    "inclusion of these Terms and Conditions with the Software.\n"
)
_FSL_POINTER = (
    "literal:This software is licensed under the Functional Source License, "
    "Version 1.1, ALv2 Future License. See LICENSE.md for the full terms and "
    "conditions.\n"
)
_MPL_HEADER = (
    "This Source Code Form is subject to the terms of the Mozilla Public\n"
    "License, v. 2.0. If a copy of the MPL was not distributed with this\n"
    "file, You can obtain one at http://mozilla.org/MPL/2.0/.\n"
)


def _gnu_header(name: str) -> str:
    """The notice the GPL 3 and the AGPL 3 give in "How to Apply These
    Terms", for the licence *name*. The LGPL 3 gives none: its name in
    this one is what a project writes."""
    return (
        "This program is free software: you can redistribute it and/or modify\n"
        f"it under the terms of the GNU {name} as published by\n"
        "the Free Software Foundation, either version 3 of the License, or\n"
        "(at your option) any later version.\n\n"
        "This program is distributed in the hope that it will be useful,\n"
        "but WITHOUT ANY WARRANTY; without even the implied warranty of\n"
        "MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the\n"
        f"GNU {name} for more details.\n\n"
        f"You should have received a copy of the GNU {name}\n"
        "along with this program.  If not, see <https://www.gnu.org/licenses/>.\n"
    )


_LGPL_HEADER = (
    "This library is free software; you can redistribute it and/or\n"
    "modify it under the terms of the GNU Lesser General Public\n"
    "License as published by the Free Software Foundation; either\n"
    "version 2.1 of the License, or (at your option) any later version.\n\n"
    "This library is distributed in the hope that it will be useful,\n"
    "but WITHOUT ANY WARRANTY; without even the implied warranty of\n"
    "MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the GNU\n"
    "Lesser General Public License for more details.\n\n"
    "You should have received a copy of the GNU Lesser General Public\n"
    "License along with this library; if not, write to the Free Software\n"
    "Foundation, Inc., 51 Franklin Street, Fifth Floor, Boston, MA  "
    "02110-1301  USA\n"
)
_GPL3 = _gnu_header("General Public License")

_GNU_WARRANTY = (
    "This program is distributed in the hope that it will be useful,\n"
    "but WITHOUT ANY WARRANTY; without even the implied warranty of\n"
    "MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the\n"
    "GNU General Public License for more details.\n\n"
    "You should have received a copy of the GNU General Public License "
    "along\nwith this program; if not, write to the Free Software "
    "Foundation, Inc.,\n51 Franklin Street, Fifth Floor, Boston, MA "
    "02110-1301 USA.\n"
)
#: The notice the GPL 2 gives in "How to Apply These Terms".
_GPL2 = (
    "This program is free software; you can redistribute it and/or modify\n"
    "it under the terms of the GNU General Public License as published by\n"
    "the Free Software Foundation; either version 2 of the License, or\n"
    "(at your option) any later version.\n\n" + _GNU_WARRANTY
)
#: The same with "or later" taken out, as the Linux kernel words it: no
#: licence text holds it.
_GPL2_ONLY = (
    "This program is free software; you can redistribute it and/or modify\n"
    "it under the terms of the GNU General Public License version 2 as\n"
    "published by the Free Software Foundation.\n\n" + _GNU_WARRANTY
)
_MPL11_HEADER = (
    "The contents of this file are subject to the Mozilla Public License "
    'Version\n1.1 (the "License"); you may not use this file except in '
    "compliance with\nthe License. You may obtain a copy of the License at\n"
    "http://www.mozilla.org/MPL/\n\n"
    'Software distributed under the License is distributed on an "AS IS" '
    "basis,\nWITHOUT WARRANTY OF ANY KIND, either express or implied. See "
    "the License\nfor the specific language governing rights and limitations "
    "under the\nLicense.\n"
)
_ECL_HEADER = (
    "Licensed under the Educational Community License, Version 2.0 (the "
    '"License");\n'
    "you may not use this file except in compliance with the License.\n"
    "You may obtain a copy of the License at\n\n"
    "    http://www.osedu.org/licenses/ECL-2.0\n\n"
    "Unless required by applicable law or agreed to in writing, software\n"
    'distributed under the License is distributed on an "AS IS" BASIS,\n'
    "WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or "
    "implied.\nSee the License for the specific language governing "
    "permissions and\nlimitations under the License.\n"
)
_EPL2_HEADER = (
    "This program and the accompanying materials are made available under "
    "the\nterms of the Eclipse Public License 2.0 which is available at\n"
    "https://www.eclipse.org/legal/epl-2.0/\n"
)
_EPL2_SECONDARY = (
    "\nThis Source Code may also be made available under the following "
    "Secondary\nLicenses when the conditions for such availability set forth "
    "in the Eclipse\nPublic License, v. 2.0 are satisfied: GNU General Public "
    "License, version 2\nwith the GNU Classpath Exception which is available "
    "at\nhttps://www.gnu.org/software/classpath/license.html.\n"
)
#: The notice of Exhibit A of the EPL 2.0, word for word, its
#: placeholder not filled in: the one form the licence text holds.
_EPL2_EXHIBIT_A = (
    "This Source Code may also be made available under the following "
    "Secondary Licenses when the conditions for such availability set forth "
    "in the Eclipse Public License, v. 2.0 are satisfied: {name license(s), "
    "version(s), and exceptions or additional permissions here}.\n"
)
_EPL1_HEADER = (
    "All rights reserved. This program and the accompanying materials\n"
    "are made available under the terms of the Eclipse Public License v1.0\n"
    "which accompanies this distribution, and is available at\n"
    "http://www.eclipse.org/legal/epl-v10.html\n"
)
_CDDL_HEADER = (
    "The contents of this file are subject to the terms of the Common "
    "Development\nand Distribution License (the License). You may not use "
    "this file except in\ncompliance with the License.\n\n"
    "You can obtain a copy of the License at "
    "http://www.opensolaris.org/os/licensing.\n"
    "See the License for the specific language governing permissions and "
    "limitations\nunder the License.\n\n"
    "When distributing Covered Code, include this CDDL Header Notice in each "
    "file and\ninclude the License file at "
    "http://www.opensolaris.org/os/licensing.\n"
    "If applicable, add the following below the CDDL Header, with the fields "
    "enclosed\nby brackets [] replaced by your own identifying information:\n"
    '"Portions Copyrighted [year] [name of copyright owner]"\n'
)
_BSL_POINTER = (
    "Distributed under the Boost Software License, Version 1.0.\n"
    "(See accompanying file LICENSE_1_0.txt or copy at\n"
    "https://www.boost.org/LICENSE_1_0.txt)\n"
)
_DUAL_POINTER = (
    "Licensed under either of\n\n"
    " * Apache License, Version 2.0 (LICENSE-APACHE or "
    "http://www.apache.org/licenses/LICENSE-2.0)\n"
    " * MIT license (LICENSE-MIT or http://opensource.org/licenses/MIT)\n\n"
    "at your option.\n"
)

#: The tie-break of rule X: fragments of the text that holds the Apache
#: header (``FSL-1.1-ALv2``), which must not read as ``Apache-2.0``, and
#: the headers of other licences, some of which tie too.
TIE_PROBES: dict[str, tuple[str, ...]] = {
    "fsl-grant+header": (f"literal:{_FSL_GRANT}{_HEADER}",),
    "fsl-opening": (_FSL_OPENING,),
    "fsl-pointer": (_FSL_POINTER,),
    "mpl-header": (f"literal:{_MPL_HEADER}",),
    "mpl-header+copyright": (f"literal:{_COPYRIGHT}\n{_MPL_HEADER}",),
    "gpl-3-header": (f"literal:{_GPL3}",),
    "gpl-3-header+copyright": (f"literal:{_COPYRIGHT}\n{_GPL3}",),
    "agpl-3-header": (f"literal:{_gnu_header('Affero General Public License')}",),
    "lgpl-2.1-header": (f"literal:{_LGPL_HEADER}",),
    "lgpl-3-header": (f"literal:{_gnu_header('Lesser General Public License')}",),
    "gpl-2-header": (f"literal:{_GPL2}",),
    "gpl-2-only-header": (f"literal:{_GPL2_ONLY}",),
    "mpl-1.1-header": (f"literal:{_MPL11_HEADER}",),
    "mpl-1.1-header+copyright": (f"literal:{_COPYRIGHT}\n{_MPL11_HEADER}",),
    "ecl-2-header": (f"literal:{_ECL_HEADER}",),
    "ecl-2-header+copyright": (f"literal:{_COPYRIGHT}\n{_ECL_HEADER}",),
    "epl-2-header": (f"literal:{_EPL2_HEADER}",),
    "epl-2-header+secondary": (f"literal:{_EPL2_HEADER}{_EPL2_SECONDARY}",),
    "epl-2-exhibit-a": (f"literal:{_EPL2_EXHIBIT_A}",),
    "epl-1-header": (f"literal:{_EPL1_HEADER}",),
    "cddl-1.0-header": (f"literal:{_CDDL_HEADER}",),
    "bsl-1-pointer": (f"literal:{_BSL_POINTER}",),
    "dual-pointer": (f"literal:{_DUAL_POINTER}",),
}
