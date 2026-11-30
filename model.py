"""
model.py  --  shared data structures (no GUI code, no circuit-specific math here).

Everything is stored internally in BASE SI UNITS (volts, amps, ohms).
Conversion to mV / mA / uA / kOhm happens ONLY when displaying or grading
(see VarDef.scale).  This avoids unit mix-ups in the actual math.

To add a new circuit template, see templates.py (one block = one template).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional

# Silicon NPN base-emitter drop.  A fixed constant for every template.
VBE = 0.7


# ---------------------------------------------------------------------------
# Variables the student can be asked to solve for
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class VarDef:
    name: str       # text shown in the answer table
    unit: str       # display unit
    scale: float    # multiply SI value by this to get the display value
    abs_tol: float  # absolute tolerance (display units) so ~0 answers can be graded


VARS: Dict[str, VarDef] = {
    "IB":  VarDef("IB",  "µA", 1e6, 0.5),    # base current in microamps
    "IC":  VarDef("IC",  "mA", 1e3, 0.005),  # collector / emitter currents in milliamps
    "IE":  VarDef("IE",  "mA", 1e3, 0.005),
    "VCE": VarDef("VCE", "V",  1.0, 0.02),
    "VB":  VarDef("VB",  "V",  1.0, 0.02),   # node-to-ground voltages
    "VC":  VarDef("VC",  "V",  1.0, 0.02),
    "VE":  VarDef("VE",  "V",  1.0, 0.02),
    "VCB": VarDef("VCB", "V",  1.0, 0.02),   # collector-to-base voltage (common base)
    "RTH": VarDef("RTH", "kΩ", 1e-3, 0.02),  # Thevenin intermediates (divider bias)
    "VTH": VarDef("VTH", "V",  1.0, 0.02),
}


# Resistor names that can be an UNKNOWN (reverse mode).  Their display unit is chosen
# from the value itself (kΩ if >= 1 kΩ, otherwise Ω) -- see var_def().
RES_NAMES = ("RB", "RC", "RE", "R1", "R2")


def var_def(var: str, si_value: float) -> VarDef:
    """Display definition for any variable (electrical ones are fixed, resistors adapt)."""
    if var in RES_NAMES:
        return VarDef(var, "kΩ", 1e-3, 0.01) if si_value >= 1000 else VarDef(var, "Ω", 1.0, 1.0)
    return VARS[var]


# ---------------------------------------------------------------------------
# Template = one bias topology, fully described by DATA + two functions
# ---------------------------------------------------------------------------
@dataclass
class Template:
    id: str                      # short unique key, saved in the JSON file
    name: str                    # shown in the dropdown
    known_pool: List[str]        # which parameters are given: VCC, RB, RC, RE, R1, R2, beta
    unknown_pool: List[str]      # variables that CAN be asked for (keys of VARS)
    solve: Callable[[Dict[str, Optional[float]]], Dict[str, float]]  # params(SI) -> answers(SI)
    draw: Callable               # draw(canvas, labels) paints the schematic
    # Can this topology still be solved when beta is NOT given (using IC ~= IE)?
    can_omit_beta: bool = False
    # Unknowns that become meaningless without beta (removed from the question list)
    unknowns_requiring_beta: tuple = ("IB",)
    # Optional per-template override of the random value pools: {"RB": [..ohms..]}
    param_pools: Dict[str, list] = field(default_factory=dict)
    # "Resistors as unknowns" mode.  Maps a resistor name -> list of ALTERNATIVE given-sets.
    # Each given-set is a list of electrical variables (keys of VARS) that, together with
    # all the OTHER (known) components, determine that resistor uniquely.
    # Example: {"RB": [["IB"], ["IC"]]}  = "RB can be asked given IB, or given IC".
    reverse_cases: Dict[str, list] = field(default_factory=dict)

    # ---- extra knobs added in Update 2 (all defaults = old behaviour) ----------------
    # Chance that beta is omitted for this template (only if can_omit_beta).
    # None -> use the global default P_OMIT_BETA in generator.py.
    p_omit_beta: Optional[float] = None
    # Electrical variables that must be HANDED to the student when beta is omitted, because
    # the knowns alone can't solve the circuit without beta (emitter-follower: IE or VE).
    # Empty tuple = the knowns already suffice (divider, common base).  The generator
    # picks one at random, stores its value in params[name] AND in Problem.given.
    beta_anchors: tuple = ()
    # May RE be a plain-ohm value (100-910 ohm) now and then?  Old templates: yes.
    allow_ohm_re: bool = True
    # Optional extra validity test on the answers dict, replacing the default
    # "VCE > VBE" rule.  Return True if the operating point is acceptable.
    is_valid: Optional[Callable[[Dict[str, float]], bool]] = None
    # Hint shown under the circuit when beta is omitted.
    omit_note: str = "β not given: use IC ≈ IE (and ignore IB loading the divider, VB ≈ VTH)."

    # ---- Update 3 (Mixed mode) --------------------------------------------------------
    # Hidden templates are registered (so saving/loading by id works) but are NOT listed in
    # the dropdown and NOT picked by "Random".  Only the "Mixed" choice uses them (mixed.py).
    hidden: bool = False


REGISTRY: Dict[str, Template] = {}   # id -> Template, in registration order


def register(t: Template) -> Template:
    """Adding a template to the REGISTRY is all the GUI/grader/randomizer need."""
    REGISTRY[t.id] = t
    return t


# ---------------------------------------------------------------------------
# Formatting helpers
# ---------------------------------------------------------------------------
def fmt_res(r: float) -> str:
    return f"{r / 1000:g} kΩ" if r >= 1000 else f"{r:g} Ω"


def fmt_param(name: str, value: float) -> str:
    if name in ("VCC", "VEE"):            # VEE is stored as a MAGNITUDE (positive number)
        return f"{value:g} V"
    if name == "beta":
        return f"{value:g}"
    return fmt_res(value)


def fmt_answer(var: str, si_value: float) -> str:
    v = var_def(var, si_value)
    return f"{si_value * v.scale:.4g} {v.unit}"


# ---------------------------------------------------------------------------
# One generated problem
# ---------------------------------------------------------------------------
@dataclass
class Problem:
    template_id: str
    params: Dict[str, Optional[float]]   # SI values; params["beta"] is None when omitted
    unknowns: List[str]                  # which variables the student must find
    answers: Dict[str, float]            # correct answers (SI) -- all solvable vars
    mode: str = "forward"                # "forward" = find electrical values; "reverse" = find a resistor
    given: Dict[str, float] = field(default_factory=dict)   # reverse mode: electrical values handed to the student (SI)

    @property
    def template(self) -> Template:
        return REGISTRY[self.template_id]

    def known_labels(self) -> Dict[str, str]:
        """Text for each component on the schematic, e.g. {"RB": "RB = 470 kΩ"}."""
        labels = {}
        for name in self.template.known_pool:
            val = self.params.get(name)
            if name in self.unknowns:                     # reverse mode: hide the resistor being asked
                labels[name] = f"{name} = ?"
            elif name == "beta":
                labels[name] = "β = " + fmt_param(name, val) if val is not None else "β not given (use IC ≈ IE)"
            elif name == "VEE":
                # Negative supply: the label carries the SIGN, e.g. "-VEE = -20 V"
                labels[name] = f"-VEE = -{fmt_param(name, val)}"
            else:
                labels[name] = f"{name} = {fmt_param(name, val)}"
        return labels

    def given_lines(self):
        """Reverse mode: text lines for the 'Given' table, e.g. 'IB = 47.08 µA'."""
        return [f"{v} = {fmt_answer(v, x)}" for v, x in self.given.items()]

    # -- (de)serialisation for the save file ---------------------------------
    def to_dict(self) -> dict:
        return {
            "template_id": self.template_id,
            "known_values": [
                {"name": n,
                 "value_si": None if n in self.unknowns else self.params.get(n),
                 "display": "?" if n in self.unknowns else
                            (fmt_param(n, self.params[n]) if self.params.get(n) is not None else "not given")}
                for n in self.template.known_pool
            ],
            "params": self.params,
            "unknowns": self.unknowns,
            "answers": self.answers,
            "mode": self.mode,
            "given": self.given,
        }

    @staticmethod
    def from_dict(d: dict) -> "Problem":
        if d["template_id"] not in REGISTRY:
            raise KeyError("unknown template " + d["template_id"])
        return Problem(d["template_id"], d["params"], list(d["unknowns"]), d["answers"],
                       d.get("mode", "forward"), d.get("given", {}))   # old saves have neither key
