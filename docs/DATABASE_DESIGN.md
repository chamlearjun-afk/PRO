# SchedResQ Database Design

All persistence is managed via SQLAlchemy ORM (`models/`) and Flask-Migrate (`migrations/`), supporting SQLite in development and PostgreSQL in production.

## Tables

- `teachers`: `id`, `name` (unique), `short_code`, `email`, `is_active`, `created_at`
- `subjects`: `id`, `name` (unique), `code`, `session_type` (`LECTURE`/`LAB`), `requires_lab`, `required_lab_type`
- `teacher_subject_qualifications`: `id`, `teacher_id` (FK), `subject_id` (FK), `is_qualified`, `notes` (UniqueConstraint on `teacher_id, subject_id`)
- `class_groups`: `id`, `name` (unique), `student_count` (nullable; `> 0` when set)
- `rooms`: `id`, `name` (unique), `room_type` (`CLASSROOM`/`LAB`), `lab_type`, `capacity` (nullable; `> 0` when set), `is_active`
- `teacher_availabilities` & `room_availabilities`: `start_time < end_time`, `status` (`AVAILABLE`/`BLOCKED`), optional `specific_date` and `day_of_week`
- `timetable_versions`: `version_number` (unique), `parent_version_id` (self-FK), `disruption_id`, `description`, `is_active`, `created_by`
- `timetable_entries`: `version_id` (FK), `class_group_id` (FK), `subject_id` (FK), `teacher_id` (FK), `room_id` (FK), `start_time < end_time`, `session_type`, `is_modified_by_repair`, `source_entry_id`
- `disruptions`: `raw_text`, `source_mode`, `ai_confidence`, `parsed_payload` (JSON), `resource_type`, `resource_ids` (JSON), `target_date`, `start_time`, `end_time`, `status`, `base_version_id` (FK), `readiness_report` (JSON), `impact_report` (JSON)
- `repair_proposals`: `disruption_id` (FK), `base_version_id` (FK), `option_rank`, `changes` (JSON), `score_tuple` (JSON), `explanation`, `validation_status`, `validation_report` (JSON), `status` (`PROPOSED`/`APPROVED`/`REJECTED`/`STALE`)
- `student_notices`: `disruption_id` (FK), `proposal_id` (FK), `timetable_version_id` (FK), `class_group_id` (FK), `message`, `approval_status`
- `audit_logs`: `event_type`, `entity_type`, `entity_id`, `actor`, `summary`, `details` (JSON), `created_at`
