"""Runs the real SQL on PostgreSQL through psql (set TEST_DSN to a THROWAWAY database: tables are truncated). The LLM is faked."""
import asyncio
import csv
import io
import os
import re
import subprocess

import pytest

from app.config import Settings
from app.money import amounts_in, resolve
from app.schemas import ParsedEntry, ParseResult
from app.service import Service

DSN = os.getenv("TEST_DSN")


class PsqlDB:
    """Stand-in for asyncpg: PREPARE/EXECUTE, so $n queries run unchanged."""

    def _run(self, sql, args):
        def lit(a):
            return "NULL" if a is None else "'" + str(a).replace("'", "''") + "'"
        call = "EXECUTE s" + (f"({','.join(map(lit, args))})" if args else "")
        out = subprocess.run(
            ["psql", DSN, "-X", "-q", "--csv", "-P", "null=\\N", "-v", "ON_ERROR_STOP=1"],
            input=f"PREPARE s AS {sql};\n{call};\n", capture_output=True, text=True, check=True).stdout
        def val(v):
            return None if v == "\\N" else int(v) if re.fullmatch(r"-?\d+", v) else v
        return [{k: val(v) for k, v in r.items()} for r in csv.DictReader(io.StringIO(out))]

    async def fetch(self, sql, *a):
        return self._run(sql, a)

    async def fetchrow(self, sql, *a):
        return (self._run(sql, a) or [None])[0]

    execute = fetch


class FakeLLM:
    result: ParseResult

    async def parse(self, text):
        return self.result


def entry(cat, amount, conf=0.95, **kw):
    return {"category": cat, "amount_mmk": amount, "note": cat, "confidence": conf, **kw}


@pytest.mark.parametrize("text,value", [
    ("95 RON oil - 150,000ks", 150000), ("1st checking gate - 100,000ks", 100000),
    ("ဓာတ်ဆီ ၁၅၀,၀၀၀ ကျပ်", 150000), ("ရောင်းရငွေ သိန်း ၅၀", 5000000),
    ("၁.၅ သိန်း", 150000), ("1 သိန်း 5 သောင်း", 150000), ("toll 500ks", 500), ("tyre 150k", 150000)])
def test_amounts(text, value):
    assert value in amounts_in(text)


def test_non_amounts_and_multiplication():
    assert amounts_in("95 RON oil - 150,000ks") == {150000}
    e = ParsedEntry(**entry("stock_purchase", None, quantity=20, unit_price_mmk=5000))
    assert resolve(e, "rice 20 bags x 5000ks") == (100000, True)


@pytest.mark.skipif(not DSN, reason="TEST_DSN not set")
def test_flow():
    async def go():
        llm, db = FakeLLM(), PsqlDB()
        s = Service(db, llm, Settings())
        uid = 111

        async def say(mid, text, **result):
            llm.result = ParseResult.model_validate(result)
            return await s.free_text(uid, uid, mid, text)

        subprocess.run(["psql", DSN, "-q", "-c", "TRUNCATE users, trips, entries RESTART IDENTITY CASCADE"], check=True)
        await s.set_lang(uid, "en")
        await s.set_lang(222, "en")
        assert "No active trip" in (await say(1, "oil 5000ks", intent="log", entries=[entry("fuel", 5000)]))[0].text
        await s.new_trip(uid, "Hpa-An cargo")
        await say(2, "95 RON oil - 150,000ks", intent="log", entries=[entry("fuel", 150000)])
        await say(2, "95 RON oil - 150,000ks", intent="log", entries=[entry("fuel", 150000)])  # redelivery
        await say(3, "1st checking gate - 100,000ks", intent="log", entries=[entry("checkpoint_fee", 100000)])
        await say(4, "sold goods 900,000ks", intent="log", entries=[entry("revenue", 900000)])
        # an LLM-invented total is not in the text, so it must wait for confirmation
        r = await say(5, "toll 2,000 and 3,000", intent="log", entries=[entry("toll_gate", 5000)])
        assert r[0].confirm_id
        summary = await s.summary(uid)
        assert "Net profit: 650,000 MMK" in summary and "1 unconfirmed" in summary
        assert "Already" in await s.decide(222, r[0].confirm_id, True)   # another user
        assert "Confirmed" in await s.decide(uid, r[0].confirm_id, True)
        assert "Net profit: 645,000 MMK" in await s.summary(uid)

        q = {"metric": "total_expense", "categories": ["fuel"], "period": "today"}
        a = (await say(6, "fuel cost today?", intent="question", query=q))[0].text
        assert "Expenses: 150,000 MMK" in a and "Revenue" not in a
        a = (await say(7, "profit?", intent="question",
                       query={"metric": "net_profit", "scope": "named_trip", "trip_name": "hpa"}))[0].text
        assert "645,000" in a
        assert "5,000" in await s.undo(uid)
        await s.new_trip(222, "other")
        assert "Trip not found" in await s.switch(222, 1)
        assert "No entries" in await s.summary(222)
        await s.set_lang(uid, "mm")
        assert "အသားတင်အမြတ်: 650,000 ကျပ်" in await s.summary(uid)

    asyncio.run(go())
