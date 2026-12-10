"""Part A2 — Regular-expression compiler: regex -> NFA (Thompson's construction).

Grammar you must support (see spec.py for the surface syntax):

    union   := concat ('|' concat)*
    concat  := star+
    star    := atom '*'*
    atom    := LITERAL | CLASS | '(' union ')'
    CLASS   := '<letter>' | '<digit>'
    LITERAL := any non-operator char | backslash followed by any char
               (operators: | * ( ) and backslash; see spec.py for '<')

Design guidance:
  - Parse to an AST (or postfix) with correct precedence (* > concat > |).
  - Compile each AST node to an NFA fragment following Sipser's inductive
    construction (§1.3): one start state, one accept state per fragment.
  - Remember: postfix '*' in THIS spec means "one or more" (a+), so
    `a*` compiles as concat(a, closure(a)). Empty matches must be impossible.
"""

from __future__ import annotations

import re
import string
from dataclasses import dataclass

from .automata import EPS, NFA


class RegexSyntaxError(ValueError):
    """Raised for malformed regular expressions."""


@dataclass
class _Node:
    """Suggested AST node. You may use your own representation."""

    kind: str  # 'literal' | 'class' | 'union' | 'concat' | 'plus'
    value: str = ""
    children: list["_Node"] | None = None


_CLASSES = {"letter": string.ascii_letters, "digit": string.digits}
_CLASS_RE = re.compile(r"<([A-Za-z_]+)>")


class _Parser:
    def __init__(self, text: str):
        self.s, self.i = text, 0

    def err(self, msg: str) -> RegexSyntaxError:
        return RegexSyntaxError(f"{msg} (regex {self.s!r}, position {self.i})")

    def parse(self) -> _Node:
        if self.s == "":
            raise self.err("empty regex")
        node = self.union()
        if self.i < len(self.s):
            raise self.err("unbalanced parentheses: unexpected ')'")
        return node

    def union(self) -> _Node:
        branches = [self.concat()]
        while self.i < len(self.s) and self.s[self.i] == "|":
            self.i += 1
            branches.append(self.concat())
        return branches[0] if len(branches) == 1 else _Node("union", children=branches)

    def concat(self) -> _Node:
        parts = []
        while self.i < len(self.s) and self.s[self.i] not in "|)":
            parts.append(self.star())
        if not parts:
            raise self.err("empty expression (empty branch or empty group)")
        return parts[0] if len(parts) == 1 else _Node("concat", children=parts)

    def star(self) -> _Node:
        node = self.atom()
        while self.i < len(self.s) and self.s[self.i] == "*":
            self.i += 1
            node = _Node("plus", children=[node])
        return node

    def atom(self) -> _Node:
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
            lit = self.s[self.i + 1]
            self.i += 2
            return _Node("literal", value=lit)
        if c == "<":
            m = _CLASS_RE.match(self.s, self.i)
            if m:
                if m.group(1) not in _CLASSES:
                    raise self.err(f"unknown shorthand class <{m.group(1)}>")
                self.i = m.end()
                return _Node("class", value=m.group(1))
        self.i += 1
        return _Node("literal", value=c)


def parse(regex: str) -> _Node:
    """Parse a regex string into an AST. Raise RegexSyntaxError on bad input."""
    return _Parser(regex).parse()


class _Builder:
    def __init__(self):
        self.n = 0
        self.delta: dict[int, dict[str, set[int]]] = {}
        self.alphabet: set[str] = set()

    def new_state(self) -> int:
        self.n += 1
        return self.n - 1

    def add(self, src: int, sym: str, dst: int) -> None:
        self.delta.setdefault(src, {}).setdefault(sym, set()).add(dst)
        if sym != EPS:
            self.alphabet.add(sym)

    def build(self, node: _Node) -> tuple[int, int]:
        k = node.kind
        if k == "literal":
            s, f = self.new_state(), self.new_state()
            self.add(s, node.value, f)
            return s, f
        if k == "class":
            s, f = self.new_state(), self.new_state()
            for ch in _CLASSES[node.value]:
                self.add(s, ch, f)
            return s, f
        if k == "concat":
            s, f = self.build(node.children[0])
            for child in node.children[1:]:
                s2, f2 = self.build(child)
                self.add(f, EPS, s2)
                f = f2
            return s, f
        if k == "union":
            s, f = self.new_state(), self.new_state()
            for child in node.children:
                cs, cf = self.build(child)
                self.add(s, EPS, cs)
                self.add(cf, EPS, f)
            return s, f
        if k == "plus":
            cs, cf = self.build(node.children[0])
            s, f = self.new_state(), self.new_state()
            self.add(s, EPS, cs)
            self.add(cf, EPS, cs)
            self.add(cf, EPS, f)
            return s, f
        raise AssertionError(f"unknown node kind {k!r}")


def compile_regex(regex: str) -> NFA:
    """Compile a regex string to an NFA (see automata.NFA for the model).

    The returned NFA must accept exactly the (non-empty) language of the
    regex, have exactly one start state and one accept state, and use
    epsilon transitions as needed (automata.EPS).
    """
    b = _Builder()
    start, accept = b.build(parse(regex))
    return NFA(
        states=set(range(b.n)),
        alphabet=b.alphabet,
        transitions=b.delta,
        start=start,
        accepts={accept},
    )
