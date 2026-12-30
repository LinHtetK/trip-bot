"""uvicorn app.main:app  (webhook if WEBHOOK_URL is set, otherwise long polling)."""
import asyncio
import hmac
import logging
from contextlib import asynccontextmanager
from pathlib import Path

import asyncpg
from aiogram import Bot, Dispatcher
from aiogram.types import Update
from fastapi import FastAPI, Header, HTTPException, Request

from .bot import build_router
from .config import Settings
from .llm import LLM
from .service import Service

logging.basicConfig(level=logging.INFO)
settings = Settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    for name in ("bot_token", "database_url", "anthropic_api_key", "allowed_ids"):
        if not getattr(settings, name):
            raise RuntimeError(f"Missing setting: {name.upper().replace('ALLOWED_IDS', 'ALLOWED_USER_IDS')}")
    if settings.webhook_url and not settings.webhook_secret:
        raise RuntimeError("WEBHOOK_SECRET is required with WEBHOOK_URL")
    pool = await asyncpg.create_pool(settings.database_url)
    await pool.execute((Path(__file__).parent.parent / "sql" / "schema.sql").read_text())
    bot, dp, llm = Bot(settings.bot_token), Dispatcher(), LLM(settings)
    dp.include_router(build_router(Service(pool, llm, settings)))
    app.state.bot, app.state.dp = bot, dp
    polling = None
    if settings.webhook_url:
        await bot.set_webhook(settings.webhook_url.rstrip("/") + "/telegram",
                              secret_token=settings.webhook_secret)
    else:
        await bot.delete_webhook()
        polling = asyncio.create_task(dp.start_polling(bot, handle_signals=False))
    try:
        yield
    finally:
        if polling:
            await dp.stop_polling()
            await polling
        await llm.http.aclose()
        await bot.session.close()
        await pool.close()


app = FastAPI(lifespan=lifespan)


@app.get("/health")
async def health():
    return {"ok": True}


@app.post("/telegram")
async def telegram(request: Request, x_telegram_bot_api_secret_token: str = Header("")):
    if not settings.webhook_url or not hmac.compare_digest(
            x_telegram_bot_api_secret_token.encode(), settings.webhook_secret.encode()):
        raise HTTPException(403)
    bot, dp = request.app.state.bot, request.app.state.dp
    await dp.feed_update(bot, Update.model_validate(await request.json(), context={"bot": bot}))
    return {"ok": True}
