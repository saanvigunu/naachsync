# naachsync

a small command-line tool for sketching choreography: moves and formations timed to the count, checked against the song's bpm.

i dance on naach, a bollywood fusion team. the part i love most is finally syncing a tricky move with the music, and the part that eats practice time is working out where everything lands. this is the smallest tool that helps with that: you enter a routine move by move (name, the count it starts on, how many counts it lasts, who is doing it), and it shows the timeline, turns counts into real timestamps at the song's bpm, and flags timing problems.

## what it does

- build a routine move by move: name, start count, length in counts, formation
- timeline of the routine ordered by count
- `sync`: each move's timestamp at the routine's bpm, so you can line it up with the actual song
- `check`: flags two moves in the same formation that share counts, and stretches of 8+ counts where nothing happens

## what it does not do (on purpose)

- **it knows no dance moves and suggests nothing.** everything comes from what you enter. it is a notebook with a timing calculator, not a choreographer.
- **`check` only checks timing.** it cannot judge how anything looks, whether a formation change is doable, or whether a transition is clean.
- **no guessing.** `sync` refuses to run without a bpm instead of assuming one.
- **the sample routine is fictional.** `sample_routine.json` is there so you can try the commands. it says fictional in the file and in the output, and it is not any real team's choreography.

## usage

python 3, standard library only. data lives in `~/.naachsync/routines.json` (or pass `--data PATH`).

```bash
python3 naachsync.py --data mine.json new demo --bpm 120
python3 naachsync.py --data mine.json add demo --name "intro" --start 1 --counts 8
python3 naachsync.py --data mine.json add demo --name "chorus" --start 9 --counts 16 -x-formation "front line"
python3 naachsync.py --data mine.json add demo --name "bridge" --start 33 --counts 8
```

```
$ python3 naachsync.py --data mine.json timeline demo
demo - timeline by count:
  counts 1-8     [full team] intro
  counts 9-24    [front line] chorus
  counts 33-40   [full team] bridge

$ python3 naachsync.py --data mine.json sync demo
demo at 120 bpm (count 1 = 0:00):
   0:00.0  counts 1-8     [full team] intro
   0:04.0  counts 9-24    [front line] chorus
   0:16.0  counts 33-40   [full team] bridge

$ python3 naachsync.py --data mine.json check demo
  gap: 8 counts with nothing happening (counts 25-32)
```

count 1 is the start of the song, and each count is one beat, so the timestamp of a move is `(start - 1) * 60 / bpm` seconds.

other commands: `moves` (list moves as entered), `sample` (write the fictional sample file to a fresh path).

## tests

```bash
python3 -m unittest -v
```

15 tests, standard library only, covering input rules, timeline ordering, the bpm math, overlap and gap detection, and the fictional sample path.
