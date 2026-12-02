# CivicTrack Web 3.0

A Flask + SQLite + HTML/CSS/JavaScript OOP municipal complaint tracking demonstration.

## Run on macOS

```bash
cd CivicTrack_Web
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
python app.py
```

Open http://127.0.0.1:5000

## Demo accounts

- Admin: admin@civictrack.in / admin123
- Citizen: citizen@civictrack.in / citizen123
- Citizen: meera@civictrack.in / citizen123
- Officer: rohit@civictrack.in / officer123
- Officer: neha@civictrack.in / officer123

## What's new in 2.1

- Larger KPI cards, charts, headings, tables and spacing.
- Admin: 14-day complaint activity line chart, status doughnut, department workload and priority chart.
- Citizen: personal status doughnut and 14-day complaint activity chart; data is scoped to the signed-in citizen.
- Officer: assigned-work status, priority queue and 14-day activity charts.
- Responsive layout for desktop and mobile.
- Charts use role-scoped records from SQLite.

This is an academic demonstration app. Change the Flask secret key and add deployment hardening before public use.

## Visual update 2.2

- Enlarged sign-in panel and form controls.
- Replaced generic marketing copy with a practical civic-service introduction.
- Softer municipal colour palette, quieter shadows and less rounded-card styling.
- Smooth page entrance, subtle card hover, input focus, button and navigation transitions.
- Respects reduced-motion accessibility preference.

## Visual update 3.0 — Antigravity-inspired direction

- Full visual reset to an atmospheric dark interface with electric cyan, blue and violet accents.
- New asymmetric login experience with orbital city-process motif and glass access panel.
- Dark command-centre dashboards, luminous KPI cards, dark data tables and status indicators.
- Subtle entrance, hover, focus and orbit animations; reduced-motion accessibility is respected.
- Existing Flask routes, SQLite schema, user roles, complaint tracking and OOP classes retained.

## CivicTrack 3.0 — Editorial civic design

A complete visual redesign using forest green, warm paper and terracotta. The design avoids neon sci-fi effects and generic gradient-heavy SaaS styling. Flask/OOP backend, SQLite schema, role access and complaint workflows are retained.

## CivicTrack 4.0 feature update

New functionality:
- Role-scoped notification centre with unread counts and mark-read actions.
- Notifications generated for new complaints, assignments, progress updates and reopening.
- Search and filters by text, status and priority on each role dashboard.
- Admin operations page with officer workload, resolution, overdue and feedback metrics.
- Audit log review for accountability.
- CSV export of the full complaint register.
- Optional delay/blocker notes appended to officer progress history.

The notifications table is created with CREATE TABLE IF NOT EXISTS at startup, so existing SQLite databases are upgraded without deleting complaint data.

## CivicTrack 5.0 feature update

- Admin user management: create officer accounts and deactivate/reactivate non-admin users.
- Automatic SLA escalation: the first dashboard request after a complaint's due date flags it once, creates notifications for administrators and the assigned officer, and writes an audit event.
- City complaint map: Leaflet + OpenStreetMap, using only coordinates entered with complaints; no coordinates are fabricated.
- Citizen photo evidence: optional PNG/JPG/WEBP upload, 5 MB maximum.
- Complaint PDF report: authenticated, role-scoped report download. Install requirements to enable ReportLab PDF generation.
- Complaint intake now accepts optional latitude/longitude. Coordinates are validated before saving.
- Existing databases are upgraded using additive SQLite ALTER TABLE migrations; complaint history is retained.

For a map pin, enter latitude and longitude when submitting a complaint. The map is intentionally empty for records without verified coordinates.
