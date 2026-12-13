# Replication package: teacher-approved grade publication across campus and central services

All code uses the Python standard library (tested with CPython 3.13). The formal model needs Java and
`tla2tools.jar` (TLA+ tools 1.8.0, https://github.com/tlaplus/tlaplus/releases).

| Path | Content |
|---|---|
| `grade_model.py` | Executable reference model of Algorithms 1 and 2 with three switchable mechanisms (authority, idempotency, ordering) |
| `analyze.py` | Paired replay (5 schedules x 20 timing variants x rule) and the exhaustive check of all 360 delivery orders |
| `fig3.py` | Draws Fig. 3 (needs matplotlib) |
| `runs.csv`, `results.txt` | Output of `python analyze.py` |
| `tla/GradeSync.tla` | TLA+ specification; `MC_w3_*`/`MC_w4_*` model configurations (three approvals; plus a competing teacher edit) |
| `tla/RESULTS.md`, `tla/results.json`, `tla/cex/` | TLC verdicts per mechanism combination and counterexample traces |
| `system_check/` | Fault-injection check on the deployed services: normal delivery, duplicate delivery, worker restart with pending work, stale result after an answer edit (4 cases x 3 repetitions) |

Reproduce:

```
python analyze.py                       # writes runs.csv, prints the tables
cd tla && python gen.py && python runall.py   # needs tla2tools.jar in tla/
```

Rules: `A` arrival order (comparator), `B` candidate protocol, `L` timestamp ordering as in LTI AGS,
`B-authority`, `B-idem`, `B-order` = B with one mechanism removed. The provisional score reaches the
central gateway only in the paired replay. Times are on a logical clock with zero processing cost.
