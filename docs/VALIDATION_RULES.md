# SchedResQ Independent Validation Rules

The independent validator (`services/clash_detector.py`, `services/repair_validator.py`) evaluates the **complete proposed timetable** separately from the solver.

## Checks Performed

1. **Teacher Conflict**: Pairwise half-open overlap (`a.start < b.end and b.start < a.end`) for the same teacher.
2. **Class Conflict**: Pairwise overlap for the same class group.
3. **Room Conflict**: Pairwise overlap for the same room.
4. **Teacher Qualification**: Checks `TeacherSubjectQualification`. Missing records report `NOT CONFIGURED` (blocks approval for changed entries).
5. **Teacher Availability (Disruption & Replacement)**: Confirms no assignment overlaps a disrupted/blocked window and replacement teachers are explicitly `AVAILABLE`.
6. **Room Availability (Disruption & Replacement)**: Confirms replacement rooms are explicitly `AVAILABLE`.
7. **Laboratory Suitability**: Rejects any `LAB` session assigned to a `CLASSROOM` or mismatched `lab_type`.
8. **Room Capacity**: Compares `Room.capacity` vs `ClassGroup.student_count` when both are configured; otherwise reports `NOT CONFIGURED`.
9. **Baseline Conflict Awareness**: Runs the same detector on `base_version_id` before applying changes so pre-existing conflicts are reported separately.
