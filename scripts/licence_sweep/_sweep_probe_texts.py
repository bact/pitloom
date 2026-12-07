# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Built texts of the corpus: what "matches nothing" (D8b) has to tell
apart, a licence text in a project's own words from a file that is no
licence at all.

The real corpus has the second kind only (``AUTHORS``, ``CHANGELOG``)
and pointer files. ``custom-*`` is a text that grants or withholds
rights and that no licence list holds; ``prose-*`` is not a licence,
though two of them use the words of one.

See also: ``_sweep_probes.py`` (every probe, by name),
``_sweep_trials.py`` (``second_condition``, which reads these).
"""

from __future__ import annotations

_PROPRIETARY = (
    "Example Software End User Terms\n\n"
    "Copyright 2024 Example Inc. All rights reserved.\n\n"
    "This software is the confidential property of Example Inc. You may "
    "install one copy on a machine you own and use it for your internal "
    "business only. You may not copy, modify, rent, lend or pass on the "
    "software, or take it apart, without the written permission of Example "
    "Inc. The software comes with no warranty of any kind, and Example Inc. "
    "is not liable for any loss that follows from its use.\n"
)
_RESERVED = (
    "Copyright 2024 Example Inc.\n\nAll rights reserved. No part of this "
    "package may be reproduced or passed on in any form without the prior "
    "written consent of the owner.\n"
)
_PERMISSIVE = (
    "Do what you like with this code: use it, change it, sell it, give it "
    "away. Keep this note with every copy. If it breaks, you keep both "
    "pieces: the author promises nothing and owes you nothing.\n"
)
_DEDICATION = (
    "The author of this work gives up every claim on it, everywhere and for "
    "good, for the benefit of the public at large. Anyone may use it for "
    "any purpose and need not ask or give credit.\n"
)
_POINTER = (
    "The terms that apply to this project are in the file docs/terms.txt. "
    "Parts taken from other projects stay under the terms of those projects, "
    "which are listed in the file THIRD-PARTY.\n"
)
_GERMAN = (
    "Diese Software darf ohne schriftliche Genehmigung des Urhebers weder "
    "kopiert noch veraendert noch verbreitet werden. Alle Rechte "
    "vorbehalten. Der Urheber uebernimmt keine Gewaehrleistung und haftet "
    "nicht fuer Schaeden, die aus der Nutzung entstehen.\n"
)
_AUTHORS = (
    "Authors\n=======\n\nThe people who wrote this package, in the order of "
    "their first change:\n\n* Jane Doe\n* Juan Perez\n* Somchai Jaidee\n\n"
    "Thanks to everyone who reported a problem or sent a fix.\n"
)
_CHANGES = (
    "Changes\n=======\n\n2.0\n---\n\n* The license of the package is now "
    "stated in the License-Expression field.\n* The copyright years in the "
    "headers were brought up to date.\n* Dropped Python 3.9.\n"
)
_README = (
    "Example\n=======\n\nA small tool that sorts lines.\n\nInstall it with "
    "pip, then run it on a file. Bug reports are welcome. Before you send a "
    "change, check that you have the right to give it and the permission of "
    "your employer; the license is in the file LICENSE.\n"
)

#: A text of the project's own (``custom-*``) and a file that is no
#: licence (``prose-*``), for the second condition of "matches nothing".
TEXT_PROBES: dict[str, tuple[str, ...]] = {
    "custom-proprietary": (f"literal:{_PROPRIETARY}",),
    "custom-all-rights-reserved": (f"literal:{_RESERVED}",),
    "custom-permissive-own-words": (f"literal:{_PERMISSIVE}",),
    "custom-dedication-own-words": (f"literal:{_DEDICATION}",),
    "custom-pointer-to-a-file": (f"literal:{_POINTER}",),
    "custom-german": (f"literal:{_GERMAN}",),
    "prose-authors": (f"literal:{_AUTHORS}",),
    "prose-changes-with-licence-words": (f"literal:{_CHANGES}",),
    "prose-readme-with-licence-words": (f"literal:{_README}",),
}
