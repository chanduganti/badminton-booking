# SRKR Engineering College — Badminton Court Booking

Clean, white-and-crimson college badminton booking system for **Court 1** and **Court 2**.

## Booking Flow
1. **Select Court & Time**: Choose **Court 1** or **Court 2** for a **1-hour slot** (`5:00 PM – 6:00 PM`, `6:00 PM – 7:00 PM`, or `7:00 PM – 8:00 PM`).
2. **Register Number & Mobile OTP**: Enter your student register number (e.g. `24B95A7200`) to receive a 6-digit OTP on your linked mobile number (or link a new mobile number).
3. **Payment & Court Pass**: Complete payment (`UPI`, `Card`, or `Net Banking`) to confirm your 1-hour slot and generate a printable Court Pass.
4. **Fair-Play Limit**: Strictly **1 slot per student per day**.

## Quick Start
```bash
pip install -r requirements.txt
flask --app app run
```
Open http://127.0.0.1:5000. Demo student: `24B95A7200` (linked mobile `9876543210`). Admin: `ADMIN01` / `Admin@2026`.

## Tests
```bash
python -m unittest discover -s tests -v
```
