import os
import tempfile
import unittest
from datetime import date, timedelta
from werkzeug.security import generate_password_hash
from app import app, db, init


class BookingTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        app.config.update(
            TESTING=True,
            DATABASE=os.path.join(self.tmp.name, 'test.db'),
        )
        with app.app_context():
            init()
            db().execute(
                "INSERT INTO users(id, name, phone, password, role) VALUES (?, ?, ?, ?, 'admin')",
                ('ADMIN01', 'Sports Admin', '9000000001', generate_password_hash('Admin@2026')),
            )
            db().commit()
        self.client = app.test_client()

    def tearDown(self):
        self.tmp.cleanup()

    def post(self, path, data):
        token = self.client.get('/api/session').json['csrf']
        return self.client.post(
            '/api/' + path,
            json=data,
            headers={'X-CSRF-Token': token},
        )

    def test_court_selection_otp_payment_and_daily_limit(self):
        day1 = (date.today() + timedelta(days=1)).isoformat()
        day2 = (date.today() + timedelta(days=2)).isoformat()

        # 1. Select Court 1 & 2 first via public overview (only 2 courts, 1 hour 5-8 PM)
        ov = self.client.get(f'/api/overview?date={day1}').json
        self.assertEqual(len(ov['courts']), 2)
        self.assertEqual([c['name'] for c in ov['courts']], ['Court 1', 'Court 2'])
        self.assertEqual(
            [(s['start'], s['end']) for s in ov['courts'][0]['slots']],
            [('17:00', '18:00'), ('18:00', '19:00'), ('19:00', '20:00')],
        )

        # 2. Register student 24B95A7200 with linked mobile number
        reg = self.post('register', {'id': '24B95A7200', 'name': 'SRKR Student', 'phone': '9876543210'})
        self.assertEqual(reg.status_code, 201)
        reg2 = self.post('register', {'id': '24B95A7201', 'name': 'Other Student', 'phone': '9876543211'})
        self.assertEqual(reg2.status_code, 201)

        # 3. Send OTP to linked mobile and verify wrong vs right OTP
        otp_res = self.post('otp/send', {'id': '24B95A7200', 'date': day1})
        self.assertEqual(otp_res.status_code, 200)
        otp = otp_res.json['demo_otp']
        self.assertEqual(self.post('otp/verify', {'id': '24B95A7200', 'otp': '000000'}).status_code, 401)
        self.assertEqual(self.post('otp/verify', {'id': '24B95A7200', 'otp': otp}).status_code, 200)

        # 4. Make payment and confirm 1-hour slot on Court 1 (slot 1: 17:00-18:00)
        bk = self.post('bookings', {'slot_id': 1, 'date': day1, 'payment_method': 'UPI'})
        self.assertEqual(bk.status_code, 201)
        self.assertEqual(bk.json['booking']['payment'], 'paid')
        bid = bk.json['id']

        # 5. Same student cannot book Court 2 at a different hour on day1 (1 slot/day)
        self.assertEqual(
            self.post('bookings', {'slot_id': 5, 'date': day1, 'payment_method': 'UPI'}).status_code,
            409,
        )
        self.assertEqual(
            self.post('otp/send', {'id': '24B95A7200', 'date': day1}).status_code,
            409,
        )

        # 6. Same student can book on day2
        self.assertEqual(
            self.post('bookings', {'slot_id': 2, 'date': day2, 'payment_method': 'Card'}).status_code,
            201,
        )

        # 7. Another student cannot book already-taken Court 1 slot 1 on day1
        self.post('logout', {})
        otp2 = self.post('otp/send', {'id': '24B95A7201', 'date': day1}).json['demo_otp']
        self.post('otp/verify', {'id': '24B95A7201', 'otp': otp2})
        self.assertEqual(
            self.post('bookings', {'slot_id': 1, 'date': day1, 'payment_method': 'UPI'}).status_code,
            409,
        )

        # 8. Cancelling paid booking sets payment to refund_due and admin can mark refunded
        self.post('logout', {})
        otp1 = self.post('otp/send', {'id': '24B95A7200'}).json['demo_otp']
        self.post('otp/verify', {'id': '24B95A7200', 'otp': otp1})
        cancel_res = self.post(f'bookings/{bid}/cancel', {})
        self.assertEqual(cancel_res.status_code, 200)
        self.assertEqual(cancel_res.json['booking']['payment'], 'refund_due')

        self.post('logout', {})
        self.assertEqual(self.post('login', {'id': 'ADMIN01', 'password': 'Admin@2026'}).status_code, 200)
        self.assertEqual(self.post(f'bookings/{bid}/payment', {'status': 'refunded'}).status_code, 200)


if __name__ == '__main__':
    unittest.main()
