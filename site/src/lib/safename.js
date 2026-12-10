// Windows-safe file names, the same rule as pipeline/safe_name.py (DECISIONS 79): `con`, `aux`, `nul`, `prn`,
// `com1`-`com9`, `lpt1`-`lpt9` are device names on Windows whatever the extension, so the stem gets a `_`.
const RESERVED = /^(con|prn|aux|nul|(com|lpt)[0-9¹²³])$/i;

export function safeStem(stem) {
  let s = stem.replace(/[. ]+$/, '_');
  const head = s.split('.')[0];
  if (RESERVED.test(head.replace(/ +$/, ''))) s = head + '_' + s.slice(head.length);
  return s;
}
