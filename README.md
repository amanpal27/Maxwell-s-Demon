# Electrical Maxwell's Demon

Experimental realization of an autonomous electrical Maxwell's demon using Johnson-Nyquist thermal noise, built for the PHY315 Modern Physics Laboratory at IIT Kanpur.

Authors: Aman Pal, Mishthi Sharma, Tanmay Shukla

## Overview

Thermal voltage fluctuations across a macroscopic resistor are amplified and passed to an LM311 comparator. An Arduino Uno samples the comparator output over an integration window τ, decides the sign of the fluctuation, and pulses an electromechanical relay to charge a 10 µF storage capacitor (`C_s`). The datasets and scripts cover Fisher information scaling against the Cramér-Rao bound, mutual information and extracted work vs. the Sagawa-Ueda bound across eight closed-loop runs, and Johnson noise thermal scaling across three bath temperatures (0.16 °C, 27.40 °C, 50.01 °C).

## Structure

- `code/demon/` - Main Arduino firmware (`relay_demon/relay_demon.ino`) with `DEMON` and `BLIND` modes, plus the Python serial logger (`logger.py`).
- `code/random_click/` - Randomized-interval control sketch (`sketch/sketch.ino`) and logger.
- `code/analysis/` - Analysis and plotting scripts (`analyze_all.py`, `draw_circuit.py`, `generate_all_figures.py`).
- `data/` - Recorded experimental CSV and text files (Phases 1–7).
- `report/` - LaTeX report (`report.tex`, `report.pdf`) and figures.
- `slides/` - Beamer talk (`maxwell_demon_talk.tex`, `maxwell_demon_talk.pdf`) and plot script (`plots.py`).

## Running

### Logger

```bash
pip install pyserial
python code/demon/logger.py
```

Upload `code/demon/relay_demon/relay_demon.ino` to an Arduino Uno (115200 baud). Serial commands: `P3`, `P5`, `P7`, `NEXT`, `STOP`, `DEMON`, `BLIND`, `TAU <ms>`, `STATUS`, `EXIT`. Logs are saved to `relay_logs/`.

### Analysis & Figures

```bash
pip install numpy pandas matplotlib
python code/analysis/analyze_all.py
python code/analysis/draw_circuit.py
python code/analysis/generate_all_figures.py
```
## Contributors
- Aman Pal
- Mishthi Sharma
