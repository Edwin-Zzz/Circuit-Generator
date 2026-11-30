# Circuit Generator

A desktop app that generates random NPN transistor bias problems, draws the circuit, and auto-grades your answers.

![screenshot](screenshot.png)

## Why I built it

I bombed my first Electronic Circuits midterm exam getting a 3.3 on it, because I was unfamiliar with solving problems and wasn't fast enough at circuit analysis. I decided to lock in for my second midterm all about BJT transistors and there configurations, but as i studied i found practice problems from the book would run out quickly, so I built Circuit Generator a tool that generates unlimited circuits, hides some values, and tells me right away whether my answers are correct. After drilling with it, I aced the redemption test and finished the course with a 9.7 avaredge.

## Features

- Draws a schematic for each problem and hides some values for you to solve
- Generates random but realistic component values, and discards non-physical circuits (cutoff, saturation, silly currents)
- Grades answers with a 5% tolerance and accepts inputs like `2.35`, `2,35 mA` or `4.7k`
- **Solve Circuit** button reveals the correct answers
- **Resistors as unknowns** mode: a resistor is hidden and you work backwards from electrical values like IB or VC
- Save and reload a circuit

### Circuit topologies

Based on Boylestad, *Electronic Devices and Circuit Theory* (10th ed.):

1. Fixed bias
2. Emitter-stabilized bias
3. Voltage-divider bias (exact method, or approximate when beta isn't given)
4. Collector feedback
5. Emitter-follower
6. Common base
7. **Mixed**: harder circuits that combine pieces of the classic ones (split supplies, divider fed from the collector, RB to ground, and more)

## Built with

- Python 3
- Tkinter (GUI and schematic drawing on a Canvas)
- Standard library only, nothing to install

## How to run it

```
python main.py
```

Tkinter ships with Python. On some Linux distros you may need `sudo apt install python3-tk`.

## Project structure

| File | Role |
|------|------|
| `main.py` | Tkinter GUI and grading |
| `model.py` | Data structures (templates, problems, variable definitions), all in SI units |
| `templates.py` | The six classic topologies: solver + schematic for each |
| `mixed.py` | One general solver that covers every Mixed combination |
| `generator.py` | Random problem generation and the sanity filter |
| `schematic.py` | Small drawing primitives for the canvas |
| `storage.py` | Save/load as JSON |

Each topology is one registered template (solver + drawing), so adding a new circuit doesn't require touching the GUI, generator or grader.

## Technical notes

- Silicon NPN with VBE = 0.7 V, DC analysis only
- Solvers use the exact method (IE = (β+1)·IB). When β is omitted, the problem uses IC ≈ IE and tells you what's given
- In Mixed mode, the "resistors as unknowns" cases are worked out automatically by sweeping each resistor and checking which variables pin it down uniquely
- Only one circuit may be saved in `saved_circuit.json` at a time, additional saves overwrite the current one.
