#!/usr/bin/env python3
"""naachsync - a small CLI for sketching choreography: moves and formations
timed to the count.

You build a routine move by move: each move has a name, the count it starts
on, how many counts it lasts, and the formation it happens in. The tool shows
the routine as a timeline by count, converts counts to timestamps when you
give it the song's BPM (so you can check the routine against the actual
music), and flags overlaps and long empty stretches.

Everything comes from what you enter. The tool does not know any dance moves,
does not suggest choreography, and the sample routine is fictional.

Data lives in a plain JSON file (default: ~/.naachsync/routines.json).

Commands:
  new        create a routine (optionally with the song's BPM)
  add        add a move to a routine
  timeline   show the routine's moves ordered by count
  sync       show each move's timestamp at the routine's BPM
  check      flag overlaps in a formation and long gaps
  moves      list the moves of a routine as entered
  sample     write a clearly-labeled FICTIONAL sample routine for trying it out
"""

import argparse
import json
import os
from datetime import datetime

DEFAULT_DATA_PATH = os.path.expanduser("~/.naachsync/routines.json")

FICTIONAL_NOTICE = (
    "FICTIONAL sample routine for trying out the commands. "
    "This is not a real team's choreography."
)


def load_data(path):
    if not os.path.exists(path):
        return {"routines": {}}
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    if "routines" not in data or not isinstance(data["routines"], dict):
        raise SystemExit(f"error: {path} does not look like a naachsync data file")
    return data


def save_data(path, data):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
        f.write("\n")


def get_routine(data, name):
    if name not in data["routines"]:
        known = ", ".join(sorted(data["routines"])) or "none yet"
        raise SystemExit(f"error: no routine named '{name}' (have: {known})")
    return data["routines"][name]


def validate_count(value, label, minimum=1):
    if value < minimum:
        raise SystemExit(f"error: {label} must be at least {minimum}")


def cmd_new(args):
    data = load_data(args.data)
    if args.routine in data["routines"]:
        raise SystemExit(f"error: routine '{args.routine}' already exists")
    if args.bpm is not None:
        validate_count(args.bpm, "bpm", 20)
    data["routines"][args.routine] = {
        "bpm": args.bpm,
        "notes": args.notes or "",
        "moves": [],
    }
    save_data(args.data, data)
    bpm_note = f" at {args.bpm} bpm" if args.bpm else " (no bpm set - add moves anyway, sync needs it)"
    print(f"created routine '{args.routine}'{bpm_note}")


def cmd_add(args):
    validate_count(args.start, "start count")
    validate_count(args.counts, "counts")
    data = load_data(args.data)
    routine = get_routine(data, args.routine)
    routine["moves"].append(
        {
            "name": args.name,
            "start": args.start,
            "counts": args.counts,
            "formation": args.formation or "full team",
            "note": args.note or "",
        }
    )
    save_data(args.data, data)
    print(
        f"added '{args.name}' to {args.routine}: counts {args.start}-"
        f"{args.start + args.counts - 1}, formation: {args.formation or 'full team'}"
    )


def sorted_moves(routine):
    return sorted(routine["moves"], key=lambda m: (m["start"], m["name"]))


def fmt_range(m):
    end = m["start"] + m["counts"] - 1
    if end == m["start"]:
        return f"count {m['start']}"
    return f"counts {m['start']}-{end}"


def cmd_timeline(args):
    data = load_data(args.data)
    routine = get_routine(data, args.routine)
    moves = sorted_moves(routine)
    if not moves:
        print(f"'{args.routine}' has no moves yet. Add one with `naachsync add`.")
        return
    print(f"{args.routine} - timeline by count:")
    for m in moves:
        note = f"  - {m['note']}" if m.get("note") else ""
        print(f"  {fmt_range(m):<14} [{m['formation']}] {m['name']}{note}")


def count_to_seconds(count, bpm):
    # count 1 starts at 0:00; each count lasts one beat
    return (count - 1) * 60.0 / bpm


def fmt_time(seconds):
    minutes = int(seconds // 60)
    secs = seconds - minutes * 60
    return f"{minutes}:{secs:04.1f}"


def cmd_sync(args):
    data = load_data(args.data)
    routine = get_routine(data, args.routine)
    bpm = routine.get("bpm")
    if not bpm:
        raise SystemExit(
            f"error: no bpm set on '{args.routine}'. "
            "Recreate it with --bpm (or edit the data file) to use sync."
        )
    moves = sorted_moves(routine)
    if not moves:
        print(f"'{args.routine}' has no moves yet.")
        return
    print(f"{args.routine} at {bpm} bpm (count 1 = 0:00):")
    for m in moves:
        t = count_to_seconds(m["start"], bpm)
        print(f"  {fmt_time(t):>7}  {fmt_range(m):<14} [{m['formation']}] {m['name']}")


def cmd_check(args):
    data = load_data(args.data)
    routine = get_routine(data, args.routine)
    moves = sorted_moves(routine)
    if not moves:
        print(f"'{args.routine}' has no moves yet, nothing to check.")
        return
    problems = 0

    # overlap: two moves in the same formation whose count ranges intersect
    for i in range(len(moves)):
        for j in range(i + 1, len(moves)):
            a, b = moves[i], moves[j]
            if a["formation"] != b["formation"]:
                continue
            a_end = a["start"] + a["counts"] - 1
            b_end = b["start"] + b["counts"] - 1
            if a["start"] <= b_end and b["start"] <= a_end:
                print(
                    f"  overlap in '{a['formation']}': '{a['name']}' ({fmt_range(a)}) "
                    f"and '{b['name']}' ({fmt_range(b)}) share counts"
                )
                problems += 1

    # gaps: stretches with no move happening anywhere
    last_end = None
    for m in moves:
        if last_end is not None and m["start"] > last_end + 1:
            gap = m["start"] - last_end - 1
            if gap >= 8:
                print(
                    f"  gap: {gap} counts with nothing happening "
                    f"(counts {last_end + 1}-{m['start'] - 1})"
                )
                problems += 1
        end = m["start"] + m["counts"] - 1
        last_end = end if last_end is None else max(last_end, end)

    if problems == 0:
        print("no overlaps or long gaps found. (the tool checks timing only - it cannot judge how it looks.)")


def cmd_moves(args):
    data = load_data(args.data)
    routine = get_routine(data, args.routine)
    if not routine["moves"]:
        print(f"'{args.routine}' has no moves yet.")
        return
    print(f"{args.routine} - moves as entered:")
    for i, m in enumerate(routine["moves"], 1):
        print(f"  {i}. {m['name']} ({fmt_range(m)}, {m['formation']})")


def cmd_sample(args):
    if os.path.exists(args.data):
        raise SystemExit(
            f"error: {args.data} already exists; not overwriting a data file. "
            "Point --data at a fresh path for the sample."
        )
    sample = {
        "notice": FICTIONAL_NOTICE,
        "routines": {
            "fictional-opener": {
                "bpm": 100,
                "notes": "fictional sample routine",
                "moves": [
                    {"name": "walk on + hit pose", "start": 1, "counts": 8,
                     "formation": "full team", "note": "fictional sample move"},
                    {"name": "bharatanatyam section", "start": 9, "counts": 16,
                     "formation": "front line", "note": "fictional sample move"},
                    {"name": "bhangra burst", "start": 25, "counts": 16,
                     "formation": "full team", "note": "fictional sample move"},
                    {"name": "partner spins", "start": 41, "counts": 8,
                     "formation": "pairs", "note": "fictional sample move"},
                    {"name": "ending pose", "start": 49, "counts": 8,
                     "formation": "full team", "note": "fictional sample move"},
                ],
            }
        },
    }
    save_data(args.data, sample)
    print(f"wrote fictional sample routine to {args.data}")
    print("note: " + FICTIONAL_NOTICE)


def build_parser():
    p = argparse.ArgumentParser(
        prog="naachsync",
        description="Sketch choreography: moves and formations timed to the count.",
    )
    p.add_argument(
        "--data",
        default=DEFAULT_DATA_PATH,
        help=f"path to the data file (default: {DEFAULT_DATA_PATH})",
    )
    sub = p.add_subparsers(dest="command", required=True)

    pn = sub.add_parser("new", help="create a routine")
    pn.add_argument("routine")
    pn.add_argument("--bpm", type=int, help="song tempo, needed for `sync`")
    pn.add_argument("--notes")
    pn.set_defaults(func=cmd_new)

    pa = sub.add_parser("add", help="add a move to a routine")
    pa.add_argument("routine")
    pa.add_argument("--name", required=True)
    pa.add_argument("--start", type=int, required=True, help="count the move starts on (count 1 = song start)")
    pa.add_argument("--counts", type=int, required=True, help="how many counts the move lasts")
    pa.add_argument("--formation", help="who does it (default: full team)")
    pa.add_argument("--note")
    pa.set_defaults(func=cmd_add)

    pt = sub.add_parser("timeline", help="moves ordered by count")
    pt.add_argument("routine")
    pt.set_defaults(func=cmd_timeline)

    ps = sub.add_parser("sync", help="each move's timestamp at the routine's bpm")
    ps.add_argument("routine")
    ps.set_defaults(func=cmd_sync)

    pc = sub.add_parser("check", help="flag overlaps in a formation and long gaps")
    pc.add_argument("routine")
    pc.set_defaults(func=cmd_check)

    pm = sub.add_parser("moves", help="list moves as entered")
    pm.add_argument("routine")
    pm.set_defaults(func=cmd_moves)

    px = sub.add_parser("sample", help="write a fictional sample routine")
    px.set_defaults(func=cmd_sample)

    return p


def main(argv=None):
    args = build_parser().parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()
