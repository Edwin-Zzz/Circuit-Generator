"""
generator.py  --  random problem generation + "no broken problems" filter.
"""
import math
import random
from typing import Optional

from model import REGISTRY, RES_NAMES, VARS, VBE, Problem, Template

# Realistic class values (all in OHMS / VOLTS -- SI)
BETAS = [50, 75, 90, 100, 120, 135, 150, 180, 200]
VCC_VALUES = [10 + 0.5 * i for i in range(29)]                  # 10.0 ... 24.0 V
OHM_RE = [100, 150, 220, 330, 470, 560, 680, 910]               # small RE values
K = 1000.0
DEFAULT_POOLS = {
    "RB": [47 * K, 100 * K, 220 * K, 470 * K, 680 * K],         # big base resistor
    "RC": [1 * K, 2.2 * K, 3.3 * K, 4.7 * K, 6.8 * K, 9.1 * K, 10 * K],
    "RE": [1 * K, 2.2 * K, 3.3 * K, 4.7 * K],
    "R1": [22 * K, 47 * K, 100 * K],                            # divider top
    "R2": [3.3 * K, 4.7 * K, 6.8 * K, 9.1 * K, 10 * K, 22 * K], # divider bottom
}
P_OMIT_BETA = 0.18      # chance beta is omitted (only for templates that allow it)
P_OHM_RE = 0.10         # chance RE is a plain-ohm value


def _sample(t: Template, name: str) -> float:
    # A template's own pool (e.g. VCC 8-20 V for common base) wins over the global default.
    if name == "VCC" and "VCC" not in t.param_pools:
        return random.choice(VCC_VALUES)
    if name == "beta":
        return random.choice(BETAS)
    # Rare plain-ohm RE.  Old templates: always allowed (same behaviour as before);
    # a template can switch it off with allow_ohm_re=False.
    if name == "RE" and t.allow_ohm_re and random.random() < P_OHM_RE:
        return random.choice(OHM_RE)
    return random.choice(t.param_pools.get(name, DEFAULT_POOLS.get(name)))


def _is_sane(t: Template, ans: dict) -> bool:
    """Reject non-physical / non-amplifier operating points."""
    if not all(math.isfinite(v) for v in ans.values()):
        return False
    if "IB" in ans and ans["IB"] <= 0:
        return False
    if not (1e-4 <= ans["IC"] <= 20e-3):        # 0.1 mA .. 20 mA
        return False
    if ans["IE"] <= 0:
        return False
    if t.is_valid is not None:                  # template-specific rule (new templates)
        return t.is_valid(ans)
    # VCE > VBE keeps the collector junction reverse-biased (active region).
    # This also satisfies the spec's "VCE <= 0 -> discard".
    return ans["VCE"] > VBE


# ---------------------------------------------------------------------------
# "Mixed" support  (hidden templates registered by mixed.py)
# ---------------------------------------------------------------------------
SWEEP = [0.5, 0.7, 0.85, 1.0, 1.2, 1.5, 2.0]     # multipliers used to test "does X pin down R?"
_MIXED_READY = {}                                 # template id -> usable? (computed once)


def _valid_samples(t: Template, n: int, max_tries: int = 3000):
    """Up to n random (params, answers) pairs that pass the sanity filter (beta always given)."""
    found = []
    for _ in range(max_tries):
        params = {name: _sample(t, name) for name in t.known_pool}
        try:
            ans = t.solve(params)
        except ZeroDivisionError:
            continue
        if _is_sane(t, ans):
            found.append((params, ans))
            if len(found) == n:
                break
    return found


def _derive_reverse_cases(t: Template) -> dict:
    """
    Builds t.reverse_cases automatically for a Mixed template, so nobody has to hand-write
    them for every topology.  For each resistor R and each electrical variable V we ask:
    "if everything else is known, does V pin down R?"  We test it numerically: sweep R over
    a range, re-solve the circuit, and require V to change strictly monotonically (so one
    value of V <-> one value of R).  Variables that never change when R changes (or that
    go up and down) are rejected.  If no single variable works we fall back to PAIRS of
    variables that together tell every sweep point apart.
    """
    samples = _valid_samples(t, 3)
    if not samples:
        return {}
    cases = {}
    for r in [n for n in t.known_pool if n in RES_NAMES]:
        tables = []                                   # tables[sample][sweep index] = answers dict
        for params, _ans in samples:
            row = []
            for s in SWEEP:
                q = dict(params)
                q[r] = params[r] * s
                try:
                    row.append(t.solve(q))
                except (ZeroDivisionError, AssertionError):
                    row.append(None)
            tables.append(row)
        if any(a is None for row in tables for a in row):
            continue
        cands = [v for v in samples[0][1] if v in VARS]

        def spread(v, row):
            vals = [a[v] for a in row]
            return vals, (max(abs(x) for x in vals) or 1.0)

        def monotonic(v):
            for row in tables:
                vals, scale = spread(v, row)
                d = [b - a for a, b in zip(vals, vals[1:])]
                if not (all(x > 1e-4 * scale for x in d) or all(x < -1e-4 * scale for x in d)):
                    return False
            return True

        def tells_apart(pair):
            for row in tables:
                for i in range(len(SWEEP)):
                    for j in range(i + 1, len(SWEEP)):
                        if not any(abs(row[i][v] - row[j][v]) > 1e-4 * spread(v, row)[1] for v in pair):
                            return False
            return True

        sets = [[v] for v in cands if monotonic(v)]
        if not sets:
            sets = [[a, b] for i, a in enumerate(cands) for b in cands[i + 1:] if tells_apart([a, b])]
        if sets:
            cases[r] = sets
    return cases


def _mixed_pool(reverse: bool):
    """Hidden Mixed templates that can really produce problems (and reverse ones, if asked)."""
    pool = []
    for t in REGISTRY.values():
        if not t.hidden:
            continue
        if t.id not in _MIXED_READY:
            ok = bool(_valid_samples(t, 1))
            if ok:
                t.reverse_cases = _derive_reverse_cases(t)
            _MIXED_READY[t.id] = ok
        if _MIXED_READY[t.id] and (not reverse or t.reverse_cases):
            pool.append(t)
    return pool


def generate_problem(template_id: Optional[str] = None, reverse: bool = False) -> Problem:
    """
    template_id=None means 'Random' (equal chance for each of the six normal templates).
    template_id="mixed" means 'Mixed': a random topology that mixes pieces of the classics.
    reverse=True  -> "resistors as unknowns" mode: build a normal valid circuit first, then
    hide ONE resistor and hand the student some electrical values (from the real solution)
    that determine it.  The answer is simply the resistor we generated.
    """
    # Pick the template ONCE (equal chance each), then retry only within it -- otherwise
    # templates that reject more often would be under-represented in "Random".
    if template_id == "mixed":
        t = random.choice(_mixed_pool(reverse))          # equal chance among usable topologies
    elif template_id:
        t = REGISTRY[template_id]
    else:                                                # Random: hidden (Mixed) templates excluded
        t = random.choice([x for x in REGISTRY.values() if not x.hidden])
    for _ in range(100000):
        params = {n: _sample(t, n) for n in t.known_pool}
        given = {}                                     # forward mode: values handed over with beta omitted
        p_omit = P_OMIT_BETA if t.p_omit_beta is None else t.p_omit_beta
        if t.can_omit_beta and not reverse and random.random() < p_omit:
            if t.beta_anchors:
                # The knowns alone can't be solved without beta (emitter-follower), so first
                # build the REAL circuit, then hand the student one of its electrical values
                # (IE or VE) as an anchor.  solve() reads it from params[anchor].
                try:
                    true_ans = t.solve(params)
                except ZeroDivisionError:
                    continue
                if not _is_sane(t, true_ans):
                    continue
                anchor = random.choice(t.beta_anchors)
                params[anchor] = true_ans[anchor]
                given = {anchor: true_ans[anchor]}
            params["beta"] = None
        try:
            ans = t.solve(params)
        except ZeroDivisionError:
            continue
        if not _is_sane(t, ans):
            continue                                   # silently regenerate

        if reverse:
            r = random.choice([n for n in t.reverse_cases if n in params])
            gset = random.choice(t.reverse_cases[r])
            answers = dict(ans)
            answers[r] = params[r]                       # correct answer = the hidden resistor
            return Problem(t.id, params, [r], answers, "reverse", {v: ans[v] for v in gset})

        # (a variable that was handed to the student as a given is not asked again)
        pool = [v for v in t.unknown_pool
                if v in ans and v not in given
                and not (params["beta"] is None and v in t.unknowns_requiring_beta)]
        k = random.randint(1, len(pool))               # non-empty random subset
        chosen = set(random.sample(pool, k))
        unknowns = [v for v in pool if v in chosen]    # keep the template's canonical order
        return Problem(t.id, params, unknowns, ans, "forward", given)
    raise RuntimeError("could not generate a valid problem")
