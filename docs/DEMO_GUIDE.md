# SchedResQ Demonstration Guide (AIgnite 2026)

1. **Command Centre (`/`)**: Show live database counts, active `Timetable v1`, and official AIgnite 2026 baseline in **Timetable Explorer (`/timetable`)**.
2. **Natural-Language Disruption (`/disruptions/new`)**:
   - Enter `"Patil sir is on leave after 11."` and click **Interpret Request** to show half-open interval `[11:00, 18:00)` and missing-date prompt.
   - Confirm a date and proceed to **Impact Analysis**: show `SY-A DSA (10:00–11:00)` is unaffected while `SY-B DSA (11:00–12:00)` is directly affected.
   - Run the solver: show that **SchedResQ refuses to invent Deshmukh's DSA qualification** (`NO VALID SOLUTION`).
3. **Configure Qualification (`/resources`)**:
   - Sign in as Coordinator (`coordinator` / `schedresq-admin`) and explicitly confirm `Deshmukh` is qualified for `DSA`.
4. **Solve, Simulate, Validate & Approve**:
   - Re-run solver on the disruption -> `Option 1: Deshmukh in Room 302` (`Validation: PASS`).
   - Open **What-If Simulate** to preview before/after without changing DB.
   - Open **Validation Report** to show independent checks.
   - Click **Approve Repair** -> creates `Timetable v2` and generates class-specific notice for `SY-B`.
5. **Sequential Disruption**:
   - Report `"Room 302 is unavailable from 11 to 13 today."` -> system uses `v2`, moves `SY-B DSA (Deshmukh)` and `SY-B Maths (Joshi)` to `Room 303` (`v3`), preserving `Deshmukh`!
