"""
schematic.py  --  tiny drawing primitives for a tkinter Canvas.

No tkinter import is needed: every function just calls methods on the canvas it is given.
Templates (templates.py) combine these primitives to draw their own circuit.
"""
FG = "#202020"

# Shared layout constants so all templates line up the same way
CX, CY = 340, 200           # centre of the transistor circle
XC = CX + 10                # x of the collector/emitter vertical wires
Y_RAIL = 45                 # y of the VCC rail
Y_GND = 345                 # y of ground at the bottom
X_LEFT = 170                # x of the left-hand branch (RB / R1 / R2)


def wire(c, *pts):
    c.create_line(*pts, width=2, fill=FG)


def dot(c, x, y, r=3):
    c.create_oval(x - r, y - r, x + r, y + r, fill=FG, outline=FG)


def resistor_v(c, x, y1, y2, label, side="right"):
    """Vertical zig-zag resistor between y1 (top) and y2 (bottom) with leads."""
    mid = (y1 + y2) / 2
    length = min(60, (y2 - y1) * 0.6)
    top, bot = mid - length / 2, mid + length / 2
    wire(c, x, y1, x, top)
    n = 6
    step = (bot - top) / n
    pts = [x, top]
    for i in range(n):
        pts += [x + (8 if i % 2 == 0 else -8), top + step * (i + 0.5)]
    pts += [x, bot]
    c.create_line(*pts, width=2, fill=FG)
    wire(c, x, bot, x, y2)
    if side == "right":
        c.create_text(x + 14, mid, text=label, anchor="w", font=("Arial", 11))
    else:
        c.create_text(x - 14, mid, text=label, anchor="e", font=("Arial", 11))


def resistor_h(c, x1, x2, y, label):
    """Horizontal zig-zag resistor; label above it."""
    mid = (x1 + x2) / 2
    length = min(70, (x2 - x1) * 0.6)
    left, right = mid - length / 2, mid + length / 2
    wire(c, x1, y, left, y)
    n = 6
    step = (right - left) / n
    pts = [left, y]
    for i in range(n):
        pts += [left + step * (i + 0.5), y + (8 if i % 2 == 0 else -8)]
    pts += [right, y]
    c.create_line(*pts, width=2, fill=FG)
    wire(c, right, y, x2, y)
    c.create_text(mid, y - 18, text=label, font=("Arial", 11))


def ground(c, x, y):
    """Standard 3-line ground symbol hanging below (x, y)."""
    c.create_line(x - 14, y, x + 14, y, width=2, fill=FG)
    c.create_line(x - 9, y + 5, x + 9, y + 5, width=2, fill=FG)
    c.create_line(x - 4, y + 10, x + 4, y + 10, width=2, fill=FG)


def ground_up(c, x, y):
    """
    Ground symbol drawn ABOVE (x, y): the wire arrives from below and the bars get
    narrower going up.  Used by the 'upside-down' templates, where ground is the TOP rail
    (emitter-follower: collector + RB go to ground; common base: base goes to ground).
    """
    c.create_line(x - 14, y, x + 14, y, width=2, fill=FG)
    c.create_line(x - 9, y - 5, x + 9, y - 5, width=2, fill=FG)
    c.create_line(x - 4, y - 10, x + 4, y - 10, width=2, fill=FG)


def supply_dot(c, x, y, label, above=True):
    """
    Supply terminal drawn as a dot with its label (the label carries the SIGN):
      positive supply  -> supply_dot(c, x, Y_RAIL, "VCC = 18 V")                (label above)
      negative supply  -> supply_dot(c, x, Y_GND, "-VEE = -20 V", above=False)  (label below)
    """
    dot(c, x, y, r=4)
    c.create_text(x, y - 16 if above else y + 16, text=label, font=("Arial", 12, "bold"))


def rail(c, x1, x2, y, label):
    """Horizontal supply rail with a label on top."""
    wire(c, x1, y, x2, y)
    c.create_text((x1 + x2) / 2, y - 16, text=label, font=("Arial", 12, "bold"))


def npn(c, cx, cy, r=34):
    """
    NPN symbol (circle, base bar, collector line, emitter line with outward arrow).
    Returns terminal coordinates {"B":(x,y), "C":(x,y), "E":(x,y)}.
    """
    c.create_oval(cx - r, cy - r, cx + r, cy + r, outline=FG, width=2)
    c.create_line(cx - 12, cy - 20, cx - 12, cy + 20, width=3, fill=FG)   # base bar
    wire(c, cx - r, cy, cx - 12, cy)                                      # base lead
    wire(c, cx - 12, cy - 10, cx + 10, cy - 30)                           # collector diagonal
    wire(c, cx + 10, cy - 30, cx + 10, cy - 50)                           # collector lead
    c.create_line(cx - 12, cy + 10, cx + 10, cy + 30, width=2, fill=FG,   # emitter diagonal
                  arrow="last", arrowshape=(12, 14, 5))
    wire(c, cx + 10, cy + 30, cx + 10, cy + 50)                           # emitter lead
    c.create_text(cx - r - 12, cy - 12, text="B", font=("Arial", 10, "bold"))
    c.create_text(cx + 24, cy - 48, text="C", font=("Arial", 10, "bold"))
    c.create_text(cx + 24, cy + 48, text="E", font=("Arial", 10, "bold"))
    return {"B": (cx - r, cy), "C": (cx + 10, cy - 50), "E": (cx + 10, cy + 50)}


def beta_label(c, labels):
    c.create_text(CX + 48, CY, text=labels.get("beta", ""), anchor="w",
                  font=("Arial", 11), fill="#0b4f9c")


def footnote(c):
    c.create_text(10, 378, anchor="w", font=("Arial", 9), fill="#555555",
                  text="NPN silicon, VBE = 0.7 V.  DC analysis only.")
