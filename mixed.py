"""
mixed.py  --  "Mixed" mode: circuits that mix pieces of the classic bias topologies
              (Boylestad 10th ed., section 4.9 "Diversas configuraciones de polarizacion").

IDEA
  Every Mixed circuit is the SAME general circuit with some pieces switched on/off.
  A circuit is described by four small choices (the "cfg" dict):

    rails : which supplies exist
              "vcc_gnd"  top = +VCC, bottom = ground           (the usual one)
              "gnd_vee"  top = ground, bottom = -VEE           (the "upside-down" one, Ex. 4.19)
              "vcc_vee"  top = +VCC, bottom = -VEE  (split supply, Ex. 4.20)
    src   : what feeds the base
              "rb_top"   RB from the base to the TOP rail
              "rb_gnd"   RB from the base to GROUND (only useful with split supplies)
              "rb_col"   RB from the COLLECTOR to the base (collector feedback)
              "div"      voltage divider: R1 to the top rail, R2 to the bottom rail
              "div_col"  divider fed from the COLLECTOR: R1 collector->base, R2 base->bottom rail
    re    : is RE present?  (if not, the emitter goes straight to the bottom rail)
    rc    : is RC present?  (if not, the collector goes straight to the top rail)

  Common base is NOT part of Mixed (the base is grounded directly there).

  Each valid combination becomes one HIDDEN template in the registry (hidden=True, so it
  is not in the dropdown and not in "Random").  The generator picks one of them at random
  when the user selects "Mixed".  Because every combination is a normal registered
  template, saving / loading / grading / "resistors as unknowns" all work unchanged.

ONE EQUATION FOR EVERYTHING  (see solve_mixed)
  Let Vt = top-rail voltage (VCC or 0) and Vb = bottom-rail voltage (0 or -VEE).
  Base loop (Thevenin of the base network, k and Rth are 1 and RB for a single RB):
      Vth - IB*Rth - VBE - IE*RE = Vb          with IE = (beta+1)*IB
  Collector feedback adds k*(beta+1)*RC to the denominator because RC then carries IE.
  The divider fed from the collector needs its own closed form (RC also carries the
  divider current), derived in solve_mixed.
"""
import math

from model import VBE, Template, register
from schematic import (CX, CY, XC, Y_RAIL, Y_GND, X_LEFT, wire, dot, resistor_v,
                       resistor_h, ground, ground_up, supply_dot, npn, beta_label, footnote)

K = 1000.0


def _rails(cfg):
    """(has_VCC, has_VEE) for a configuration."""
    return cfg["rails"] in ("vcc_gnd", "vcc_vee"), cfg["rails"] in ("gnd_vee", "vcc_vee")


def _close(a, b):
    return math.isclose(a, b, rel_tol=1e-9, abs_tol=1e-9)


# ===========================================================================
# SOLVER  (all values in SI; VEE is the supply MAGNITUDE, the node is at -VEE)
# ===========================================================================
def solve_mixed(p, cfg):
    src = cfg["src"]
    has_vcc, has_vee = _rails(cfg)
    Vt = p["VCC"] if has_vcc else 0.0            # top rail voltage
    Vb = -p["VEE"] if has_vee else 0.0           # bottom rail voltage (NEGATIVE or 0)
    RC = p["RC"] if cfg["rc"] else 0.0           # a missing resistor is simply 0 ohm
    RE = p["RE"] if cfg["re"] else 0.0
    beta = p["beta"]
    fb = (src == "rb_col")                       # single RB taps off the collector

    # ---- Thevenin numbers of the base network -------------------------------
    if src in ("div", "div_col"):
        R1, R2 = p["R1"], p["R2"]
        k = R2 / (R1 + R2)                       # fraction of the voltage that reaches the base
        Rth = R1 * R2 / (R1 + R2)
    else:
        k, Rth = 1.0, p["RB"]
    Vlow = Vb                                    # the divider's bottom end is the bottom rail
    Vsrc = 0.0 if src == "rb_gnd" else Vt        # voltage at the TOP end of the base network

    out = {}
    if src == "div":                             # book's ETh / RTh (absolute, w.r.t. ground)
        out["RTH"] = Rth
        out["VTH"] = Vlow + k * (Vt - Vlow)

    # ======================= beta NOT given (IC ~= IE) =========================
    if beta is None:
        if src == "div":
            # Stiff divider: ignore IB loading, so VB = VTH.  Then VE = VB - VBE, IE = (VE-Vb)/RE.
            VB = out["VTH"]
            VE = VB - VBE
            IE = (VE - Vb) / RE
        else:
            # The knowns alone can't be solved without beta, so the problem HANDS the student
            # IE or VE (the generator stored it in p["IE"] / p["VE"]).
            if p.get("IE") is not None:
                IE = p["IE"]
            else:
                IE = (p["VE"] - Vb) / RE         # VE = Vb + IE*RE
            VE = Vb + IE * RE
            VB = VE + VBE
        IC = IE                                  # approximation
        VC = Vt - IE * RC                        # RC carries ~IE
        out.update({"IC": IC, "IE": IE, "VE": VE, "VB": VB, "VC": VC,
                    "VCE": VC - VE, "VCB": VC - VB})
        return out

    # ======================= exact method ======================================
    if src == "div_col":
        # Unknowns IB, VB, VC.  RC carries IC + I1 where I1 (through R1) = IB + I2, I2 (through R2).
        #   VB = Vb + VBE + (beta+1)*IB*RE
        #   VC = VB + I1*R1 = Vt - (IC + I1)*RC
        # Eliminating VC and I1 gives, with a = 1 + (R1 + RC)/R2:
        #   IB = (Vt - Vb - a*VBE) / (R1 + (beta+1)*RC + a*(beta+1)*RE)
        a = 1 + (R1 + RC) / R2
        IB = (Vt - Vb - a * VBE) / (R1 + (beta + 1) * RC + a * (beta + 1) * RE)
    else:
        # Single-loop case:  (Thevenin voltage) - IB*Rth - VBE - IE*RE = Vb.
        # With collector feedback RC carries IE, which adds k*(beta+1)*RC (k = 1 for a single RB).
        IB = (Vlow + k * (Vsrc - Vlow) - Vb - VBE) / (Rth + (beta + 1) * (RE + (RC if fb else 0.0)))

    IE = (beta + 1) * IB
    IC = beta * IB
    VE = Vb + IE * RE                            # emitter sits IE*RE above the bottom rail
    VB = VE + VBE

    if src == "div_col":
        I2 = (VB - Vlow) / R2
        I1 = IB + I2
        VC = VB + I1 * R1
        assert _close(VC, Vt - (IC + I1) * RC), "VC mismatch (div_col)"
    elif fb:
        VC = Vt - IE * RC                        # RC carries IC' = IB + IC = IE
        assert _close(VB, VC - IB * Rth), "VB mismatch (rb_col)"
    else:
        VC = Vt - IC * RC
        if src == "div":
            assert _close(VB, out["VTH"] - IB * Rth), "VB mismatch (div)"
        else:
            assert _close(VB, Vsrc - IB * Rth), "VB mismatch (rb)"

    out.update({"IB": IB, "IC": IC, "IE": IE, "VE": VE, "VB": VB, "VC": VC,
                "VCE": VC - VE, "VCB": VC - VB})
    return out


# ===========================================================================
# DRAWING  (fixed slots: collector column, emitter column, base network, two rails)
# ===========================================================================
def _top_rail(c, xs, L, has_vcc):
    """Join every column that uses the TOP rail; one terminal symbol at the collector column."""
    if len(xs) > 1:
        wire(c, min(xs), Y_RAIL, max(xs), Y_RAIL)
        for x in xs:
            if x != XC:
                dot(c, x, Y_RAIL)
    if has_vcc:
        supply_dot(c, XC, Y_RAIL, L["VCC"], above=True)
    else:
        ground_up(c, XC, Y_RAIL)                 # top rail is ground -> symbol above the wire


def _bottom_rail(c, xs, L, has_vee):
    """Same for the BOTTOM rail (terminal symbol at the emitter column)."""
    if len(xs) > 1:
        wire(c, min(xs), Y_GND, max(xs), Y_GND)
        for x in xs:
            if x != XC:
                dot(c, x, Y_GND)
    if has_vee:
        supply_dot(c, XC, Y_GND, L["VEE"], above=False)   # label carries the sign
    else:
        ground(c, XC, Y_GND)


def draw_mixed(c, L, cfg):
    src = cfg["src"]
    has_vcc, has_vee = _rails(cfg)
    t = npn(c, CX, CY)
    tap = src in ("rb_col", "div_col")           # base network hangs off the collector node

    # ---- collector column: top rail -> (RC or wire) -> collector
    if tap:
        # same geometry as the collector-feedback template: RC down to y=115,
        # junction dot at y=132 where the base network taps off.
        resistor_v(c, XC, Y_RAIL, 115, L["RC"], "right")
        wire(c, XC, 115, XC, t["C"][1])
        dot(c, XC, 132)
    elif cfg["rc"]:
        resistor_v(c, XC, Y_RAIL, t["C"][1], L["RC"], "right")
    else:
        wire(c, XC, Y_RAIL, XC, t["C"][1])
    top_xs = [XC]

    # ---- emitter column: emitter -> (RE or wire) -> bottom rail
    if cfg["re"]:
        resistor_v(c, XC, t["E"][1], Y_GND, L["RE"], "right")
    else:
        wire(c, XC, t["E"][1], XC, Y_GND)
    bottom_xs = [XC]

    # ---- base network (left column)
    wire(c, X_LEFT, CY, *t["B"])
    if src == "rb_top":
        resistor_v(c, X_LEFT, Y_RAIL, CY, L["RB"], "left")
        top_xs.append(X_LEFT)
    elif src == "rb_gnd":                        # RB to GROUND, drawn at the top
        resistor_v(c, X_LEFT, Y_RAIL, CY, L["RB"], "left")
        ground_up(c, X_LEFT, Y_RAIL)
    elif src == "rb_col":
        wire(c, X_LEFT, 132, X_LEFT, CY)
        resistor_h(c, X_LEFT, XC, 132, L["RB"])
    elif src == "div":
        resistor_v(c, X_LEFT, Y_RAIL, CY, L["R1"], "left")
        dot(c, X_LEFT, CY)
        resistor_v(c, X_LEFT, CY, Y_GND, L["R2"], "left")
        top_xs.append(X_LEFT)
        bottom_xs.append(X_LEFT)
    elif src == "div_col":
        wire(c, X_LEFT, 132, X_LEFT, CY)
        resistor_h(c, X_LEFT, XC, 132, L["R1"])
        dot(c, X_LEFT, CY)
        resistor_v(c, X_LEFT, CY, Y_GND, L["R2"], "left")
        bottom_xs.append(X_LEFT)

    _top_rail(c, top_xs, L, has_vcc)
    _bottom_rail(c, bottom_xs, L, has_vee)
    beta_label(c, L); footnote(c)


# ===========================================================================
# TEMPLATE FACTORY + REGISTRATION OF EVERY VALID COMBINATION
# ===========================================================================
SUPPLY_MAG = [5, 6, 8, 9, 10, 12, 15, 18, 20]        # +VCC / -VEE magnitudes when two supplies exist

# Combinations that are exactly one of the six classic templates are skipped, so that
# "Mixed" never repeats them.  Key = (rails, src, has_re, has_rc).
CLASSIC = {
    ("vcc_gnd", "rb_top", False, True),    # fixed bias
    ("vcc_gnd", "rb_top", True, True),     # emitter-stabilized
    ("vcc_gnd", "div", True, True),        # voltage divider
    ("vcc_gnd", "rb_col", True, True),     # collector feedback
    ("gnd_vee", "rb_top", True, False),    # emitter-follower
}


def make_mixed(rails, src, has_re, has_rc):
    cfg = {"rails": rails, "src": src, "re": has_re, "rc": has_rc}
    has_vcc, has_vee = _rails(cfg)
    divider = src in ("div", "div_col")

    known = (["VCC"] if has_vcc else []) + (["VEE"] if has_vee else []) \
        + (["R1", "R2"] if divider else ["RB"]) \
        + (["RC"] if has_rc else []) + (["RE"] if has_re else []) + ["beta"]

    # Questions that make sense (constants like VE with no RE are never asked).
    unknown = ["IB", "IC", "IE", "VCE"]
    if has_re:
        unknown += ["VB", "VE"]
    if has_rc:
        unknown += ["VC"]
    unknown += ["VCB"]
    if src == "div":
        unknown += ["RTH", "VTH"]

    pools = {"VEE": SUPPLY_MAG}
    if rails == "vcc_vee":
        pools["VCC"] = SUPPLY_MAG                # (single VCC keeps the usual 10-24 V pool)
    if src == "div":                             # stiff divider: beta*RE >> R2 for any beta >= 50
        pools["R1"] = [8.2 * K, 10 * K, 18 * K, 22 * K, 33 * K, 47 * K, 68 * K]
        pools["R2"] = [2.2 * K, 3.3 * K, 4.7 * K]
    if src == "div_col":
        pools["R1"] = [18 * K, 22 * K, 33 * K, 47 * K, 68 * K, 100 * K]
        pools["R2"] = [2.2 * K, 3.3 * K, 4.7 * K, 6.8 * K, 10 * K]

    # beta may be omitted for everything except div_col:
    #   div           -> approximate method (VB ~ VTH), nothing extra is given
    #   rb_* sources  -> IE (or VE, if RE exists) is handed to the student
    can_omit = src != "div_col"
    anchors = () if (src == "div" or not can_omit) else (("IE", "VE") if has_re else ("IE",))
    if src == "div":
        note = "β not given: use IC ≈ IE and ignore IB loading the divider (VB ≈ VTH)."
    else:
        note = "β not given: " + ("IE (or VE)" if has_re else "IE") + " is given - use IC ≈ IE."

    name_id = f"mx-{rails}-{src}-re{int(has_re)}-rc{int(has_rc)}"
    return Template(
        id=name_id, name="Mixed (mezclado)",
        known_pool=known, unknown_pool=unknown,
        solve=lambda p, cfg=cfg: solve_mixed(p, cfg),
        draw=lambda c, L, cfg=cfg: draw_mixed(c, L, cfg),
        can_omit_beta=can_omit, p_omit_beta=0.2, beta_anchors=anchors,
        allow_ohm_re=False, omit_note=note, param_pools=pools,
        hidden=True,
        reverse_cases={},        # filled in automatically by generator.py (numerical test)
    )


def _all_combinations():
    for rails in ("vcc_gnd", "gnd_vee", "vcc_vee"):
        srcs = ["rb_top", "rb_col", "div", "div_col"] + (["rb_gnd"] if rails == "vcc_vee" else [])
        for src in srcs:
            for has_re in (False, True):
                for has_rc in (False, True):
                    if not (has_re or has_rc):
                        continue                          # nothing to bias against
                    if src in ("div", "div_col") and not has_re:
                        continue                          # a divider needs RE for stability
                    if src in ("rb_col", "div_col") and not has_rc:
                        continue                          # nothing to tap the collector through
                    if (rails, src, has_re, has_rc) in CLASSIC:
                        continue
                    yield rails, src, has_re, has_rc


for _combo in _all_combinations():
    register(make_mixed(*_combo))
