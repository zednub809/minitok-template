r"""Part A1 — Token specification loader and validator.

A token specification is a JSON object:

{
  "tokens": [
    {"name": "WS",    "regex": "( |\t|\n)*",        "skip": true},
    {"name": "FLOAT", "regex": "<digit>*.<digit>*", "skip": false},
    {"name": "INT",   "regex": "<digit>*",          "skip": false},
    {"name": "IDENT", "regex": "<letter>|<letter>(<letter>|<digit>|_)*", "skip": false},
    {"name": "OP",    "regex": "==|=|\\+|\\-|\\*|/|<|>", "skip": false}
  ]
}

(The examples above are JSON text: "\\*" in the JSON file is the two-character
regex \* after JSON decoding, and "\t" / "\n" are real tab / newline chars.)

Regex syntax (a small extension of Sipser §1.3):
  literals          any character that is not an operator ( | * ( ) \ ) stands
                    for itself, e.g. letters, digits, space, _ . + - / = < >
  \c                escape: a backslash followed by ANY character c is the
                    literal c (\* is a literal asterisk, \( a literal paren,
                    \+ and \- are simply + and -)
  <letter>          shorthand class: a-z A-Z
  <digit>           shorthand class: 0-9
  <name>            '<' followed by one or more letters and then '>' is a
                    shorthand class; any name other than letter/digit is an
                    error (e.g. <word>). A '<' NOT of this form (as in "<|>"
                    or "<=") is a literal '<'.
  a|b               union
  ab                concatenation
  a*                Kleene star (in this spec: ONE or more repetitions, i.e.
                    the regular operation a(a)*  — "plus" — because a token
                    must be non-empty; see README §A2)
  ( ... )           grouping
  Precedence: * > concatenation > |

`skip: true` token classes (typically whitespace/comments) are recognized
and discarded by the scanner instead of being emitted.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path


class SpecError(ValueError):
    """Raised when a token specification is invalid."""


@dataclass
class TokenClass:
    name: str
    regex: str
    skip: bool = False


@dataclass
class TokenSpec:
    tokens: list[TokenClass] = field(default_factory=list)

    @property
    def names(self) -> list[str]:
        return [t.name for t in self.tokens]


_SHORTHANDS = {"letter", "digit"}
_SHORTHAND_RE = re.compile(r"<([A-Za-z_]+)>")


class _Parser:
    """Validation-only parser. AST: ("lit",) | ("class",) | ("union", [..])
    | ("cat", [..]) | ("plus", node)."""

    def __init__(self, text: str, token_name: str):
        self.s, self.i, self.name = text, 0, token_name

    def err(self, msg: str) -> SpecError:
        return SpecError(f"token {self.name!r}: {msg} (regex {self.s!r}, position {self.i})")

    def parse(self):
        node = self.union()
        if self.i < len(self.s):
            raise self.err("unbalanced parentheses: unexpected ')'")
        return node

    def union(self):
        branches = [self.concat()]
        while self.i < len(self.s) and self.s[self.i] == "|":
            self.i += 1
            branches.append(self.concat())
        return branches[0] if len(branches) == 1 else ("union", branches)

    def concat(self):
        parts = []
        while self.i < len(self.s) and self.s[self.i] not in "|)":
            parts.append(self.repeat())
        if not parts:
            raise self.err("empty expression (empty branch or empty group)")
        return parts[0] if len(parts) == 1 else ("cat", parts)

    def repeat(self):
        node = self.atom()
        while self.i < len(self.s) and self.s[self.i] == "*":
            self.i += 1
            node = ("plus", node)
        return node

    def atom(self):
        c = self.s[self.i]
        if c == "(":
            self.i += 1
            node = self.union()
            if self.i >= len(self.s) or self.s[self.i] != ")":
                raise self.err("unbalanced parentheses: missing ')'")
            self.i += 1
            return node
        if c == "*":
            raise self.err("'*' has nothing to repeat")
        if c == "\\":
            if self.i + 1 >= len(self.s):
                raise self.err("dangling backslash at end of regex")
            self.i += 2
            return ("lit",)
        if c == "<":
            m = _SHORTHAND_RE.match(self.s, self.i)
            if m:
                if m.group(1) not in _SHORTHANDS:
                    raise self.err(f"unknown shorthand class <{m.group(1)}>")
                self.i = m.end()
                return ("class",)
        self.i += 1
        return ("lit",)


def _nullable(node) -> bool:
    kind = node[0]
    if kind in ("lit", "class"):
        return False
    if kind == "union":
        return any(_nullable(n) for n in node[1])
    if kind == "cat":
        return all(_nullable(n) for n in node[1])
    return _nullable(node[1])  # plus


def load_spec(source: str | Path) -> TokenSpec:
    """Load and validate a token specification from a JSON file path or a
    JSON string.

    How to tell them apart: a `Path` object is always a file path. A `str`
    whose first non-whitespace character is '{' is JSON text; any other
    `str` is a file path. (So "{not json" is malformed JSON -> SpecError,
    and a missing file may raise OSError or SpecError.)

    Must raise SpecError (with a helpful message) for:
      - malformed JSON
      - missing/empty "tokens" list
      - duplicate token names
      - empty regex strings
      - regexes that can match the empty string (tokens must be non-empty)
      - unknown shorthand classes or unbalanced parentheses

    Returns a TokenSpec preserving the declared order (order defines
    priority for maximal-munch tie-breaking: earlier = higher priority).
    """
    if isinstance(source, Path):
        try:
            text = source.read_text(encoding="utf-8")
        except OSError as e:
            raise SpecError(f"cannot read spec file {str(source)!r}: {e}") from e
    else:
        text = source
        if not text.lstrip().startswith(("{", "[")):
            try:
                p = Path(text)
                if p.is_file():
                    text = p.read_text(encoding="utf-8")
            except (OSError, ValueError):
                pass

    try:
        data = json.loads(text)
    except json.JSONDecodeError as e:
        raise SpecError(f"malformed JSON: {e}") from e

    if not isinstance(data, dict):
        raise SpecError("spec must be a JSON object with a 'tokens' list")
    toks = data.get("tokens")
    if not isinstance(toks, list) or not toks:
        raise SpecError("'tokens' must be a non-empty list")

    spec, seen = TokenSpec(), set()
    for idx, t in enumerate(toks):
        if not isinstance(t, dict):
            raise SpecError(f"tokens[{idx}] must be an object")
        name = t.get("name")
        if not isinstance(name, str) or not name:
            raise SpecError(f"tokens[{idx}]: 'name' must be a non-empty string")
        if name in seen:
            raise SpecError(f"duplicate token name {name!r}")
        seen.add(name)
        regex = t.get("regex")
        if not isinstance(regex, str):
            raise SpecError(f"token {name!r}: 'regex' must be a string")
        if regex == "":
            raise SpecError(f"token {name!r}: regex is empty")
        skip = t.get("skip", False)
        if not isinstance(skip, bool):
            raise SpecError(f"token {name!r}: 'skip' must be true or false")
        if _nullable(_Parser(regex, name).parse()):
            raise SpecError(f"token {name!r}: regex {regex!r} can match the empty string")
        spec.tokens.append(TokenClass(name=name, regex=regex, skip=skip))
    return spec
  
  
  
  
  
  
  
  
