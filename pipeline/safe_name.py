"""Windows-safe file names (DECISIONS 79). `con`, `aux`, `nul`, `prn`, `com1`-`com9`, `lpt1`-`lpt9` (and the
superscript variants) are device names on Windows whatever the extension, case-insensitive: Git for Windows can't
index `sets/con.json`. The stem gets a trailing `_` instead. The site resolves names the same way
(site/src/lib/safename.js; tests compare the two). Ids that are not reserved are returned unchanged."""

import re

_RESERVED = re.compile(r"^(con|prn|aux|nul|(com|lpt)[0-9¹²³])$", re.IGNORECASE)


def safe_stem(stem: str) -> str:
    """`con` -> `con_`. Reserved is judged on the part before the first dot (`con.x` is reserved too); trailing dots
    and spaces (also refused by Windows) become `_`."""
    s = re.sub(r"[. ]+$", "_", stem)
    head = s.split(".", 1)[0]
    if _RESERVED.match(head.rstrip(" ")):
        s = head + "_" + s[len(head):]
    return s
