"""Part B: compare our Part-A tokenizer with tiktoken's cl100k_base.

Run from the repo root:
    py partb/compare.py
Needs:  py -m pip install tiktoken   (the only external library, Part B only)
"""
from __future__ import annotations

import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))          # so `import minitok` works

import tiktoken                                # noqa: E402

from minitok.automata import build_token_dfa, scan  # noqa: E402
from minitok.spec import load_spec                   # noqa: E402

CORPUS = HERE / "corpus.txt"
SPEC = HERE / "spec.json"

# Interesting cases for the report: rare word, long identifier, numbers, emoji.
EXAMPLES = [
    "quintessential",
    "litigious",
    "laps_for_a_million_steps",
    "walk_circle_distance",
    "40.839",
    "3.14159",
    "100000",
    "1000000",
    "20th",
    "poor-in-world",
    "It’s",
    "😀",
    "👌",
    "🕶",
]


def tiktoken_pieces(enc, text: str) -> list[str]:
    """Show each tiktoken token as the text (or raw bytes) it stands for."""
    pieces = []
    for tid in enc.encode(text):
        raw = enc.decode_single_token_bytes(tid)
        try:
            pieces.append(raw.decode("utf-8"))
        except UnicodeDecodeError:              # part of a multi-byte char (emoji)
            pieces.append(f"<bytes {raw.hex(' ')}>")
    return pieces


def main() -> None:
    text = CORPUS.read_text(encoding="utf-8")

    # ---- Part A tokenizer (our DFA) -----------------------------------
    spec = load_spec(SPEC)
    dfa = build_token_dfa(spec)
    ours = scan(dfa, spec, text)
    skipped = [tc.name for tc in spec.tokens if tc.skip]

    # ---- tiktoken -----------------------------------------------------
    enc = tiktoken.get_encoding("cl100k_base")
    theirs = enc.encode(text)

    print("=== Corpus ===")
    print(f"characters: {len(text)}   bytes (UTF-8): {len(text.encode('utf-8'))}")
    print()

    print("=== Vocabulary size ===")
    print(f"Part-A tokenizer : {len(spec.tokens)} token classes "
          f"({', '.join(spec.names)}); skipped: {', '.join(skipped)}")
    print(f"  distinct lexemes actually seen in corpus: {len({t.lexeme for t in ours})}")
    print(f"tiktoken cl100k  : {enc.n_vocab} learned tokens")
    print(f"  distinct token ids used in corpus: {len(set(theirs))}")
    print(f"Part-A DFA states: {len(dfa.states)}")
    print()

    print("=== Tokens for the whole corpus ===")
    print(f"Part-A tokenizer : {len(ours)} tokens (whitespace/comments skipped)")
    print(f"tiktoken cl100k  : {len(theirs)} tokens (whitespace is inside tokens)")
    print(f"chars per token  : Part-A {len(text) / len(ours):.2f}   "
          f"tiktoken {len(text) / len(theirs):.2f}")
    print("Part-A tokens per class:")
    for name, count in Counter(t.type for t in ours).most_common():
        print(f"  {name:8s} {count}")
    print()

    print("=== Example words ===")
    for word in EXAMPLES:
        a_toks = scan(dfa, spec, word)
        a_desc = ", ".join(f"{t.type}({t.lexeme})" for t in a_toks)
        pieces = tiktoken_pieces(enc, word)
        print(f"{word!r}")
        print(f"  Part-A  : {len(a_toks)} token  -> {a_desc}")
        print(f"  tiktoken: {len(pieces)} token(s) -> {pieces}")
    print()

    print("=== First 15 tokens of each ===")
    print("Part-A  :", [t.lexeme for t in ours[:15]])
    print("tiktoken:", tiktoken_pieces(enc, enc.decode(theirs[:15])))


if __name__ == "__main__":
    main()