SRKR Engineering College — Badminton Court Booking

A professional white-and-crimson web application built with Flask, SQLite, and HTML5 Canvas for reserving indoor badminton courts (Court 1 and Court 2) at SRKR Engineering College.

Features
Select Court First: Students choose Court 1 or Court 2 for 1-hour evening slots (5:00 PM – 6:00 PM, 6:00 PM – 7:00 PM, 7:00 PM – 8:00 PM).
Register Number & Mobile OTP: Students enter their register number (e.g., 24B95A7200) to receive a 6-digit OTP on their linked mobile number (or link a new mobile number inline).
Payment Before Confirmation: Supports UPI / QR, Debit / Credit Card, and Net Banking checkout before issuing a printable SRKR Badminton Court Pass.
Strict 1 Slot Per Student Per Day: Enforced atomically inside SQLite write transactions across both courts.
Admin Console: Search bookings by register number or date, cancel slots, and track refunds.
Dynamic White & Crimson UI: Subtle animated badminton court and shuttlecock canvas backdrop with responsive layout.
Project Structure
text
badminton-booking/
├── app.py              # Flask API, OTP verification, payment & booking logic
├── schema.sql          # SQLite schema + Court 1 & Court 2 (5–8 PM slots)
├── requirements.txt    # Python dependencies (Flask)
├── templates/
│   └── index.html      # 3-step booking interface & Court Pass modal
├── static/
│   ├── style.css       # SRKR white & crimson theme
│   └── app.js          # Stepper flow, OTP/payment handlers & shuttle canvas
└── tests/
    └── test_booking.py # Unit tests for courts, OTP, payment & 1-slot/day rule
Quick Start
bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
flask --app app run

Open http://127.0.0.1:5000 in your browser. The SQLite database and demo accounts auto-initialize on first run:

Demo Student: 24B95A7200 
Admin: ADMIN01 / Admin@2026
