"""Receiver, sender, common, tools and tests: comments and command-line help are in English.

Window texts stay Polish `_("...")` keys (translated in rx_i18n), so only comments and `help=` strings are checked. A line is
Polish when it has a Polish letter or a word that only the Polish side of rx_i18n uses; a UI label quoted inside a comment
("Dostępność") is allowed.
    python3 tests/test_english_source.py receiver"""
import ast
import io
import os
import re
import sys
import tokenize

from chk import check, fails

root = os.path.dirname(os.path.abspath(sys.argv[1]))
letters = re.compile(r"[ąćęłńóśźżĄĆĘŁŃÓŚŹŻ]")
quoted = re.compile(r"\"[^\"]*\"|'[^']*'|„[^”]*”|`[^`]*`")
word = re.compile(r"[^\W\d_]{3,}")
# words of both languages that the dictionaries happen to use only on the Polish side
SHARED = {"stale", "test", "pad", "pady", "master", "preset", "profil", "gyro", "haptics", "lightbar", "touchpad", "admin"}


def polish_words() -> set[str]:
    """Words that appear in the Polish keys of rx_i18n's dictionaries but never in their English values."""
    with open(os.path.join(root, "receiver", "rx_i18n.py"), encoding="utf-8") as f:
        tree = ast.parse(f.read())
    pl: set[str] = set()
    en: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Dict):
            for k, v in zip(node.keys, node.values, strict=True):
                if isinstance(k, ast.Constant) and isinstance(v, ast.Constant) and isinstance(k.value, str) and isinstance(v.value, str):
                    pl |= {w.lower() for w in word.findall(k.value)}
                    en |= {w.lower() for w in word.findall(v.value)}
    return pl - en - SHARED


PL_WORDS = polish_words()


def is_polish(text: str) -> bool:
    """Whether `text`, with quoted parts removed, reads as Polish."""
    text = quoted.sub("", text)
    return bool(letters.search(text)) or any(w.lower() in PL_WORDS for w in word.findall(text))


def offenders(path: str) -> list[str]:
    """Polish comments and help= strings, as "line: text"."""
    with open(path, encoding="utf-8") as f:
        toks = list(tokenize.generate_tokens(io.StringIO(f.read()).readline))
    bad = []
    for i, t in enumerate(toks):
        if t.type == tokenize.COMMENT and is_polish(t.string):
            bad.append(f"{t.start[0]}: {t.string}")
        elif (t.type == tokenize.STRING and i >= 2 and toks[i - 1].string == "=" and toks[i - 2].string == "help"
              and is_polish(t.string.strip("\"'"))):
            bad.append(f"{t.start[0]}: help={t.string}")
    return bad


check(len(PL_WORDS) > 100, f"Polish vocabulary built from rx_i18n ({len(PL_WORDS)} words)")
for folder in ("receiver", "sender", "common", "tools", "tests"):
    for name in sorted(os.listdir(os.path.join(root, folder))):
        if name.endswith(".py") and name != "rx_i18n.py":
            bad = offenders(os.path.join(root, folder, name))
            check(not bad, f"{folder}/{name}: English comments and help texts {bad}")

sys.exit(1 if fails else 0)
