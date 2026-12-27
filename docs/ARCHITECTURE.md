# SchedResQ Architecture

SchedResQ separates responsibilities into clean, testable layers:

1. **Presentation Layer (`templates/`, `static/`)**: Bootstrap 5 UI with CSRF-protected forms and fetch helpers.
2. **API & Routing Layer (`routes/`)**: 8 Flask blueprints (`dashboard`, `timetable`, `resources`, `disruption`, `repairs`, `notices`, `history`, `import_export`) with server-side coordinator authentication.
3. **AI Understanding Layer (`services/ai_service.py`, `services/disruption_parser.py`)**: Optional Gemini structured extraction with deterministic regex/rule fallback. User input is treated strictly as data.
4. **Domain Validation Layer (`services/entity_resolver.py`, `services/input_validator.py`, `services/data_readiness.py`)**: Entity resolution, ambiguity detection, date/time validation, and data-completeness checks.
5. **Impact Analysis Layer (`services/impact_analyzer.py`)**: Half-open interval overlap analysis and dependency graph generation.
6. **Scheduling & Optimization Layer (`services/constraint_model.py`, `services/scheduler.py`, `services/solution_ranker.py`)**: Deterministic backtracking constraint solver with forward conflict pruning, node/time limits, and lexicographic ranking.
7. **Independent Validation Layer (`services/clash_detector.py`, `services/repair_validator.py`)**: Evaluates the complete proposed timetable independently of the solver and separates pre-existing baseline conflicts.
8. **Simulation Layer (`services/simulation_service.py`)**: In-memory before-and-after preview without database mutation.
9. **Approval, Versioning, Notices & Audit Layer (`services/approval_service.py`, `services/version_service.py`, `services/notice_generator.py`)**: Transactional version creation, stale-proposal protection, notice generation, and audit logging.
