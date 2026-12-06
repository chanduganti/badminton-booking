import os
import re
import secrets
import sqlite3
import time as time_mod
from datetime import date, datetime, time, timedelta
from flask import Flask, g, jsonify, render_template, request, session
from werkzeug.security import check_password_hash, generate_password_hash

app = Flask(__name__)
DEFAULT_DB = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'booking.db')
app.config.update(
    SECRET_KEY=os.getenv('SECRET_KEY') or secrets.token_hex(32),
    DATABASE=os.getenv('DATABASE', DEFAULT_DB),
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE='Lax',
)

REGISTER_ID_RE = re.compile(r'^[A-Z0-9]{4,20}$')
PHONE_RE = re.compile(r'^\d{10}$')
MAX_ADVANCE_DAYS = 14
ARENA_OPEN = '17:00'
ARENA_CLOSE = '20:00'
SLOT_DURATION_MINUTES = 60
OTP_TTL_SECONDS = 300

DEMO_ACCOUNTS = [
    ('24B95A7200', 'Student 24B95A7200', '9876543210', 'Password@123', 'student'),
    ('24B95A7201', 'Rahul Verma', '9876543211', 'Password@123', 'student'),
    ('24B95A7202', 'Ananya Reddy', '9876543212', 'Password@123', 'student'),
    ('24B95A7203', 'Karthik Sai', '9876543213', 'Password@123', 'student'),
    ('ADMIN01', 'Sports Coordinator', '9000000001', 'Admin@2026', 'admin'),
]


def db():
    """Return a per-request SQLite connection with foreign keys enabled."""
    if 'db' not in g:
        g.db = sqlite3.connect(app.config['DATABASE'], timeout=10)
        g.db.row_factory = sqlite3.Row
        g.db.execute('PRAGMA foreign_keys=ON')
    return g.db


@app.teardown_appcontext
def close(error):
    if 'db' in g:
        g.db.close()


def init():
    """Initialize schema and Court 1 & Court 2 evening 1-hour slots."""
    schema_path = os.path.join(app.root_path, 'schema.sql')
    with open(schema_path, 'r', encoding='utf-8') as f:
        db().executescript(f.read())
    db().commit()


def seed_demo_data():
    """Insert default student (24B95A7200), teammates, and admin if missing."""
    conn = db()
    for uid, name, phone, raw_pw, role in DEMO_ACCOUNTS:
        existing = conn.execute('SELECT 1 FROM users WHERE id=?', (uid,)).fetchone()
        if not existing:
            conn.execute(
                'INSERT INTO users(id, name, phone, password, role) VALUES (?, ?, ?, ?, ?)',
                (uid, name, phone, generate_password_hash(raw_pw), role),
            )
    conn.commit()


def ensure_initialized():
    """Auto-initialize database and demo accounts on first web request."""
    if app.config.get('TESTING'):
        return
    conn = db()
    has_users = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name='users'"
    ).fetchone()
    if not has_users:
        init()
        seed_demo_data()
        return
    if conn.execute('SELECT COUNT(*) FROM users').fetchone()[0] == 0:
        seed_demo_data()


@app.cli.command('init-db')
def init_command():
    init()
    print('Database initialized with Court 1 & Court 2 (5:00 PM - 8:00 PM).')


@app.cli.command('seed-demo')
def seed_command():
    init()
    seed_demo_data()
    print('Demo accounts seeded (24B95A7200 / phone 9876543210, ADMIN01 / Admin@2026).')


def fail(message, status=400, **extra):
    payload = {'error': message}
    payload.update(extra)
    return jsonify(payload), status


def normalize_id(raw):
    return str(raw or '').strip().upper()


def normalize_phone(raw):
    digits = re.sub(r'\D', '', str(raw or ''))
    if len(digits) == 12 and digits.startswith('91'):
        digits = digits[2:]
    return digits


def mask_phone(phone):
    if len(phone) >= 4:
        return f'+91 {"•" * 6}{phone[-4:]}'
    return 'Linked Mobile'


def parse_booking_day(raw_day):
    try:
        parsed = date.fromisoformat(str(raw_day or ''))
    except ValueError:
        return None, 'Invalid date format (expected YYYY-MM-DD)'
    today = date.today()
    if parsed < today:
        return None, 'Cannot select a past date'
    if parsed > today + timedelta(days=MAX_ADVANCE_DAYS):
        return None, f'Bookings open up to {MAX_ADVANCE_DAYS} days in advance'
    return parsed, None


def format_time_12h(hhmm):
    return datetime.strptime(hhmm, '%H:%M').strftime('%I:%M %p').lstrip('0')


def to_minutes(hhmm):
    h, m = map(int, hhmm.split(':'))
    return h * 60 + m


def fetch_booking_record(conn, bid):
    row = conn.execute(
        '''
        SELECT b.*, c.id AS court_id, c.name AS court, c.surface AS surface,
               s.start, s.end,
               (SELECT group_concat(m.user_id, ',')
                FROM members m WHERE m.booking_id = b.id) AS players
        FROM bookings b
        JOIN slots s ON s.id = b.slot_id
        JOIN courts c ON c.id = s.court_id
        WHERE b.id = ?
        ''',
        (bid,),
    ).fetchone()
    if not row:
        return None
    item = dict(row)
    item['start_label'] = format_time_12h(item['start'])
    item['end_label'] = format_time_12h(item['end'])
    return item


@app.before_request
def guard():
    ensure_initialized()
    if request.path.startswith('/api/') and request.method != 'GET':
        if not session.get('csrf') or request.headers.get('X-CSRF-Token') != session.get('csrf'):
            return fail('Invalid CSRF token', 403)
    public_paths = {
        '/api/register',
        '/api/login',
        '/api/logout',
        '/api/session',
        '/api/overview',
        '/api/otp/send',
        '/api/otp/verify',
    }
    if request.path.startswith('/api/') and request.path not in public_paths and not session.get('uid'):
        return fail('Please verify your register number with OTP first', 401)


@app.get('/')
def home():
    return render_template('index.html')


@app.get('/api/session')
def state():
    session.setdefault('csrf', secrets.token_hex(24))
    return jsonify(
        csrf=session['csrf'],
        uid=session.get('uid'),
        name=session.get('name'),
        phone=session.get('phone'),
        role=session.get('role'),
    )


@app.post('/api/register')
def register():
    p = request.get_json() or {}
    sid = normalize_id(p.get('id'))
    name = str(p.get('name', '')).strip()
    phone = normalize_phone(p.get('phone'))
    raw_pw = p.get('password')

    if not REGISTER_ID_RE.match(sid):
        return fail('Register number must be 4–20 alphanumeric characters (e.g. 24B95A7200)')
    if len(name) < 2 or len(name) > 100:
        return fail('Enter student full name (2–100 characters)')
    if not PHONE_RE.match(phone):
        return fail('Enter a valid 10-digit mobile number for OTP verification')

    if raw_pw is not None and str(raw_pw) != '':
        pw = str(raw_pw)
        if len(pw) < 8:
            return fail('Password must be at least 8 characters')
    else:
        pw = secrets.token_urlsafe(18)

    try:
        db().execute(
            'INSERT INTO users(id, name, phone, password, role) VALUES (?, ?, ?, ?, ?)',
            (sid, name, phone, generate_password_hash(pw), 'student'),
        )
        db().commit()
    except sqlite3.IntegrityError:
        return fail('Register number already registered', 409)
    return jsonify(ok=True, id=sid, masked_phone=mask_phone(phone)), 201


@app.post('/api/otp/send')
def send_otp():
    p = request.get_json() or {}
    sid = normalize_id(p.get('id'))
    day_str = str(p.get('date', '')).strip()

    if not REGISTER_ID_RE.match(sid):
        return fail('Enter a valid Register Number (e.g. 24B95A7200)')

    conn = db()
    u = conn.execute("SELECT * FROM users WHERE id=? AND role='student'", (sid,)).fetchone()
    if not u:
        return fail(
            f'Register number {sid} is not linked yet. Enter your name & mobile number below to register.',
            404,
            needs_registration=True,
        )
    if not u['phone']:
        return fail('No mobile number linked to this register number', 400)

    if day_str:
        parsed_day, day_err = parse_booking_day(day_str)
        if day_err:
            return fail(day_err)
        existing = conn.execute(
            '''
            SELECT c.name AS court, s.start, s.end
            FROM members m
            JOIN bookings b ON b.id = m.booking_id
            JOIN slots s ON s.id = b.slot_id
            JOIN courts c ON c.id = s.court_id
            WHERE m.user_id = ? AND b.day = ? AND b.status = 'active'
            LIMIT 1
            ''',
            (sid, parsed_day.isoformat()),
        ).fetchone()
        if existing:
            return fail(
                f"{sid} already booked {existing['court']} ({format_time_12h(existing['start'])}–{format_time_12h(existing['end'])}) "
                f"on {parsed_day.isoformat()}. Only 1 slot per student per day is allowed.",
                409,
            )

    otp = f'{100000 + secrets.randbelow(900000)}'
    expires_at = int(time_mod.time()) + OTP_TTL_SECONDS
    conn.execute(
        '''
        INSERT INTO otp_codes(user_id, otp_hash, expires_at, verified)
        VALUES (?, ?, ?, 0)
        ON CONFLICT(user_id) DO UPDATE SET
            otp_hash = excluded.otp_hash,
            expires_at = excluded.expires_at,
            verified = 0
        ''',
        (sid, generate_password_hash(otp), expires_at),
    )
    conn.commit()

    resp = {
        'ok': True,
        'id': sid,
        'name': u['name'],
        'masked_phone': mask_phone(u['phone']),
        'expires_in': OTP_TTL_SECONDS,
    }
    if not os.getenv('HIDE_DEMO_OTP'):
        resp['demo_otp'] = otp
    return jsonify(resp)


@app.post('/api/otp/verify')
def verify_otp():
    p = request.get_json() or {}
    sid = normalize_id(p.get('id'))
    otp = str(p.get('otp', '')).strip()

    if not REGISTER_ID_RE.match(sid) or not re.match(r'^\d{6}$', otp):
        return fail('Enter your Register Number and 6-digit OTP')

    conn = db()
    u = conn.execute("SELECT * FROM users WHERE id=? AND role='student'", (sid,)).fetchone()
    rec = conn.execute('SELECT * FROM otp_codes WHERE user_id=?', (sid,)).fetchone()
    if not u or not rec:
        return fail('Request an OTP first', 400)
    if rec['expires_at'] < int(time_mod.time()):
        return fail('OTP expired. Please request a new OTP.', 401)
    if not check_password_hash(rec['otp_hash'], otp):
        return fail('Incorrect OTP. Please try again.', 401)

    conn.execute('UPDATE otp_codes SET verified=1 WHERE user_id=?', (sid,))
    conn.commit()

    session.clear()
    session.update(
        uid=u['id'],
        name=u['name'],
        phone=mask_phone(u['phone']),
        role=u['role'],
        csrf=secrets.token_hex(24),
    )
    return state()


@app.post('/api/login')
def login():
    p = request.get_json() or {}
    sid = normalize_id(p.get('id'))
    u = db().execute('SELECT * FROM users WHERE id=?', (sid,)).fetchone()
    if not u or not check_password_hash(u['password'], str(p.get('password', ''))):
        return fail('Invalid credentials', 401)
    session.clear()
    session.update(
        uid=u['id'],
        name=u['name'],
        phone=mask_phone(u['phone']),
        role=u['role'],
        csrf=secrets.token_hex(24),
    )
    return state()


@app.post('/api/logout')
def logout():
    session.clear()
    return state()


def build_slot_snapshot(day_str, uid=None):
    """Build Court 1 & Court 2 availability snapshot for the given date."""
    conn = db()
    now_hhmm = datetime.now().strftime('%H:%M')
    is_today = day_str == date.today().isoformat()

    rows = conn.execute(
        '''
        SELECT s.*, c.name AS court, c.surface AS surface,
               b.id AS booking_id,
               EXISTS(
                   SELECT 1 FROM members m
                   WHERE m.booking_id = b.id AND m.user_id = ?
               ) AS is_mine
        FROM slots s
        JOIN courts c ON c.id = s.court_id
        LEFT JOIN bookings b ON b.slot_id = s.id AND b.day = ? AND b.status = 'active'
        WHERE c.active = 1 AND s.active = 1
        ORDER BY c.id, s.start
        ''',
        (uid or '', day_str),
    ).fetchall()

    slots_list = []
    courts_map = {}
    for r in rows:
        expired = is_today and r['start'] <= now_hhmm
        booked = r['booking_id'] is not None
        slot_obj = {
            'id': r['id'],
            'court_id': r['court_id'],
            'court': r['court'],
            'surface': r['surface'],
            'start': r['start'],
            'end': r['end'],
            'start_label': format_time_12h(r['start']),
            'end_label': format_time_12h(r['end']),
            'fee': r['fee'],
            'booked': booked,
            'expired': expired,
            'mine': bool(r['is_mine']) if uid else False,
        }
        slots_list.append(slot_obj)
        court_entry = courts_map.setdefault(
            r['court_id'],
            {
                'id': r['court_id'],
                'name': r['court'],
                'surface': r['surface'],
                'slots': [],
            },
        )
        court_entry['slots'].append(slot_obj)

    daily_booking = None
    if uid:
        existing = conn.execute(
            '''
            SELECT b.id
            FROM members m
            JOIN bookings b ON b.id = m.booking_id
            WHERE m.user_id = ? AND b.day = ? AND b.status = 'active'
            LIMIT 1
            ''',
            (uid, day_str),
        ).fetchone()
        if existing:
            daily_booking = fetch_booking_record(conn, existing['id'])

    return {
        'date': day_str,
        'slots': slots_list,
        'courts': list(courts_map.values()),
        'daily_booking': daily_booking,
    }


@app.get('/api/overview')
def overview():
    day_str = request.args.get('date', date.today().isoformat())
    try:
        date.fromisoformat(day_str)
    except ValueError:
        day_str = date.today().isoformat()
    snapshot = build_slot_snapshot(day_str, uid=session.get('uid'))
    return jsonify(snapshot)


@app.get('/api/slots')
def slots():
    day_str = request.args.get('date', date.today().isoformat())
    try:
        date.fromisoformat(day_str)
    except ValueError:
        return fail('Invalid date')
    return jsonify(build_slot_snapshot(day_str, uid=session.get('uid')))


@app.post('/api/bookings')
def book():
    p = request.get_json() or {}
    uid = session['uid']
    if session['role'] != 'student':
        return fail('Only students can reserve court slots', 403)

    parsed_day, day_err = parse_booking_day(p.get('date'))
    if day_err:
        return fail(day_err)
    day = parsed_day.isoformat()

    try:
        slot_id = int(p.get('slot_id'))
    except (ValueError, TypeError):
        return fail('Invalid slot selection')

    payment_method = str(p.get('payment_method', 'UPI')).strip() or 'UPI'
    if payment_method not in ('UPI', 'Card', 'NetBanking'):
        return fail('Invalid payment method')

    members = p.get('members', [])
    if not isinstance(members, list):
        return fail('Invalid player list')
    teammates = [normalize_id(x) for x in members if normalize_id(x)]
    ids = [uid] + teammates
    if len(ids) > 4:
        return fail('Maximum 4 players allowed per court')
    if len(set(ids)) != len(ids):
        return fail('Duplicate register numbers in player list')

    conn = db()
    try:
        conn.execute('BEGIN IMMEDIATE')
        s = conn.execute(
            '''
            SELECT s.*, c.name AS court
            FROM slots s
            JOIN courts c ON c.id = s.court_id
            WHERE s.id = ? AND s.active = 1 AND c.active = 1
            ''',
            (slot_id,),
        ).fetchone()
        if not s:
            conn.rollback()
            return fail('Selected court slot is unavailable')

        if day == date.today().isoformat() and s['start'] <= datetime.now().strftime('%H:%M'):
            conn.rollback()
            return fail('This 1-hour slot has already started or passed for today')

        court_conflict = conn.execute(
            '''
            SELECT 1 FROM bookings b
            JOIN slots t ON t.id = b.slot_id
            WHERE b.day = ? AND b.status = 'active'
              AND t.court_id = ? AND t.start < ? AND t.end > ?
            ''',
            (day, s['court_id'], s['end'], s['start']),
        ).fetchone()
        if court_conflict:
            conn.rollback()
            return fail(f"{s['court']} is already booked for {format_time_12h(s['start'])}–{format_time_12h(s['end'])}", 409)

        for member in ids:
            student = conn.execute(
                "SELECT id FROM users WHERE id=? AND role='student'",
                (member,),
            ).fetchone()
            if not student:
                conn.rollback()
                return fail(f'Unknown student register number: {member}')

            daily_conflict = conn.execute(
                '''
                SELECT b.id, c.name AS court, t.start, t.end
                FROM members m
                JOIN bookings b ON b.id = m.booking_id
                JOIN slots t ON t.id = b.slot_id
                JOIN courts c ON c.id = t.court_id
                WHERE m.user_id = ? AND b.day = ? AND b.status = 'active'
                LIMIT 1
                ''',
                (member, day),
            ).fetchone()
            if daily_conflict:
                conn.rollback()
                return fail(
                    f"{member} already has a slot on {day} ({daily_conflict['court']}, "
                    f"{format_time_12h(daily_conflict['start'])}–{format_time_12h(daily_conflict['end'])}). "
                    f"Only 1 slot per student per day is allowed.",
                    409,
                )

        pay_ref = f'SRKR-{secrets.token_hex(4).upper()}'
        bid = conn.execute(
            '''
            INSERT INTO bookings(owner, slot_id, day, amount, status, payment, payment_method, payment_ref)
            VALUES (?, ?, ?, ?, 'active', 'paid', ?, ?)
            ''',
            (uid, slot_id, day, s['fee'], payment_method, pay_ref),
        ).lastrowid
        conn.executemany('INSERT INTO members(booking_id, user_id) VALUES (?, ?)', [(bid, x) for x in ids])
        conn.commit()
        return jsonify(id=bid, booking=fetch_booking_record(conn, bid)), 201
    except sqlite3.IntegrityError:
        conn.rollback()
        return fail('Booking conflict — please refresh and select another slot', 409)


@app.get('/api/bookings')
def bookings():
    conn = db()
    sql = '''
        SELECT b.*, c.id AS court_id, c.name AS court, c.surface AS surface,
               s.start, s.end,
               (SELECT group_concat(user_id, ',') FROM members WHERE booking_id = b.id) AS players
        FROM bookings b
        JOIN slots s ON s.id = b.slot_id
        JOIN courts c ON c.id = s.court_id
    '''
    conditions = []
    args = []

    if session['role'] != 'admin':
        conditions.append('EXISTS(SELECT 1 FROM members WHERE booking_id = b.id AND user_id = ?)')
        args.append(session['uid'])
    else:
        day_filter = request.args.get('date', '').strip()
        query = request.args.get('q', '').strip().upper()
        if day_filter:
            conditions.append('b.day = ?')
            args.append(day_filter)
        if query:
            conditions.append('(UPPER(b.owner) LIKE ? OR UPPER(c.name) LIKE ?)')
            like = f'%{query}%'
            args.extend([like, like])

    if conditions:
        sql += ' WHERE ' + ' AND '.join(conditions)
    sql += ' ORDER BY b.day DESC, s.start ASC, b.id DESC'

    items = []
    for row in conn.execute(sql, tuple(args)).fetchall():
        item = dict(row)
        item['start_label'] = format_time_12h(item['start'])
        item['end_label'] = format_time_12h(item['end'])
        items.append(item)
    return jsonify(items)


@app.post('/api/bookings/<int:bid>/cancel')
def cancel(bid):
    conn = db()
    b = conn.execute(
        '''
        SELECT b.*, s.start
        FROM bookings b
        JOIN slots s ON s.id = b.slot_id
        WHERE b.id = ?
        ''',
        (bid,),
    ).fetchone()
    if not b:
        return fail('Booking not found', 404)
    if b['owner'] != session['uid'] and session['role'] != 'admin':
        return fail('Only the booking owner or admin can cancel', 403)
    if b['status'] != 'active':
        return fail('Booking is already cancelled', 400)

    today_str = date.today().isoformat()
    if session['role'] != 'admin':
        if b['day'] < today_str or (b['day'] == today_str and b['start'] <= datetime.now().strftime('%H:%M')):
            return fail('Cannot cancel a slot that has already started', 400)

    conn.execute(
        '''
        UPDATE bookings
        SET status = 'cancelled',
            payment = CASE WHEN payment = 'paid' THEN 'refund_due' ELSE payment END
        WHERE id = ? AND status = 'active'
        ''',
        (bid,),
    )
    conn.commit()
    return jsonify(ok=True, booking=fetch_booking_record(conn, bid))


@app.post('/api/bookings/<int:bid>/payment')
def payment(bid):
    if session['role'] != 'admin':
        return fail('Admin access required', 403)
    status = (request.get_json() or {}).get('status')
    conn = db()
    b = conn.execute('SELECT * FROM bookings WHERE id=?', (bid,)).fetchone()
    if not b:
        return fail('Booking not found', 404)
    valid = (b['status'] == 'active' and status in ('paid', 'pending')) or (
        b['payment'] == 'refund_due' and status == 'refunded'
    )
    if not valid:
        return fail('Invalid payment status transition')
    conn.execute('UPDATE bookings SET payment=? WHERE id=?', (status, bid))
    conn.commit()
    return jsonify(ok=True)


@app.post('/api/slots')
def add_slot():
    if session['role'] != 'admin':
        return fail('Admin access required', 403)
    p = request.get_json() or {}
    try:
        start = time.fromisoformat(p['start']).strftime('%H:%M')
        end = time.fromisoformat(p['end']).strftime('%H:%M')
        fee = int(p['fee'])
        cid = int(p['court_id'])
    except (KeyError, ValueError, TypeError):
        return fail('Invalid slot parameters')

    if to_minutes(end) - to_minutes(start) != SLOT_DURATION_MINUTES:
        return fail('Each slot must be exactly 1 hour (60 minutes)')
    if start < ARENA_OPEN or end > ARENA_CLOSE:
        return fail('Slots must be within 5:00 PM – 8:00 PM')
    if fee < 0:
        return fail('Fee cannot be negative')

    conn = db()
    if not conn.execute('SELECT 1 FROM courts WHERE id=?', (cid,)).fetchone():
        return fail('Court not found', 404)
    if conn.execute('SELECT 1 FROM slots WHERE court_id=? AND start<? AND end>?', (cid, end, start)).fetchone():
        return fail('Overlapping slot exists on this court', 409)

    sid = conn.execute(
        'INSERT INTO slots(court_id, start, end, fee) VALUES (?, ?, ?, ?)',
        (cid, start, end, fee),
    ).lastrowid
    conn.commit()
    return jsonify(ok=True, id=sid), 201


if __name__ == '__main__':
    app.run(debug=True)
