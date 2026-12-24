# U1 Toolchange Analyzer

![U1 Toolchange Analyzer demo summary](cover.png)

Verified demo numbers: see [RESULTS.md](RESULTS.md).

**What will a four-toolhead print actually cost you — per head, per gram, per parked-hot minute?**

Snapmaker Orca tells you total filament and total time. It does not tell you
how the job splits across the U1's four toolheads, how long each head sits
parked and hot (the ooze/stringing risk window), how much of your spool went
into the prime/wipe tower, or what the same job would have purged on a
single-nozzle filament-swap printer. This zero-dependency tool reads the
sliced G-code and answers all four.

## Run it

```bash
python3 u1_gcode_analyzer.py your_print.gcode
python3 u1_gcode_analyzer.py your_print.gcode --json
python3 u1_gcode_analyzer.py your_print.gcode --density 1.27   # PETG
python3 test_u1_gcode_analyzer.py                              # offline tests
```

Example output (synthetic 4-colour demo included, `demo_4color.gcode`):

```
Layers: 120   Toolchanges: 479   Tools: T0, T1, T2, T3
Total filament: 85.695 g   Prime/wipe waste: 2.177 g
Est. print time: 3.03 h   Est. swap time: 39.9 min
Same job on a single-nozzle swapper would purge ~71.3 g (at 120 mm3/change).

Tool      Filament   Moves    Active  Parked-hot  Max temp
T0         21.47 g    4800     45.7m      136.0m      215C
...
⚠ T0 sits parked-hot ~136 min — ooze/stringing risk on resume
```

## What it parses

- Tool changes `T0`–`T3` (warns if a job maps more than 4 tools)
- Absolute (`M82`) and relative (`M83`) extrusion, `G92 E` resets
- `;TYPE:` sections — prime/wipe-tower waste separated from skirt/brim
- Per-tool nozzle temperatures (`M104`/`M109`)
- Move timing from commanded feedrates → active vs parked-hot minutes per head

## Honesty box

- Print time is an estimate from commanded feedrates (no acceleration model);
  treat it as a comparison metric, not a promise.
- Single-nozzle purge uses a configurable `--purge-mm3` per change (default
  120 mm³); your old printer's real number may differ.
- Developed and tested against synthetic Snapmaker-Orca-style G-code with an
  offline test suite. **Not yet validated on physical U1 hardware** — that
  validation, with community G-code samples, is exactly what Innovation Fund
  support would fund. If you own a U1, please run it on a real slice and post
  the output; mismatches are bugs I want to fix.
- AI-assisted development, disclosed. MIT licensed.
