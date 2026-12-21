# Mayak 1.3 measurements

What changes the time you wait after a click? Checking three character files was 2.19 times as fast with Rust in this run. On a small layout, interpreter and process startup took more time than most of the geometry work. The release keeps both implementations.

## End-to-end requests

These are wall-clock medians in milliseconds on one Windows x64 computer with an Intel Core Ultra 9 275HX. The tests used embedded CPython 3.14.11 and release-mode Rust 1.99.1 extensions. Lower is better. Each row has 25 measured pairs. The order alternates and the initial warm-up pair is excluded. Files may be in the OS cache. No editor or rendering time is included.

| Request | Python | Rust | What the timer covers |
| --- | ---: | ---: | --- |
| Inspect three Warden files, 10,840,724 bytes | 473.95 | 216.39 | Windows command, interpreter startup, file checks and JSON decoding |
| Sample 192 starts, 73 objects | 140.35 | 128.51 | Grid worker process through decoded reply |
| Sample 192 starts, 500 objects | 239.68 | 151.70 | Same worker on an expanded copy |
| Compare 128 start edits, 73 objects | 176.21 | 172.68 | Windows command through decoded report |
| Compare 128 start edits, 500 objects | 247.19 | 193.57 | Same command on an expanded copy |

All pairs produced matching results after excluding timing and backend labels. The smaller grid finished faster with Rust in 19 of 25 pairs. The larger grid did so in all 25. The 73-object layout is the stock Atrium. The 500-object layout is a deterministic synthetic stress test, including placements that trigger warnings. These measurements say nothing about in-game FPS.

## Where time goes

The batch planner test uses the same validated scene for independent edits. Each request includes checks, conversion, revision hashes, spawn warnings and differences. The original one-edit-at-a-time method is kept as a reference. It is much slower for batches, so the table compares the two optimized paths.

| Work | Python, ms | Rust, ms | Scope |
| --- | ---: | ---: | --- |
| 128 start edits on 73 objects | 9.24 | 2.57 | In memory, 21 runs per path |
| 128 start edits on 500 objects | 87.16 | 16.00 | In memory, 21 runs per path |
| 128 gate edits on 73 objects | 14.55 | 10.51 | In memory, 21 runs per path |
| One gate edit on 73 objects | 132.45 | 146.89 | New Python process, 15 runs per path |
| 128 gate edits on 73 objects | 215.47 | 232.77 | New Python process, 15 runs per path |

Some cold calls were faster in Python. This includes the 128-gate command on this machine. Automatic planning favors Python below eight patches. For larger batches it tries the native module when compatible. You can force `--backend python` for a particular workload. Raw timings and reference results are in [the measurement data](Benchmark-data.json). Expect timings to vary by machine and workload.

## Repeat the tests

Use a fresh Windows x64 release containing the two native extensions, an unchanged Atrium and an empty output location. Use a simple writable path without shell metacharacters. These commands create three local JSON reports and leave the saved layout unchanged.

```powershell
.\studio.cmd seed
.\verify-workshops.cmd
$py = ".\Runtime\Python\python.exe"
& $py -B Characters\Tests\command_time.py inspect-times.json Characters\Library\Warden-Motion.glb Characters\Library\Warden-ember.glb Characters\Library\Warden.glb --runs 25
& $py -B Variants\Tests\requests_time.py --out request-times.json --repeat 25
& $py -B Variants\Tests\benchmark.py layout-times.json --repeat 21 --classic 21 --cli 15
```

The first test alternates explicit backends. The second creates two temporary workspaces with the same source, one with the Rust module and one without. The third rotates the order of the reference, Python and Rust paths. Each test stops if the implementations disagree. Choose fresh report filenames for a second run.

Read the [character setup](Character-tools.md), [layout guide](Layouts.md) and [build instructions](Build.md) for details.
