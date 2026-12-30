"""Bot behaviour with no Telegram dependency, so it can be tested directly."""
from dataclasses import dataclass
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from . import repo
from .config import Settings
from .i18n import cat, money, t
from .llm import LLMError
from .money import resolve


@dataclass
class Reply:
    text: str
    confirm_id: int | None = None   # show Confirm / Cancel buttons


def render(rep: dict, title: str, lang: str, metric: str = "summary", filtered: bool = False) -> str:
    x, lines = rep["totals"], [f"📍 {title}"]
    if not x["n"]:
        lines.append(t("empty", lang))
    else:
        if metric in ("summary", "list_entries") or filtered:
            if metric == "list_entries":
                rows = rep["entries"][-30:]
                lines += [f"• {r['at']} {cat(r['category'], lang)} - {money(r['amount_mmk'], lang)}" for r in rows]
            else:
                lines += [f"• {cat(r['category'], lang)}: {money(r['total'], lang)} ({r['n']})"
                          for r in rep["by_category"]]
        if metric in ("summary", "total_revenue") or (filtered and x["revenue"]):
            lines.append(f"{t('revenue', lang)}: {money(x['revenue'], lang)}")
        if metric in ("summary", "total_expense") or (filtered and x["expense"]):
            lines.append(f"{t('expense', lang)}: {money(x['expense'], lang)}")
        if metric in ("summary", "net_profit") and not filtered:
            key = "net" if x["net"] >= 0 else "loss"
            lines.append(f"💰 {t(key, lang)}: {money(abs(x['net']), lang)}")
    if rep["pending"]:
        lines.append(t("pending", lang, n=rep["pending"]))
    return "\n".join(lines)


class Service:
    def __init__(self, db, llm, settings: Settings):
        self.db, self.llm, self.s = db, llm, settings

    async def user(self, user_id: int) -> dict:
        return dict(await self.db.fetchrow(repo.ENSURE_USER, user_id))

    async def active_trip(self, u: dict) -> dict | None:
        if not u["active_trip_id"]:
            return None
        return dict(await self.db.fetchrow(repo.GET_TRIP, u["id"], u["active_trip_id"]))

    async def new_trip(self, user_id: int, name: str) -> str:
        u = await self.user(user_id)
        name = name.strip()
        if not 0 < len(name) <= 80:
            return t("need_name", u["lang"])
        trip = await self.db.fetchrow(repo.NEW_TRIP, user_id, name)
        await self.db.fetchrow(repo.ACTIVATE, user_id, trip["id"])
        return t("trip_new", u["lang"], name=name)

    async def switch(self, user_id: int, trip_id: int) -> str:
        u = await self.user(user_id)
        if not await self.db.fetchrow(repo.ACTIVATE, user_id, trip_id):
            return t("no_match", u["lang"])
        trip = await self.db.fetchrow(repo.GET_TRIP, user_id, trip_id)
        return t("trip_on", u["lang"], name=trip["name"])

    async def set_lang(self, user_id: int, lang: str) -> str:
        u = await self.user(user_id)
        lang = lang.strip().lower()
        if lang not in ("mm", "en"):
            return "/lang mm | en"
        await self.db.execute(repo.SET_LANG, u["id"], lang)
        return t("lang_ok", lang)

    async def summary(self, user_id: int) -> str:
        u = await self.user(user_id)
        trip = await self.active_trip(u)
        if not trip:
            return t("no_trip", u["lang"])
        rep = await repo.report(self.db, user_id, trip["id"], self.s.tz)
        return render(rep, trip["name"], u["lang"])

    async def undo(self, user_id: int) -> str:
        u = await self.user(user_id)
        row = u["active_trip_id"] and await self.db.fetchrow(repo.UNDO, user_id, u["active_trip_id"])
        if not row:
            return t("empty", u["lang"])
        return t("undone", u["lang"], line=f"{cat(row['category'], u['lang'])} {money(row['amount_mmk'], u['lang'])}")

    async def decide(self, user_id: int, entry_id: int, ok: bool) -> str:
        u = await self.user(user_id)
        row = await self.db.fetchrow(repo.CONFIRM if ok else repo.CANCEL, user_id, entry_id)
        return t(("confirmed" if ok else "cancelled") if row else "gone", u["lang"])

    async def free_text(self, user_id: int, chat_id: int, message_id: int, text: str) -> list[Reply]:
        u = await self.user(user_id)
        lang = u["lang"]
        if len(text) > 2000:
            return [Reply(t("unknown", lang))]
        try:
            parsed = await self.llm.parse(text)
        except LLMError:
            return [Reply(t("llm_down", lang))]
        if parsed.intent == "question" and parsed.query:
            return [Reply(await self.answer(u, parsed.query))]
        if parsed.intent != "log" or not parsed.entries:
            return [Reply(t("unknown", lang))]
        trip = await self.active_trip(u)
        if not trip:
            return [Reply(t("no_trip", lang))]
        saved, replies = [], []
        for i, e in enumerate(parsed.entries):
            amount, grounded = resolve(e, text)
            if amount is None or not 0 < amount <= 100_000_000_000:
                replies.append(Reply(t("no_amount", lang, note=e.note)))
                continue
            sure = grounded and e.confidence >= self.s.min_confidence
            row = await self.db.fetchrow(
                repo.INSERT_ENTRY, trip["id"], e.category.value, amount, e.note, e.confidence,
                "confirmed" if sure else "pending", text, chat_id, message_id, i)
            if not row:
                continue   # duplicate delivery
            line = f"{cat(e.category.value, lang)}: {money(amount, lang)} - {e.note}"
            if sure:
                saved.append(line)
            else:
                replies.append(Reply(f"{t('check', lang)}\n{line}", confirm_id=row["id"]))
        if saved:
            replies.insert(0, Reply(f"{t('saved', lang)} ({trip['name']})\n" + "\n".join(saved)))
        return replies

    async def answer(self, u: dict, q) -> str:
        lang, uid = u["lang"], u["id"]
        if q.scope == "all_trips":
            trip_id, title = None, t("all_trips", lang)
        else:
            if q.scope == "named_trip" and q.trip_name:
                trip = await self.db.fetchrow(repo.FIND_TRIP, uid, q.trip_name)
                if not trip:
                    return t("no_match", lang)
            else:
                trip = await self.active_trip(u)
                if not trip:
                    return t("no_trip", lang)
            trip_id, title = trip["id"], trip["name"]
        day = None
        if q.period != "all":
            day = datetime.now(ZoneInfo(self.s.tz)).date() - timedelta(days=q.period == "yesterday")
            title += f" · {t(q.period, lang)}"
        cats = tuple(c.value for c in q.categories)
        rep = await repo.report(self.db, uid, trip_id, self.s.tz, day, cats)
        return render(rep, title, lang, q.metric, filtered=bool(cats))
