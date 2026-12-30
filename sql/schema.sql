CREATE TABLE IF NOT EXISTS users (
    id             BIGINT PRIMARY KEY,               -- Telegram user id
    lang           TEXT NOT NULL DEFAULT 'mm' CHECK (lang IN ('mm','en')),
    active_trip_id BIGINT,
    created_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS trips (
    id         BIGSERIAL PRIMARY KEY,
    user_id    BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    name       TEXT NOT NULL CHECK (length(name) BETWEEN 1 AND 80),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (id, user_id)
);

-- a user can only activate their own trip
DO $$ BEGIN
    ALTER TABLE users ADD CONSTRAINT users_active_trip_fk
        FOREIGN KEY (active_trip_id, id) REFERENCES trips (id, user_id);
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

CREATE TABLE IF NOT EXISTS entries (
    id         BIGSERIAL PRIMARY KEY,
    trip_id    BIGINT NOT NULL REFERENCES trips(id) ON DELETE CASCADE,
    category   TEXT NOT NULL CHECK (category IN
        ('fuel','toll_gate','checkpoint_fee','vehicle_maint','stock_purchase','revenue','other')),
    amount_mmk BIGINT NOT NULL CHECK (amount_mmk > 0 AND amount_mmk <= 100000000000),
    note       TEXT NOT NULL,
    confidence REAL NOT NULL CHECK (confidence BETWEEN 0 AND 1),
    status     TEXT NOT NULL CHECK (status IN ('confirmed','pending','deleted')),
    raw_text   TEXT NOT NULL,
    chat_id    BIGINT NOT NULL,
    message_id BIGINT NOT NULL,
    line_no    INT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (chat_id, message_id, line_no)            -- Telegram redelivery safe
);
CREATE INDEX IF NOT EXISTS entries_trip_idx ON entries (trip_id, status);
