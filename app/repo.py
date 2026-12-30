"""All SQL lives here. `db` is an asyncpg pool (or anything with fetch/fetchrow/execute)."""
from datetime import date

ENSURE_USER = """INSERT INTO users (id) VALUES ($1)
ON CONFLICT (id) DO UPDATE SET id = EXCLUDED.id RETURNING id, lang, active_trip_id"""
SET_LANG = "UPDATE users SET lang = $2 WHERE id = $1"
NEW_TRIP = "INSERT INTO trips (user_id, name) VALUES ($1, $2) RETURNING id, name"
ACTIVATE = """UPDATE users SET active_trip_id = $2 WHERE id = $1
AND EXISTS (SELECT 1 FROM trips WHERE id = $2 AND user_id = $1) RETURNING active_trip_id"""
LIST_TRIPS = "SELECT id, name FROM trips WHERE user_id = $1 ORDER BY id DESC LIMIT 20"
GET_TRIP = "SELECT id, name FROM trips WHERE user_id = $1 AND id = $2"
FIND_TRIP = """SELECT id, name FROM trips WHERE user_id = $1
AND strpos(lower(name), lower($2)) > 0 ORDER BY id DESC LIMIT 1"""
INSERT_ENTRY = """INSERT INTO entries (trip_id, category, amount_mmk, note, confidence, status,
raw_text, chat_id, message_id, line_no) VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10)
ON CONFLICT (chat_id, message_id, line_no) DO NOTHING RETURNING id"""
CONFIRM = """UPDATE entries e SET status = 'confirmed' FROM trips t
WHERE e.id = $2 AND t.id = e.trip_id AND t.user_id = $1 AND e.status = 'pending' RETURNING e.id"""
CANCEL = """UPDATE entries e SET status = 'deleted' FROM trips t
WHERE e.id = $2 AND t.id = e.trip_id AND t.user_id = $1 AND e.status = 'pending' RETURNING e.id"""
UNDO = """UPDATE entries SET status = 'deleted' WHERE id = (
  SELECT e.id FROM entries e JOIN trips t ON t.id = e.trip_id
  WHERE t.user_id = $1 AND t.id = $2 AND e.status = 'confirmed' ORDER BY e.id DESC LIMIT 1)
RETURNING category, amount_mmk, note"""

# $1 user, $2 trip or NULL (= all), $3 local date or NULL, $4 time zone, $5 'a,b' categories or ''
_WHERE = """FROM entries e JOIN trips t ON t.id = e.trip_id
WHERE t.user_id = $1 AND e.status = 'confirmed'
  AND ($2::bigint IS NULL OR t.id = $2::bigint)
  AND ($3::date IS NULL OR (e.created_at AT TIME ZONE $4::text)::date = $3::date)
  AND ($5::text = '' OR e.category = ANY(string_to_array($5::text, ',')))"""
TOTALS = f"""SELECT
  COALESCE(SUM(e.amount_mmk) FILTER (WHERE e.category = 'revenue'), 0)::bigint AS revenue,
  COALESCE(SUM(e.amount_mmk) FILTER (WHERE e.category <> 'revenue'), 0)::bigint AS expense,
  COALESCE(SUM(CASE WHEN e.category = 'revenue' THEN e.amount_mmk ELSE -e.amount_mmk END), 0)::bigint AS net,
  COUNT(*)::int AS n {_WHERE}"""
BY_CATEGORY = f"""SELECT e.category, SUM(e.amount_mmk)::bigint AS total, COUNT(*)::int AS n {_WHERE}
GROUP BY e.category ORDER BY total DESC"""
ENTRIES = f"""SELECT e.category, e.amount_mmk, e.note,
  to_char(e.created_at AT TIME ZONE $4::text, 'MM-DD HH24:MI') AS at {_WHERE} ORDER BY e.id"""
PENDING_COUNT = """SELECT COUNT(*)::int AS n FROM entries e JOIN trips t ON t.id = e.trip_id
WHERE t.user_id = $1 AND e.status = 'pending' AND ($2::bigint IS NULL OR t.id = $2::bigint)"""


async def report(db, user_id: int, trip_id: int | None, tz: str,
                 day: date | None = None, categories: tuple[str, ...] = ()) -> dict:
    args = (user_id, trip_id, day, tz, ",".join(categories))
    return {
        "totals": dict(await db.fetchrow(TOTALS, *args)),
        "by_category": [dict(r) for r in await db.fetch(BY_CATEGORY, *args)],
        "entries": [dict(r) for r in await db.fetch(ENTRIES, *args)],
        "pending": (await db.fetchrow(PENDING_COUNT, user_id, trip_id))["n"],
    }
