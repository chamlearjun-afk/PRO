# SchedResQ Scheduling Engine

The scheduling engine (`services/constraint_model.py`, `services/scheduler.py`, `services/solution_ranker.py`) is a **deterministic backtracking constraint solver** with forward conflict pruning.

## Hard Constraints (Never Relaxed)

1. Teacher must be active, explicitly `QUALIFIED` for the subject, explicitly `AVAILABLE` for the entire `[start_time, end_time)` interval, not disrupted, and free of overlapping assignments.
2. Room must be active, match `room_type` (`LAB` for practical/lab sessions, `CLASSROOM` for lectures) and `lab_type` if configured, satisfy `capacity >= student_count` when both are configured, not be disrupted, and be free of overlapping assignments.
3. Original lecture time slots are preserved by default.
4. Multiple affected entries are solved jointly so combined replacements never clash with each other.

## Lexicographic Optimization Priorities

Solutions are ranked by `compute_lexicographic_score()` in strict order:
1. Total changed timetable entries (minimize)
2. Number of previously repaired entries modified again (minimize — repair stability)
3. Total teacher changes (minimize)
4. Total room changes (minimize)
5. Deterministic alphabetical tie-breaker

## Search Limits

- `SOLVER_MAX_NODES` (default `5000`)
- `SOLVER_TIME_LIMIT_SECONDS` (default `5.0`)
If either limit is hit before exhausting the search space without finding a valid solution, the solver returns `SEARCH_INCOMPLETE` with `"Search limit reached; the result is incomplete."`.
