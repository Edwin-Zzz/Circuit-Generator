"""
templates.py  --  the six NPN bias templates (four common-emitter + emitter-follower
                  + common base).

HOW TO ADD A NEW TEMPLATE
  1. Write a solve_xxx(p) function: params (SI) -> dict of answers (SI).
  2. Write a draw_xxx(c, L) function using the primitives in schematic.py.
  3. Call register(Template(...)) at the bottom.
The GUI, randomizer, saving and grading never need to change.

Conventions used everywhere below
  * VBE = 0.7 V (constant).      * IC = beta*IB  and  IE = IB + IC = (beta+1)*IB  (exact)
  * VE, VB, VC are node-to-GROUND voltages;  VCE = VC - VE.
  * p["beta"] may be None.  Only templates with can_omit_beta=True must handle that.
"""
import math

from model import VBE, Template, register
from schematic import (CX, CY, XC, Y_RAIL, Y_GND, X_LEFT, wire, dot, resistor_v,
                       resistor_h, ground, ground_up, rail, supply_dot, npn,
                       beta_label, footnote)


# ===========================================================================
# 1) FIXED BIAS  (polarización fija)  -- no RE, emitter straight to ground
# ===========================================================================
def solve_fixed(p):
    VCC, RB, RC, beta = p["VCC"], p["RB"], p["RC"], p["beta"]
    # Base loop (Malla 1):  VCC = IB*RB + VBE
    IB = (VCC - VBE) / RB
    IC = beta * IB
    IE = IC + IB
    # Collector loop (Malla 2) with RE = 0:  VCC = IC*RC + VCE
    VCE = VCC - IC * RC
    return {"IB": IB, "IC": IC, "IE": IE, "VCE": VCE,
            "VB": VBE,      # base sits one diode drop above the grounded emitter
            "VE": 0.0,
            "VC": VCE}      # VC = VCE because VE = 0


def draw_fixed(c, L):
    rail(c, X_LEFT, XC, Y_RAIL, L["VCC"])
    resistor_v(c, X_LEFT, Y_RAIL, CY, L["RB"], "left")       # RB: VCC -> base
    resistor_v(c, XC, Y_RAIL, CY - 50, L["RC"], "right")     # RC: VCC -> collector
    t = npn(c, CX, CY)
    wire(c, X_LEFT, CY, *t["B"])
    wire(c, XC, t["E"][1], XC, Y_GND)                        # emitter straight to ground
    ground(c, XC, Y_GND)
    beta_label(c, L); footnote(c)


# ===========================================================================
# 2) EMITTER-STABILIZED BIAS  (polarización de emisor)  -- RE added
# ===========================================================================
def solve_emitter(p):
    VCC, RB, RC, RE, beta = p["VCC"], p["RB"], p["RC"], p["RE"], p["beta"]
    # Base loop: VCC = IB*RB + VBE + IE*RE, with IE = (beta+1)*IB
    #   -> IB = (VCC - VBE) / (RB + (beta+1)*RE)     (RE "reflects" into the base as (beta+1)RE)
    IB = (VCC - VBE) / (RB + (beta + 1) * RE)
    IC = beta * IB
    IE = (beta + 1) * IB
    VE = IE * RE
    VB = VBE + VE
    VCE = VCC - IC * RC - IE * RE
    VC = VCE + VE                    # = VCC - IC*RC
    return {"IB": IB, "IC": IC, "IE": IE, "VCE": VCE, "VB": VB, "VC": VC, "VE": VE}


def draw_emitter(c, L):
    rail(c, X_LEFT, XC, Y_RAIL, L["VCC"])
    resistor_v(c, X_LEFT, Y_RAIL, CY, L["RB"], "left")
    resistor_v(c, XC, Y_RAIL, CY - 50, L["RC"], "right")
    t = npn(c, CX, CY)
    wire(c, X_LEFT, CY, *t["B"])
    resistor_v(c, XC, t["E"][1], Y_GND, L["RE"], "right")
    ground(c, XC, Y_GND)
    beta_label(c, L); footnote(c)


# ===========================================================================
# 3) VOLTAGE-DIVIDER BIAS, EXACT METHOD  (divisor de voltaje)
# ===========================================================================
def solve_divider(p):
    VCC, R1, R2, RC, RE, beta = p["VCC"], p["R1"], p["R2"], p["RC"], p["RE"], p["beta"]
    # Thevenin equivalent of the divider as seen from the base:
    RTH = R1 * R2 / (R1 + R2)
    VTH = VCC * R2 / (R1 + R2)

    if beta is None:
        # ---- beta-omitted fallback (approximate method, IC ~= IE) ----------
        # Without beta we cannot compute IB, so we assume IB ~ 0: the divider is not
        # loaded by the base, hence VB = VTH.  Then VE = VB - VBE, IE = VE/RE, IC ~= IE.
        # IB is NOT returned (it can't be answered without beta).
        VB = VTH
        VE = VB - VBE
        IE = VE / RE
        IC = IE
        VC = VCC - IC * RC
        VCE = VC - VE
        return {"RTH": RTH, "VTH": VTH, "IC": IC, "IE": IE,
                "VCE": VCE, "VB": VB, "VC": VC, "VE": VE}

    # ---- exact method -------------------------------------------------------
    # VTH = IB*RTH + VBE + IE*RE  with IE = (beta+1)*IB
    IB = (VTH - VBE) / (RTH + (beta + 1) * RE)
    IC = beta * IB
    IE = (beta + 1) * IB
    VE = IE * RE
    VB = VBE + VE                    # same as VTH - IB*RTH
    VCE = VCC - IC * RC - IE * RE
    VC = VCE + VE
    return {"RTH": RTH, "VTH": VTH, "IB": IB, "IC": IC, "IE": IE,
            "VCE": VCE, "VB": VB, "VC": VC, "VE": VE}


def draw_divider(c, L):
    rail(c, X_LEFT, XC, Y_RAIL, L["VCC"])
    resistor_v(c, X_LEFT, Y_RAIL, CY, L["R1"], "left")      # R1: VCC -> base node
    resistor_v(c, X_LEFT, CY, Y_GND, L["R2"], "left")       # R2: base node -> ground
    ground(c, X_LEFT, Y_GND)
    dot(c, X_LEFT, CY)
    resistor_v(c, XC, Y_RAIL, CY - 50, L["RC"], "right")
    t = npn(c, CX, CY)
    wire(c, X_LEFT, CY, *t["B"])
    resistor_v(c, XC, t["E"][1], Y_GND, L["RE"], "right")
    ground(c, XC, Y_GND)
    beta_label(c, L); footnote(c)


# ===========================================================================
# 4) COLLECTOR-FEEDBACK BIAS  (realimentación de colector)
# ===========================================================================
def solve_feedback(p):
    VCC, RB, RC, RE, beta = p["VCC"], p["RB"], p["RC"], p["RE"], p["beta"]
    # RB taps off the COLLECTOR node, so RC carries IC' = IB + IC = (beta+1)*IB = IE,
    # not just IC.  (The book's Ex. 4.12 approximates IC' ~= IC; we keep the exact value,
    # the difference is ~1/beta, well inside the grading tolerance.)
    # KVL through VCC -> RC -> RB -> base -> emitter -> RE -> ground:
    #   VCC = IC'*RC + IB*RB + VBE + IE*RE = IB*[ RB + (beta+1)*(RC+RE) ] + VBE
    IB = (VCC - VBE) / (RB + (beta + 1) * (RC + RE))
    IC = beta * IB
    IE = (beta + 1) * IB             # numerically equal to IC'
    VC = VCC - IE * RC               # drop across RC uses IC' (= IE), NOT IC
    VE = IE * RE
    VCE = VC - VE
    VB = VE + VBE
    return {"IB": IB, "IC": IC, "IE": IE, "VCE": VCE, "VB": VB, "VC": VC, "VE": VE}


def draw_feedback(c, L):
    rail(c, XC - 30, XC + 30, Y_RAIL, L["VCC"])
    resistor_v(c, XC, Y_RAIL, 115, L["RC"], "right")
    wire(c, XC, 115, XC, CY - 50)
    dot(c, XC, 132)                                          # collector node where RB taps off
    resistor_h(c, X_LEFT, XC, 132, L["RB"])                  # RB: collector -> base
    wire(c, X_LEFT, 132, X_LEFT, CY)
    t = npn(c, CX, CY)
    wire(c, X_LEFT, CY, *t["B"])
    resistor_v(c, XC, t["E"][1], Y_GND, L["RE"], "right")
    ground(c, XC, Y_GND)
    beta_label(c, L); footnote(c)


# ===========================================================================
# Registration  (order here = order in the dropdown)
# ===========================================================================
register(Template(
    id="fixed", name="Fixed Bias (polarización fija)",
    known_pool=["VCC", "RB", "RC", "beta"],
    unknown_pool=["IB", "IC", "IE", "VCE", "VB", "VC"],
    solve=solve_fixed, draw=draw_fixed,
    reverse_cases={
        # RB = (VCC - VBE) / IB ; IC and IE give IB through beta
        "RB": [["IB"], ["IC"], ["IE"]],
        # RC = (VCC - VC) / IC   (VC = VCE here since VE = 0)
        "RC": [["VC"], ["VCE"]],
    }))

register(Template(
    id="emitter", name="Emitter-Stabilized (polarización de emisor)",
    known_pool=["VCC", "RB", "RC", "RE", "beta"],
    unknown_pool=["IB", "IC", "IE", "VCE", "VB", "VC", "VE"],
    solve=solve_emitter, draw=draw_emitter,
    reverse_cases={
        "RB": [["IB"], ["IC"], ["IE"], ["VE"], ["VB"]],   # VE/VB -> IE (RE known) -> IB
        "RC": [["VC"], ["VCE"]],                           # IC already fixed by RB, RE
        "RE": [["IB"], ["IC"], ["IE"], ["VE", "IE"]],      # VE/IE is the easy one
    }))

register(Template(
    id="divider", name="Voltage Divider (divisor de voltaje)",
    known_pool=["VCC", "R1", "R2", "RC", "RE", "beta"],
    unknown_pool=["IB", "IC", "IE", "VCE", "VB", "VC", "VE", "RTH", "VTH"],
    solve=solve_divider, draw=draw_divider,
    can_omit_beta=True,
    reverse_cases={
        # RTH = R1||R2 and VTH = VCC*R2/(R1+R2): with one divider resistor known,
        # either RTH or VTH pins down the other one.
        "R1": [["VTH"], ["RTH"]],
        "R2": [["VTH"], ["RTH"]],
        "RC": [["VC"], ["VCE"]],
        "RE": [["IB"], ["IC"], ["IE"], ["VE", "IE"]],
    }))        # only this topology has a beta-free approximate solution

register(Template(
    id="feedback", name="Collector Feedback (realimentación de colector)",
    known_pool=["VCC", "RB", "RC", "RE", "beta"],
    unknown_pool=["IB", "IC", "IE", "VCE", "VB", "VC", "VE"],
    solve=solve_feedback, draw=draw_feedback,
    reverse_cases={
        "RB": [["IB"], ["IC"], ["IE"], ["VE"], ["VB"]],
        "RC": [["IB"], ["IC"], ["IE"], ["VC", "IE"]],      # RC carries IC' = IE !
        "RE": [["IB"], ["IC"], ["IE"], ["VE", "IE"]],
    }))


# ===========================================================================
# 5) (NEW) EMITTER-FOLLOWER  (emisor-seguidor)
# ===========================================================================
#   In the other templates the positive supply is the TOP rail and ground is the BOTTOM.
#   Here the collector is wired straight to GROUND, so ground becomes the TOP rail and the
#   only supply is NEGATIVE (-VEE) at the BOTTOM.  The transistor is still an NPN, so the
#   current still enters through C and B and leaves through E, it simply flows from the
#   ground (top) rail DOWN through RB / RE to the -VEE dot.  The node voltages are
#   therefore NEGATIVE:  VB = -IB*RB  and  VE = VB - VBE = -VEE + IE*RE.
#
# VEE is stored as the supply MAGNITUDE (e.g. 20); the node itself sits at -VEE volts.
def solve_follower(p):
    VEE, RB, RE, beta = p["VEE"], p["RB"], p["RE"], p["beta"]

    if beta is None:
        # ---- beta-omitted fallback (IC ~= IE) --------------------------------------
        # Without beta the base loop can't be solved, so the problem HANDS the student
        # either IE or VE (the generator stored it in p["IE"] or p["VE"]).  Everything
        # else follows from the emitter loop alone, with IC ~= IE.
        # IB is NOT returned (it needs beta).
        if p.get("IE") is not None:
            IE = p["IE"]
        else:
            IE = (p["VE"] + VEE) / RE          # VE = -VEE + IE*RE  ->  IE = (VE + VEE)/RE
        IC = IE                                 # approximation
        VE = -VEE + IE * RE
        VB = VE + VBE                           # (= -IB*RB, but IB is unknown here)
        VCE = VEE - IE * RE                     # VC = 0, so VCE = 0 - VE
        return {"IC": IC, "IE": IE, "VCE": VCE, "VB": VB, "VC": 0.0, "VE": VE}

    # ---- exact method ----------------------------------------------------------------
    # Base loop, going from ground (top) down through RB, the base-emitter junction and RE
    # to the -VEE dot:   0 = IB*RB + VBE + IE*RE - VEE   with IE = (beta+1)*IB
    IB = (VEE - VBE) / (RB + (beta + 1) * RE)
    IE = (beta + 1) * IB
    IC = beta * IB
    VCE = VEE - IE * RE        # VC = 0 V, so VCE = VC - VE = -VE
    VC = 0.0                   # collector is wired to ground
    VB = -IB * RB              # NEGATIVE: current flows DOWN from ground through RB
    VE = VB - VBE              # one diode drop below the base (more negative)
    # Cross-check: the emitter voltage computed from the supply side must agree.
    assert math.isclose(VE, -VEE + IE * RE, rel_tol=1e-9, abs_tol=1e-12), "VE mismatch"
    return {"IB": IB, "IC": IC, "IE": IE, "VCE": VCE, "VB": VB, "VC": VC, "VE": VE}


def draw_follower(c, L):
    t = npn(c, CX, CY)
    # Collector straight up to the GROUND symbol at the top.
    wire(c, XC, t["C"][1], XC, Y_RAIL)
    ground_up(c, XC, Y_RAIL)
    # RB from the base node up to ground (top).
    resistor_v(c, X_LEFT, Y_RAIL, CY, L["RB"], "left")
    ground_up(c, X_LEFT, Y_RAIL)
    wire(c, X_LEFT, CY, *t["B"])
    # RE from the emitter down to the NEGATIVE supply dot at the bottom.
    resistor_v(c, XC, t["E"][1], Y_GND, L["RE"], "right")
    supply_dot(c, XC, Y_GND, L["VEE"], above=False)
    beta_label(c, L); footnote(c)


def _valid_follower(ans):
    # IB > 0 is already checked by the generator (when IB exists); here: stay out of saturation.
    return ans["VCE"] > 0.5


# ===========================================================================
# 6) (NEW) COMMON BASE  (base común)
# ===========================================================================
# THE SOLVING ORDER FLIPS:
#   The base is wired straight to ground (VB = 0 V, no RB), so there is no base loop to
#   find IB from.  Instead the INPUT loop is  -VEE -> RE -> emitter -> base (ground):
#       VEE = IE*RE + VBE   ->   IE is found FIRST.
#   Then IC = alpha*IE with alpha = beta/(beta+1)  (alpha ~ 1 if beta is not given), and
#   IB = IE - IC is only a leftover (so it is asked only when beta is given).
def solve_cbase(p):
    VEE, RE, VCC, RC, beta = p["VEE"], p["RE"], p["VCC"], p["RC"], p["beta"]

    # Input loop (emitter side): IE first!
    IE = (VEE - VBE) / RE
    out = {"IE": IE}
    if beta is None:
        IC = IE                                 # alpha ~ 1  ->  IC ~= IE
    else:
        alpha = beta / (beta + 1)
        IC = alpha * IE
        out["IB"] = IE - IC                     # (= IE/(beta+1)); needs beta, so only here
    # Constants: base is grounded, emitter sits one diode drop BELOW it.
    VB = 0.0
    VE = -VBE
    # Output loop (collector side):  VCC = IC*RC + VCB   (VB = 0, so VC = VCB)
    VCB = VCC - IC * RC
    VC = VCB
    VCE = VCB + VBE                             # = VC - VE
    out.update({"IC": IC, "VCB": VCB, "VCE": VCE, "VB": VB, "VC": VC, "VE": VE})
    return out


def draw_cbase(c, L):
    t = npn(c, CX, CY)
    # Base wired directly to GROUND (top-left): out of B, left, then up to the ground symbol.
    wire(c, X_LEFT, CY, *t["B"])
    wire(c, X_LEFT, CY, X_LEFT, Y_RAIL)
    ground_up(c, X_LEFT, Y_RAIL)
    # Output side: positive supply dot at the top -> RC -> collector.
    resistor_v(c, XC, Y_RAIL, t["C"][1], L["RC"], "right")
    supply_dot(c, XC, Y_RAIL, L["VCC"], above=True)
    # Input side: emitter -> RE -> NEGATIVE supply dot at the bottom.
    resistor_v(c, XC, t["E"][1], Y_GND, L["RE"], "right")
    supply_dot(c, XC, Y_GND, L["VEE"], above=False)
    beta_label(c, L); footnote(c)


def _valid_cbase(ans):
    # Collector junction must stay reverse-biased (VCB > 0), stay out of saturation,
    # and IE should land in a comfortable 1-8 mA window.
    return ans["VCB"] > 0 and ans["VCE"] > 0.5 and 1e-3 <= ans["IE"] <= 8e-3


# ===========================================================================
# Registration of the two new templates (appended AFTER the original four, so the
# dropdown order of the old ones does not change)
# ===========================================================================
K = 1000.0

register(Template(
    id="follower", name="Emitter-Follower (emisor-seguidor)",
    known_pool=["VEE", "RB", "RE", "beta"],
    unknown_pool=["IB", "IC", "IE", "VCE", "VB", "VE"],     # VC is trivially 0 -> never asked
    solve=solve_follower, draw=draw_follower,
    param_pools={
        "VEE": [5 + 0.5 * i for i in range(31)],                                # 5 ... 20 V
        "RB": [47 * K, 68 * K, 100 * K, 150 * K, 220 * K, 240 * K, 330 * K, 470 * K],
        "RE": [0.5 * K, 1 * K, 1.5 * K, 2 * K, 2.2 * K, 3.3 * K, 4.7 * K, 6.8 * K, 10 * K],
    },
    can_omit_beta=True,
    beta_anchors=("IE", "VE"),       # with beta omitted, one of these is handed to the student
    is_valid=_valid_follower,
    omit_note="β not given: IE (or VE) is given - use IC ≈ IE.",
    reverse_cases={
        # RB = (VEE - VBE)/IB - (beta+1)*RE.  Every listed value pins down IB (RE, beta known):
        #   IC, IE -> IB through beta ;  VCE -> IE = (VEE - VCE)/RE ;
        #   VE or VB -> VB = VE + VBE, IB = -VB/RB-style chain through the emitter loop.
        "RB": [["IB"], ["IC"], ["IE"], ["VE"], ["VB"], ["VCE"]],
        # RE = (VEE - VCE)/IE, or from IB/IC/IE through the base loop.
        "RE": [["IB"], ["IC"], ["IE"], ["VB"], ["VE"], ["VE", "IE"], ["VCE", "IE"]],
    }))

register(Template(
    id="cbase", name="Common Base (base común)",
    known_pool=["VEE", "RE", "VCC", "RC", "beta"],
    unknown_pool=["IE", "IC", "IB", "VCB", "VCE", "VC"],    # VB, VE are constants -> never asked
    solve=solve_cbase, draw=draw_cbase,
    param_pools={
        "VEE": [2 + 0.5 * i for i in range(17)],                                # 2 ... 10 V
        "RE": [0.5 * K, 0.68 * K, 1 * K, 1.2 * K, 1.5 * K, 2 * K, 2.2 * K, 3.3 * K, 4.7 * K, 5 * K],
        "VCC": [8 + 0.5 * i for i in range(25)],                                # 8 ... 20 V
        "RC": [1 * K, 1.5 * K, 2.2 * K, 2.4 * K, 3.3 * K, 4.7 * K, 5.6 * K, 6.8 * K],
    },
    can_omit_beta=True,              # IC ~= IE is the natural approximation here
    p_omit_beta=0.35,                # omitted more often than in the other templates
    allow_ohm_re=False,              # RE is 0.5k-5k only (plain-ohm RE would blow up IE)
    is_valid=_valid_cbase,
    omit_note="β not given: α ≈ 1, so IC ≈ IE.",
    reverse_cases={
        # RE = (VEE - VBE)/IE.  IC/IB give IE through alpha (beta is always known in reverse
        # mode); with RC known, VCB / VC / VCE give IC and therefore IE as well.
        "RE": [["IE"], ["IC"], ["IB"], ["VCB"], ["VC"], ["VCE"]],
        # RC = (VCC - VCB)/IC.  IC is already fixed by VEE and RE, so a collector voltage suffices.
        "RC": [["VCB"], ["VC"], ["VCE"]],
    }))
