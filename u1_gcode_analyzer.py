#!/usr/bin/env python3
"""U1 Toolchange Analyzer — what will a multi-tool print actually cost you?

Parses OrcaSlicer / Snapmaker Orca G-code for the Snapmaker U1 (4 toolheads)
and reports, per toolhead: filament length/grams, extrusion share, parked
(idle-hot) time, plus total toolchanges, prime/wipe-tower waste, and an
estimate of what the same job would have purged on a single-nozzle
filament-swap printer.

Zero dependencies, Python 3.9+. Estimates are labelled as estimates:
print time is approximated from commanded feedrates (no acceleration model),
and single-nozzle purge uses a configurable per-change volume.

Usage:
  python3 u1_gcode_analyzer.py print.gcode [--json] [--density 1.24]
      [--diameter 1.75] [--purge-mm3 120] [--swap-seconds 5]
"""
import argparse, json, math, re, sys
from collections import defaultdict

TOOL_RE = re.compile(r"^T(\d+)\b")
MOVE_RE = re.compile(r"^G[01]\b")
WORD_RE = re.compile(r"([XYZEF])(-?\d+(?:\.\d+)?)")
TYPE_RE = re.compile(r"^;TYPE:\s*(.+)$", re.I)
LAYER_RE = re.compile(r"^;(LAYER_CHANGE|LAYER:\s*\d+)", re.I)
TEMP_RE = re.compile(r"^M10[49]\b.*S(\d+(?:\.\d+)?)")

WASTE_TYPES = ("prime tower", "wipe tower", "purge", "skirt/brim")  # skirt counted separately below


def analyze(path, density=1.24, diameter=1.75, purge_mm3=120.0, swap_seconds=5.0):
    area = math.pi * (diameter / 2) ** 2  # mm^2 of filament cross-section
    tools = defaultdict(lambda: {"extrude_mm": 0.0, "moves": 0, "active_s": 0.0,
                                 "parked_s": 0.0, "max_temp_c": None})
    cur_tool, abs_e, last_e = 0, True, 0.0
    pos = {"X": 0.0, "Y": 0.0, "Z": 0.0}
    feed = 1500.0  # mm/min default until first F word
    cur_type, layers, toolchanges = "", 0, 0
    waste_mm, skirt_mm, total_time_s = 0.0, 0.0, 0.0
    seen_tools = set()

    with open(path, errors="replace") as fh:
        for raw in fh:
            line = raw.strip()
            if not line:
                continue
            m = TYPE_RE.match(line)
            if m:
                cur_type = m.group(1).strip().lower()
                continue
            if LAYER_RE.match(line):
                layers += 1
                continue
            if line.startswith(";"):
                continue
            code = line.split(";")[0].strip()
            if not code:
                continue
            m = TOOL_RE.match(code)
            if m:
                new = int(m.group(1))
                if new != cur_tool:
                    toolchanges += 1
                cur_tool = new
                seen_tools.add(new)
                last_e = 0.0  # slicers reset E around toolchanges in relative mode
                continue
            if code.startswith("M82"):
                abs_e = True
                continue
            if code.startswith("M83"):
                abs_e = False
                continue
            if code.startswith("G92"):
                for axis, val in WORD_RE.findall(code):
                    if axis == "E":
                        last_e = float(val)
                continue
            m = TEMP_RE.match(code)
            if m:
                t = float(m.group(1))
                cur = tools[cur_tool]["max_temp_c"]
                tools[cur_tool]["max_temp_c"] = t if cur is None else max(cur, t)
                continue
            if not MOVE_RE.match(code):
                continue
            words = {a: float(v) for a, v in WORD_RE.findall(code)}
            if "F" in words:
                feed = words["F"]
            dist = math.sqrt(sum((words.get(a, pos[a]) - pos[a]) ** 2 for a in "XYZ"))
            for a in "XYZ":
                if a in words:
                    pos[a] = words[a]
            dt = dist / feed * 60.0 if feed > 0 else 0.0
            total_time_s += dt
            for t_id, t in tools.items():
                if t_id == cur_tool:
                    t["active_s"] += dt
                else:
                    t["parked_s"] += dt
            if "E" in words:
                de = (words["E"] - last_e) if abs_e else words["E"]
                if abs_e:
                    last_e = words["E"]
                if de > 0:
                    tools[cur_tool]["extrude_mm"] += de
                    tools[cur_tool]["moves"] += 1
                    if any(w in cur_type for w in WASTE_TYPES[:3]):
                        waste_mm += de
                    elif "skirt" in cur_type or "brim" in cur_type:
                        skirt_mm += de

    def grams(mm):
        return mm * area * density / 1000.0

    per_tool = {}
    for t_id in sorted(tools):
        t = tools[t_id]
        per_tool[f"T{t_id}"] = {
            "filament_mm": round(t["extrude_mm"], 1),
            "filament_g": round(grams(t["extrude_mm"]), 2),
            "extrusion_moves": t["moves"],
            "active_min": round(t["active_s"] / 60, 1),
            "parked_hot_min": round(t["parked_s"] / 60, 1),
            "max_nozzle_temp_c": t["max_temp_c"],
        }
    total_mm = sum(t["extrude_mm"] for t in tools.values())
    purge_g = grams(toolchanges * purge_mm3 / area)
    warnings = []
    if len(seen_tools) > 4:
        warnings.append(f"{len(seen_tools)} tools used but the U1 has 4 toolheads — check filament mapping.")
    if toolchanges == 0 and len(seen_tools) <= 1:
        warnings.append("Single-tool job: no toolchanges found.")
    for name, t in per_tool.items():
        if t["parked_hot_min"] > 60 and t["filament_g"] > 0:
            warnings.append(f"{name} sits parked-hot ~{t['parked_hot_min']} min — ooze/stringing risk on resume; "
                            "consider a lower standby temperature.")
    return {
        "file": path,
        "layers": layers,
        "toolchanges": toolchanges,
        "tools_used": sorted(f"T{t}" for t in seen_tools),
        "per_tool": per_tool,
        "total_filament_g": round(grams(total_mm), 3),
        "prime_wipe_waste_g": round(grams(waste_mm), 3),
        "skirt_brim_g": round(grams(skirt_mm), 3),
        "estimated_print_time_h": round(total_time_s / 3600, 2),
        "estimated_swap_time_min": round(toolchanges * swap_seconds / 60, 1),
        "single_nozzle_purge_estimate_g": round(purge_g, 1),
        "assumptions": {"density_g_cm3": density, "diameter_mm": diameter,
                        "purge_mm3_per_change": purge_mm3, "swap_seconds": swap_seconds,
                        "time_model": "commanded feedrates, no acceleration model"},
        "warnings": warnings,
    }


def render(r):
    out = [f"U1 Toolchange Analyzer — {r['file']}",
           f"Layers: {r['layers']}   Toolchanges: {r['toolchanges']}   Tools: {', '.join(r['tools_used']) or 'T0'}",
           f"Total filament: {r['total_filament_g']} g   Prime/wipe waste: {r['prime_wipe_waste_g']} g   "
           f"Skirt/brim: {r['skirt_brim_g']} g",
           f"Est. print time: {r['estimated_print_time_h']} h   Est. swap time: {r['estimated_swap_time_min']} min",
           f"Same job on a single-nozzle swapper would purge ~{r['single_nozzle_purge_estimate_g']} g "
           f"(at {r['assumptions']['purge_mm3_per_change']} mm3/change).",
           "", f"{'Tool':<6}{'Filament':>12}{'Moves':>8}{'Active':>10}{'Parked-hot':>12}{'Max temp':>10}"]
    for name, t in r["per_tool"].items():
        temp = f"{t['max_nozzle_temp_c']:.0f}C" if t["max_nozzle_temp_c"] else "-"
        out.append(f"{name:<6}{t['filament_g']:>9.2f} g{t['extrusion_moves']:>8}"
                   f"{t['active_min']:>8.1f}m{t['parked_hot_min']:>10.1f}m{temp:>10}")
    for w in r["warnings"]:
        out.append("⚠ " + w)
    return "\n".join(out)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("gcode")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--density", type=float, default=1.24, help="filament density g/cm3 (PLA 1.24, PETG 1.27, TPU 1.21)")
    ap.add_argument("--diameter", type=float, default=1.75)
    ap.add_argument("--purge-mm3", type=float, default=120.0)
    ap.add_argument("--swap-seconds", type=float, default=5.0)
    a = ap.parse_args(argv)
    r = analyze(a.gcode, a.density, a.diameter, a.purge_mm3, a.swap_seconds)
    print(json.dumps(r, indent=2) if a.json else render(r))
    return 0


if __name__ == "__main__":
    sys.exit(main())
