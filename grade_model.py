"""Executable reference model of teacher-approved grade publication between an
owning campus and a central gateway (Algorithms 1 and 2 of the manuscript).

A rule is a combination of three mechanisms:
  authority  - a model score is only a proposal; it never becomes the official grade
  idem       - a re-delivered copy of (answer, revision) is recognised, not re-applied
  order      - how the gateway orders writes: "contiguous" (cursor, Algorithm 2),
               "arrival" (last arrival wins) or "timestamp" (newer timestamp wins,
               as in the LTI Assignment and Grade Services rule)

Rule B (candidate)  = authority + idem + contiguous
Rule A (comparator) = no authority, no idem, arrival order
Rule L (LTI-style)  = no authority, idem, timestamp order

Python standard library only. Logical clock, zero processing cost.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from itertools import permutations

DECISIONS = {1: 74, 2: 74, 3: 80}   # authorised teacher decisions for one answer
FINAL = (3, 80)
SCORE = 51                           # provisional model score
CUTOFF = 120.0                       # observation window (model seconds)


@dataclass(frozen=True)
class Rule:
    name: str
    authority: bool
    idem: bool
    order: str  # contiguous | arrival | timestamp


RULES = {
    "A": Rule("A (arrival order)", False, False, "arrival"),
    "B": Rule("B (candidate)", True, True, "contiguous"),
    "L": Rule("L (timestamp, LTI-style)", False, True, "timestamp"),
    "B-authority": Rule("B without authority", False, True, "contiguous"),
    "B-idem": Rule("B without idempotency", True, False, "contiguous"),
    "B-order": Rule("B without contiguous order", True, True, "arrival"),
}


@dataclass
class Site:
    name: str
    official: tuple | None = None   # (revision, grade); revision 0 = model score
    ts: float = float("-inf")       # timestamp of the official write (rule L)
    exposed: int = 0                # highest approved revision ever exposed
    violations: list = field(default_factory=list)

    def write(self, rev: int, grade: int, ts: float, t: float, cause: str) -> None:
        self.official, self.ts = (rev, grade), ts
        if self.exposed and (rev < self.exposed or DECISIONS.get(rev) != grade):
            self.violations.append((t, cause, (rev, grade)))
        if rev > 0:
            self.exposed = max(self.exposed, rev)


@dataclass
class World:
    rule: Rule
    campus: Site = field(default_factory=lambda: Site("campus"))
    central: Site = field(default_factory=lambda: Site("central"))
    copies: set = field(default_factory=set)
    cursor: int = 0
    pubs: dict = field(default_factory=lambda: {r: 0 for r in DECISIONS})
    receipts: set = field(default_factory=set)
    proposals: list = field(default_factory=list)
    head: int = 0

    # --- campus (Algorithm 1) -------------------------------------------------
    def campus_approve(self, rev: int, ts: float, t: float) -> None:
        """A new teacher command based on revision rev-1 (first delivery)."""
        cmd = f"c{rev}"
        if cmd in self.receipts:          # retry: stored outcome, no effect
            return
        self.receipts.add(cmd)
        if rev - 1 == self.head:
            self.head = rev
            self.pubs[rev] += 1           # origin journal entry
            self.campus.write(rev, DECISIONS[rev], ts, t, f"approve r{rev}")

    def campus_retry(self, rev: int, t: float) -> None:
        self.campus_approve(rev, float("-inf"), t)

    # --- model score at a site ------------------------------------------------
    def score(self, site: Site, ts: float, t: float) -> None:
        if self.rule.authority:
            self.proposals.append((site.name, t))       # proposal only
        elif self.rule.order == "timestamp":
            if ts > site.ts:
                site.write(0, SCORE, ts, t, "score")
        else:
            site.write(0, SCORE, ts, t, "score")

    # --- gateway (Algorithm 2) ------------------------------------------------
    def copy(self, rev: int, ts: float, t: float) -> str:
        r, g, c = self.rule, DECISIONS[rev], self.central
        if rev in self.copies:
            if r.idem:
                return "ACK"
            self.pubs[rev] += 1                          # a second publication effect
            if r.order != "timestamp" or ts > c.ts:
                c.write(rev, g, ts, t, f"re-apply r{rev}")
            return "ACK"
        if r.order == "contiguous" and rev > self.cursor + 1:
            return f"NEED {self.cursor + 1}"
        self.copies.add(rev)                             # first copy, linked to origin
        self.cursor = rev if r.order == "contiguous" else max(self.cursor, rev)
        if r.order != "timestamp" or ts > c.ts:
            c.write(rev, g, ts, t, f"copy r{rev}")
        return "ACK"

    def agreed(self) -> bool:
        return self.campus.official == self.central.official == FINAL


# ---------------------------------------------------------------------------
# Paired replay: five delivery schedules (Table 2 of the manuscript)
# Approval timestamps are their (pre-observation) approval times -3, -2, -1.
# The provisional score reaches the central gateway only, as in the manuscript.
# ---------------------------------------------------------------------------
APPROVAL_TS = {1: -3.0, 2: -2.0, 3: -1.0}
SCHEDULES = {
    "O": ["score", 1, 2, 3],              # score before approval, then r1 r2 r3
    "D": [1, 2, 3, "score"],              # delayed result after the approvals
    "R": [1, 2, 3, 3],                    # ack of r3 lost, r3 re-delivered
    "C1": ["score", 1, 2, 3],             # reconnect, score first (central holds r1)
    "C2": [1, 2, 3, "score"],             # reconnect, score last (central holds r1)
}
RECONNECT = {"C1", "C2"}
SCORE_TS_EARLY = -4.0                     # O: score produced before any approval


def delivery_times(variant: int, n: int) -> list[float]:
    """Deterministic delivery times for one timing variant (all within 10 s)."""
    phi, t, out = 0.6180339887498949, 0.0, []
    for j in range(n):
        u = ((variant * 7 + j * 3 + 1) * phi) % 1.0
        t += 0.25 + 0.5 * u
        out.append(round(t, 3))
    return out


def run(schedule: str, rule_key: str, variant: int) -> dict:
    w = World(RULES[rule_key])
    # pre-observation state: campus holds all three approvals
    for rev in DECISIONS:
        w.campus_approve(rev, APPROVAL_TS[rev], -4 + rev)
    if schedule in RECONNECT:              # central already copied r1; its ack was lost
        w.copy(1, APPROVAL_TS[1], -0.5)
    steps = SCHEDULES[schedule]
    times = delivery_times(variant, len(steps))
    trace = [(0.0, "start", w.campus.official, w.central.official)]
    for t, step in zip(times, steps):
        if step == "score":
            ts = SCORE_TS_EARLY if schedule == "O" else t
            w.score(w.central, ts, t)
            what = "score"
        else:
            what = f"copy r{step}: {w.copy(step, APPROVAL_TS[step], t)}"
        trace.append((t, what, w.campus.official, w.central.official))
    # stable agreement: first observation from which agreement holds to the end
    recovered = None
    for t, _, camp, cent in trace:
        if camp == cent == FINAL:
            recovered = t if recovered is None else recovered
        else:
            recovered = None
    dup_keys = sum(1 for r in DECISIONS if w.pubs[r] >= 2)
    return {
        "schedule": schedule, "rule": rule_key, "variant": variant,
        "overwrite": bool(w.campus.violations or w.central.violations),
        "first_violation": min((v for s in (w.campus, w.central) for v in s.violations),
                               default=None),
        "duplicate_keys": dup_keys,
        "recovery_s": recovered if recovered is not None and recovered <= CUTOFF else None,
        "trace": trace,
    }


# ---------------------------------------------------------------------------
# Exhaustive check: all distinct orders of six deliveries (Sect. 5.1)
# gateway: r1 twice, r2, r3; campus: repeated score callback, retry of command 1
# ---------------------------------------------------------------------------
SIX = ("r1", "r1", "r2", "r3", "score@campus", "retry@campus")


def check_order(order: tuple, rule_key: str) -> dict:
    w = World(RULES[rule_key])
    for rev in DECISIONS:
        w.campus_approve(rev, APPROVAL_TS[rev], -4 + rev)
    prefix_ok, t = True, 0.0
    for step in order:
        t += 1.0
        if step == "score@campus":
            w.score(w.campus, t, t)
        elif step == "retry@campus":
            w.campus_retry(1, t)
        else:
            w.copy(int(step[1]), APPROVAL_TS[int(step[1])], t)
        prefix_ok &= w.copies == set(range(1, w.cursor + 1))
    # deliver the missing suffix, then check agreement
    for rev in range(w.cursor + 1, 4):
        t += 1.0
        w.copy(rev, APPROVAL_TS[rev], t)
    agreed = w.agreed()
    # redeliver the journal in reverse order: gateway state must stay fixed
    before = (w.central.official, frozenset(w.copies), w.cursor)
    for rev in (3, 2, 1):
        t += 1.0
        w.copy(rev, APPROVAL_TS[rev], t)
    fixed = before == (w.central.official, frozenset(w.copies), w.cursor)
    return {
        "overwrite": bool(w.campus.violations or w.central.violations),
        "duplicate": any(v >= 2 for v in w.pubs.values()),
        "prefix_ok": prefix_ok, "agreed": agreed, "fixed_on_redelivery": fixed,
    }


def all_orders() -> list[tuple]:
    return sorted(set(permutations(SIX)))
