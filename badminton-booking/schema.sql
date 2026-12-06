CREATE TABLE IF NOT EXISTS users (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    phone TEXT NOT NULL DEFAULT '',
    password TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('student', 'admin')),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS courts (
    id INTEGER PRIMARY KEY,
    name TEXT UNIQUE NOT NULL,
    surface TEXT NOT NULL DEFAULT 'BWF Synthetic Indoor',
    active INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS slots (
    id INTEGER PRIMARY KEY,
    court_id INTEGER NOT NULL REFERENCES courts(id),
    start TEXT NOT NULL,
    end TEXT NOT NULL,
    fee INTEGER NOT NULL CHECK (fee >= 0),
    active INTEGER NOT NULL DEFAULT 1,
    UNIQUE (court_id, start, end)
);

CREATE TABLE IF NOT EXISTS bookings (
    id INTEGER PRIMARY KEY,
    owner TEXT NOT NULL REFERENCES users(id),
    slot_id INTEGER NOT NULL REFERENCES slots(id),
    day TEXT NOT NULL,
    amount INTEGER NOT NULL,
    status TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'cancelled')),
    payment TEXT NOT NULL DEFAULT 'paid' CHECK (payment IN ('pending', 'paid', 'refund_due', 'refunded')),
    payment_method TEXT NOT NULL DEFAULT 'UPI',
    payment_ref TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE UNIQUE INDEX IF NOT EXISTS unique_booking
    ON bookings(slot_id, day)
    WHERE status = 'active';

CREATE TABLE IF NOT EXISTS members (
    booking_id INTEGER NOT NULL REFERENCES bookings(id),
    user_id TEXT NOT NULL REFERENCES users(id),
    PRIMARY KEY (booking_id, user_id)
);

CREATE TABLE IF NOT EXISTS otp_codes (
    user_id TEXT PRIMARY KEY REFERENCES users(id),
    otp_hash TEXT NOT NULL,
    expires_at INTEGER NOT NULL,
    verified INTEGER NOT NULL DEFAULT 0
);

INSERT OR IGNORE INTO courts (id, name, surface, active) VALUES
    (1, 'Court 1', 'Indoor Synthetic Court', 1),
    (2, 'Court 2', 'Indoor Synthetic Court', 1);

INSERT OR IGNORE INTO slots (court_id, start, end, fee, active) VALUES
    (1, '17:00', '18:00', 40, 1),
    (1, '18:00', '19:00', 40, 1),
    (1, '19:00', '20:00', 40, 1),
    (2, '17:00', '18:00', 40, 1),
    (2, '18:00', '19:00', 40, 1),
    (2, '19:00', '20:00', 40, 1);
