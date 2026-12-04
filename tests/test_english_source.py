"""Receiver + sender + common + tools: comments and command-line help are in English.

Window texts stay Polish `_("...")` keys (translated in rx_i18n), so only comments and `help=` strings are checked; a UI label
quoted inside a comment ("Dostępność") is allowed.
    python3 tests/test_english_source.py receiver"""
import io
import os
import re
import sys
import tokenize

from chk import check, fails

root = os.path.dirname(os.path.abspath(sys.argv[1]))
polish = re.compile(r"[ąćęłńóśźżĄĆĘŁŃÓŚŹŻ]")
quoted = re.compile(r"\"[^\"]*\"|'[^']*'|„[^”]*”")


def offenders(path: str) -> list[str]:
    """Comments (outside quotes) and help= strings with Polish letters, as "line: text"."""
    with open(path, encoding="utf-8") as f:
        toks = list(tokenize.generate_tokens(io.StringIO(f.read()).readline))
    bad = []
    for i, t in enumerate(toks):
        if t.type == tokenize.COMMENT and polish.search(quoted.sub("", t.string)):
            bad.append(f"{t.start[0]}: {t.string}")
        elif (t.type == tokenize.STRING and polish.search(t.string) and i >= 2
              and toks[i - 1].string == "=" and toks[i - 2].string == "help"):
            bad.append(f"{t.start[0]}: help={t.string}")
    return bad


for folder in ("receiver", "sender", "common", "tools"):
    for name in sorted(os.listdir(os.path.join(root, folder))):
        if name.endswith(".py") and name != "rx_i18n.py":
            bad = offenders(os.path.join(root, folder, name))
            check(not bad, f"{folder}/{name}: English comments and help texts {bad}")

sys.exit(1 if fails else 0)
