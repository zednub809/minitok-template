"""Parts A3/A4 — Finite automata models, determinization, and the scanner.

Data model (plain Python, no external deps):

  - An NFA is a set of states with transitions
        nfa.transitions[state][symbol] -> set of states
    symbol is a single character, or EPS (epsilon).
  - A DFA has a total transition function
        dfa.transitions[state][symbol] -> state
  - Accepting states of a tokenizer DFA are *labeled* with the token-class
    name they recognize (dfa.accepts[state] == "IDENT"), because one DFA
    serves the whole token specification.

The scanner performs MAXIMAL MUNCH (longest match wins) with PRIORITY
tie-breaking: among equally-long matches at the same position, the token
class declared earliest in the spec wins.
"""

from __future__ import annotations

from dataclasses import dataclass, field

EPS = ""  # epsilon-transition marker


class ScanError(ValueError):
    """Raised when no token class matches at the current input position.

    `position` is the 0-based character offset of the failure."""

    def __init__(self, message: str, position: int):
        super().__init__(message)
        self.position = position


@dataclass
class NFA:
    states: set[int] = field(default_factory=set)
    alphabet: set[str] = field(default_factory=set)  # excludes EPS
    transitions: dict[int, dict[str, set[int]]] = field(default_factory=dict)
    start: int = 0
    accepts: set[int] = field(default_factory=set)

    def simulate(self, s: str) -> bool:
        """True iff this NFA accepts string s (on-the-fly subset simulation
        with epsilon closures). Must handle epsilon cycles."""
        # TODO(PART A2/A3): implement
        #raise NotImplementedError("NFA.simulate is not implemented yet")
    
    ################  A2 part implementing here:       ##################
        nowstate = eps_closure(self, {self.start}) #state nfa could be in right now. 
        for chara in s : #chara is input symbol
            afterstate: set[int]= set() # state reached after transition through chara 
            for stateq in nowstate : # stateq = state being checked
                afterstate |=self.transitions.get(stateq,{}).get(chara,set())
                
            nowstate= eps_closure(self, afterstate)
            if not nowstate: # no paths aliv, reject. 
                return False
        return bool (nowstate & self.accepts)
    ################################################################
    
    
    


@dataclass
class DFA:
    states: set[int] = field(default_factory=set)
    alphabet: set[str] = field(default_factory=set)
    transitions: dict[int, dict[str, int]] = field(default_factory=dict)
    start: int = 0
    # tokenizer DFAs label accepting states with token-class names:
    accepts: dict[int, str] = field(default_factory=dict)

    def simulate(self, s: str) -> str | None:
        """Return the accepting label for s, or None if rejected/incomplete."""
        # TODO(PART A3): implement
        #raise NotImplementedError("DFA.simulate is not implemented yet")
        
        ##################### A3 implement ##########
        state = self.start
        for ch in s:
            state = self.transitions.get(state, {}).get(ch)
            if state is None:        # no edge = dead state -> reject
                return None
        return self.accepts.get(state)
    ############################################### dfa.simulate 
    
    
        


@dataclass
class Token:
    type: str
    lexeme: str
    position: int  # 0-based offset of the first character of the lexeme


def eps_closure(nfa: NFA, states: set[int]) -> set[int]:
    """Epsilon closure of a set of NFA states."""
    # TODO(PART A2/A3): implement
    #raise NotImplementedError("eps_closure is not implemented yet")
    
    
    ######### doing A2 #######################################
    unvisited= list(states)
    reached= set(states)
    
    while unvisited:
        stateq= unvisited.pop()
        for stateR in nfa.transitions.get(stateq,{}).get(EPS,set()): 
            #stateR is stte reached from stateq by an E-edge
            if stateR not in reached:
                reached.add(stateR)
                unvisited.append(stateR)
    return set(reached) 
#########################################################################

def determinize(nfa: NFA, label_of: dict[int, str], priority: list[str]) -> DFA:
    """Subset construction (Sipser §1.2) producing a tokenizer DFA.

    label_of: NFA accept state -> token-class name.
    priority: token-class names from highest to lowest priority; when a
    DFA state contains several labeled NFA accept states, keep the label
    with the highest priority (this implements tie-breaking).
    Transitions must be total over `nfa.alphabet` (use a dead state -1 or
    omit transitions to it consistently and document your choice).
    """
    # TODO(PART A3): implement
    #raise NotImplementedError("determinize is not implemented yet")
    
    ########################## A3 implement determinize ##########################
    
        # Dead-state convention: edges into the empty set are omitted,
    # so a missing edge means "reject".
    rank = {name: i for i, name in enumerate(priority)}
    start_set = frozenset(eps_closure(nfa, {nfa.start}))
    ids = {start_set: 0}
    todo = [start_set]
    dfa = DFA(alphabet=set(nfa.alphabet), start=0)
    while todo:
        S = todo.pop()
        sid = ids[S]
        dfa.states.add(sid)
        dfa.transitions[sid] = {}
        labels = [label_of[q] for q in S if q in label_of]
        if labels:
            dfa.accepts[sid] = min(labels, key=lambda n: rank[n])
        for a in nfa.alphabet:
            moved = set()
            for q in S:
                moved |= nfa.transitions.get(q, {}).get(a, set())
            if not moved:
                continue
            T = frozenset(eps_closure(nfa, moved))
            if T not in ids:
                ids[T] = len(ids)
                todo.append(T)
            dfa.transitions[sid][a] = ids[T]
    return dfa

####################################################################################


def build_token_dfa(spec: "TokenSpec") -> DFA:
    """Compile every token class of the spec into one combined DFA.

    Steps: compile each class regex to an NFA (regex_compiler), union the
    NFAs with a new start state and epsilon edges, then determinize with
    per-class labels and spec-order priority.
    """
    # TODO(PART A3): implement
    #raise NotImplementedError("build_token_dfa is not implemented yet")
    
    ########################### A3 implemetn buildtokendfa #########################
    from .regex_compiler import compile_regex   # imported here to avoid a circular import

    combined = NFA(start=0)
    combined.states.add(0)
    combined.transitions[0] = {EPS: set()}
    label_of: dict[int, str] = {}
    offset = 1                                   # state 0 is the new shared start
    for tc in spec.tokens:
        part = compile_regex(tc.regex)
        for q in part.states:                    # copy states, renumbered by offset
            combined.states.add(q + offset)
            combined.transitions.setdefault(q + offset, {})
        for q, edges in part.transitions.items():
            for sym, targets in edges.items():
                combined.transitions[q + offset].setdefault(sym, set()).update(
                    t + offset for t in targets)
        combined.alphabet |= part.alphabet
        combined.transitions[0][EPS].add(part.start + offset)   # ε to this class
        for acc in part.accepts:
            label_of[acc + offset] = tc.name
        offset += max(part.states) + 1
    return determinize(combined, label_of, [tc.name for tc in spec.tokens])
#########################################################################33333


def scan(dfa: DFA, spec: "TokenSpec", text: str) -> list[Token]:
    """Tokenize `text` by repeated maximal munch from the DFA start state.

    At each position: walk the DFA as far as possible, remember the last
    accepting label seen and its length; emit that Token (longest match);
    if the class has skip=true, discard instead. On no match, raise
    ScanError with the failing position. Must handle end-of-input while
    inside a token (e.g. text ending in an identifier).
    """
    # TODO(PART A4): implement
    #raise NotImplementedError("scan is not implemented yet")
    
    ############################### A4 scan #######################
    skip = {tc.name for tc in spec.tokens if tc.skip}
    tokens: list[Token] = []
    pos = 0
    while pos < len(text):
        state = dfa.start
        last_label, last_end = None, None
        i = pos
        while i < len(text):                     # walk as far as possible
            state = dfa.transitions.get(state, {}).get(text[i])
            if state is None:
                break
            i += 1
            if state in dfa.accepts:             # remember the LAST accept
                last_label, last_end = dfa.accepts[state], i
        if last_label is None:
            raise ScanError(f"no token matches at position {pos}", pos)
        if last_label not in skip:
            tokens.append(Token(last_label, text[pos:last_end], pos))
        pos = last_end
    return tokens
################################################################
