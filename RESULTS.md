# Verified demo results (re-run 2026-12-24)

Command: `python3 u1_gcode_analyzer.py demo_4color.gcode`
Tests: `python3 test_u1_gcode_analyzer.py` → ALL TESTS PASSED

- Layers: 120 · Toolchanges: 479 · Tools: T0, T1, T2, T3
- Total filament: 85.695 g · Prime/wipe waste: 2.177 g · Skirt/brim: 0.0 g
- Est. print time: 3.03 h · Est. swap time: 39.9 min
- Single-nozzle equivalent purge: ~71.3 g (at 120.0 mm3/change)
- Per tool: T0 21.47 g / parked-hot 136.0 min; T1 21.51 g / 136.1 min;
  T2 21.26 g / 135.7 min; T3 21.46 g / 135.3 min
- Warning emitted for all four heads: parked-hot ~136 min ooze/stringing
  risk on resume; consider a lower standby temperature.

Honesty: synthetic Snapmaker-Orca-style G-code, not yet validated on
physical U1 hardware. AI-assisted development, disclosed. MIT licensed.
