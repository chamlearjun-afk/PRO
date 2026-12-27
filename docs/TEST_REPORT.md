# SchedResQ Automated Test Report

**Test Runner:** `pytest 8.3.5` (Python 3.12.10)  
**Command Executed:** `.venv\Scripts\python.exe -m pytest -v`  
**Result:** **22 passed, 0 failed** in 1.50s

## Test Coverage Summary

- `tests/test_parser.py` (5 passed): Teacher leave after time, full-day absence & spelling variants, room/lab unavailability, ambiguous laboratory clarification, invalid time & unknown resource detection.
- `tests/test_impact_and_readiness.py` (2 passed): Official AIgnite half-open interval impact (`SY-B DSA 11:00–12:00` affected, `SY-A DSA 10:00–11:00` unaffected), missing qualification reported as `Missing` rather than `unqualified`.
- `tests/test_scheduler_and_constraints.py` (5 passed): Official sample refuses to invent Deshmukh's qualification (`NO_VALID_SOLUTION`), solves once qualified, lab never assigned to classroom, multi-lecture joint solve, search limit `SEARCH_INCOMPLETE`.
- `tests/test_validator_and_simulation.py` (3 passed): Independent clash detection (teacher/room/lab/capacity), what-if simulation leaves DB & notices untouched.
- `tests/test_approval_and_sequential.py` (3 passed): Transactional approval & duplicate/stale protection, sequential disruption preserving earlier repair on v2→v3, sequential invalidation reporting `NO VALID SOLUTION`.
- `tests/test_import_export_and_persistence.py` (3 passed): PostgreSQL URL normalization, CSV import validation & export, persistence across application restarts.
- `tests/test_routes_e2e.py` (1 passed): End-to-end HTTP route & API workflow verification, confirming `SchedResQ` branding and zero `ClassRescue` references.
