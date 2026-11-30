"""
main.py  --  Tkinter GUI + grading.   Run:  python main.py

Nothing here knows about specific circuits: it asks the template for its drawing,
the Problem for its labels/unknowns/answers.  Adding a template needs no change here.
"""
import re
import tkinter as tk
from tkinter import ttk

import templates  # importing registers the 6 templates
import mixed      # importing registers the hidden "Mixed" topologies
from generator import generate_problem
from model import REGISTRY, RES_NAMES, fmt_answer, var_def
from storage import load_problem, save_problem

REL_TOL = 0.05                     # 5 % relative tolerance (see is_correct)
GREEN, RED = "#b6f2b6", "#f5b5b5"
RANDOM_LABEL = "Random"
MIXED_LABEL = "Mixed (mezclado)"   # harder: mixes pieces of the classic topologies (see mixed.py)


def parse_number(text):
    """Accepts '2.35', '2,35', '2.35 mA', '4.7k', '-11.18' ... returns (number, trailing_text) or (None, '').
    A leading minus is kept (a wrong sign is graded as wrong); '−' (unicode minus) is accepted too."""
    text = text.replace("−", "-")
    m = re.match(r"^\s*([-+]?\d*[.,]?\d+(?:[eE][-+]?\d+)?)(.*)$", text)
    return (float(m.group(1).replace(",", ".")), m.group(2).strip().lower()) if m else (None, "")


def grade_answer(var, text, correct_si):
    """True if the typed text matches the correct SI value within tolerance."""
    vd = var_def(var, correct_si)
    num, suffix = parse_number(text)
    if num is None:
        return False
    if var in RES_NAMES:
        # Resistors: a 'k' suffix means kΩ, 'Ω'/'ohm' means ohms, no suffix = the unit shown in the table.
        if suffix.startswith("k"):
            ohms = num * 1000
        elif suffix.startswith(("ω", "ohm", "Ω")):
            ohms = num
        else:
            ohms = num / vd.scale
        return is_correct(ohms, correct_si, vd.abs_tol / vd.scale)
    return is_correct(num, correct_si * vd.scale, vd.abs_tol)


def is_correct(user, correct, abs_tol):
    # Correct if within 5 % of the answer OR within a small absolute floor (for values near 0).
    return abs(user - correct) <= max(REL_TOL * abs(correct), abs_tol)


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("BJT Bias Generator (NPN)")
        self.problem = None
        self.entries, self.answer_lbls = {}, {}

        # ---- top bar ---------------------------------------------------------
        bar = ttk.Frame(self, padding=6)
        bar.pack(fill="x")
        # hidden templates (the Mixed topologies) are reached only through the Mixed entry
        self.names = {t.name: t.id for t in REGISTRY.values() if not t.hidden}
        self.choice = ttk.Combobox(bar, state="readonly", width=46,
                                   values=[RANDOM_LABEL, MIXED_LABEL] + list(self.names))
        self.choice.set(RANDOM_LABEL)                      # default = Random
        self.choice.pack(side="left")
        ttk.Button(bar, text="Generate New", command=self.on_generate).pack(side="left", padx=4)
        ttk.Button(bar, text="Save Current Circuit", command=self.on_save).pack(side="left", padx=4)
        ttk.Button(bar, text="Solve Circuit", command=self.on_solve).pack(side="left", padx=4)
        # Toggle: when ON, a resistor is the unknown and some electrical values are given instead.
        self.reverse_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(bar, text="Resistors as unknowns", variable=self.reverse_var,
                        command=self.on_generate).pack(side="left", padx=10)

        # ---- main area -------------------------------------------------------
        self.title_lbl = ttk.Label(self, font=("Arial", 13, "bold"))
        self.title_lbl.pack(pady=(4, 0))
        body = ttk.Frame(self)
        body.pack(padx=8, pady=4)
        self.canvas = tk.Canvas(body, width=600, height=390, bg="white", highlightthickness=1)
        self.canvas.pack(side="left")
        # "Given" table next to the circuit (used by resistors-as-unknowns mode)
        self.given_frame = ttk.LabelFrame(body, text="Given", padding=10, width=200)
        self.given_frame.pack(side="left", fill="y", padx=(8, 0))
        self.given_frame.pack_propagate(False)
        self.note_lbl = ttk.Label(self, foreground="#0b4f9c")
        self.note_lbl.pack()
        self.table = ttk.Frame(self, padding=8)
        self.table.pack(fill="x")
        self.grade_lbl = ttk.Label(self, font=("Arial", 12, "bold"))
        self.grade_lbl.pack(pady=2)
        self.status_lbl = ttk.Label(self, foreground="#555555")
        self.status_lbl.pack(pady=(0, 6))

        # Startup: auto-load the saved circuit, otherwise make a random one.
        saved = load_problem()
        self.show_problem(saved if saved else generate_problem())
        if saved:
            self.status_lbl.config(text="Loaded saved circuit.")

    # ---- actions -------------------------------------------------------------
    def on_generate(self):
        sel = self.choice.get()
        if sel == RANDOM_LABEL:
            tid = None                                   # any of the six normal templates
        elif sel == MIXED_LABEL:
            tid = "mixed"                                # random mixed topology
        else:
            tid = self.names[sel]
        self.show_problem(generate_problem(tid, reverse=self.reverse_var.get()))
        self.status_lbl.config(text="")

    def on_save(self):
        path = save_problem(self.problem)
        self.status_lbl.config(text=f"Saved to {path.name} (overwrites previous save).")

    def on_solve(self):
        filled = right = 0
        for var in self.problem.unknowns:
            correct_si = self.problem.answers[var]
            self.answer_lbls[var].config(text="Correct: " + fmt_answer(var, correct_si))
            entry = self.entries[var]
            text = entry.get().strip()
            if not text:
                entry.config(bg=self.default_bg)           # empty box: just show the answer
                continue
            filled += 1
            ok = grade_answer(var, text, correct_si)
            right += ok
            entry.config(bg=GREEN if ok else RED)
        if filled:
            self.grade_lbl.config(text=f"{right}/{filled} correct ({100 * right / filled:.0f}%)")
        else:
            self.grade_lbl.config(text="No answers typed, showing correct answers only.")

    # ---- rendering -----------------------------------------------------------
    def show_problem(self, problem):
        self.problem = problem
        t = problem.template
        self.title_lbl.config(text=t.name)
        self.canvas.delete("all")
        t.draw(self.canvas, problem.known_labels())
        # Hint when beta is omitted: each template supplies its own wording (omit_note).
        self.note_lbl.config(text=t.omit_note if problem.params.get("beta") is None else "")
        self.reverse_var.set(problem.mode == "reverse")      # keep the toggle in sync (e.g. after loading)
        for w in self.given_frame.winfo_children():
            w.destroy()
        lines = problem.given_lines()
        if lines:
            for ln in lines:
                ttk.Label(self.given_frame, text=ln, font=("Arial", 11)).pack(anchor="w", pady=2)
            ttk.Label(self.given_frame, text="(other values are on the diagram)",
                      foreground="#555555", wraplength=170).pack(anchor="w", pady=(10, 0))
        else:
            ttk.Label(self.given_frame, text="All component values are on the diagram.",
                      foreground="#555555", wraplength=170).pack(anchor="w")
        for w in self.table.winfo_children():
            w.destroy()
        self.entries, self.answer_lbls = {}, {}
        ttk.Label(self.table, text="Find:", font=("Arial", 11, "bold")).grid(row=0, column=0, sticky="w")
        for i, var in enumerate(problem.unknowns, start=1):
            vd = var_def(var, problem.answers[var])        # resistors pick kΩ or Ω from their value
            ttk.Label(self.table, text=f"{vd.name} =").grid(row=i, column=0, sticky="e", padx=4)
            e = tk.Entry(self.table, width=14)
            e.grid(row=i, column=1, pady=1)
            ttk.Label(self.table, text=vd.unit, width=4).grid(row=i, column=2, sticky="w")
            lbl = ttk.Label(self.table, text="")
            lbl.grid(row=i, column=3, sticky="w", padx=8)
            self.entries[var], self.answer_lbls[var] = e, lbl
        self.default_bg = next(iter(self.entries.values())).cget("bg")
        self.grade_lbl.config(text="")


if __name__ == "__main__":
    App().mainloop()
