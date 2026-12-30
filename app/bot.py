import logging

from aiogram import Bot, F, Router
from aiogram.filters import Command, CommandObject, CommandStart
from aiogram.types import (BufferedInputFile, CallbackQuery, InlineKeyboardButton,
                           InlineKeyboardMarkup, Message)

from . import repo
from .export import build_html, render_file
from .i18n import t
from .service import Service

log = logging.getLogger(__name__)


def keyboard(*rows) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=text, callback_data=data) for text, data in row] for row in rows])


def build_router(svc: Service) -> Router:
    router = Router()
    allowed = svc.s.allowed_ids
    router.message.filter(F.chat.type == "private", F.from_user.id.in_(allowed))
    router.callback_query.filter(F.from_user.id.in_(allowed))

    @router.message(CommandStart())
    @router.message(Command("help"))
    async def help_(m: Message):
        await m.answer(t("help", (await svc.user(m.from_user.id))["lang"]))

    @router.message(Command("new_trip"))
    async def new_trip(m: Message, command: CommandObject):
        await m.answer(await svc.new_trip(m.from_user.id, command.args or ""))

    @router.message(Command("switch_trip"))
    async def switch_trip(m: Message):
        u = await svc.user(m.from_user.id)
        trips = await svc.db.fetch(repo.LIST_TRIPS, m.from_user.id)
        if not trips:
            return await m.answer(t("no_trip", u["lang"]))
        rows = [[(("✓ " if r["id"] == u["active_trip_id"] else "") + r["name"], f"trip:{r['id']}")]
                for r in trips]
        await m.answer(t("pick", u["lang"]), reply_markup=keyboard(*rows))

    @router.message(Command("lang"))
    async def lang(m: Message, command: CommandObject):
        await m.answer(await svc.set_lang(m.from_user.id, command.args or ""))

    @router.message(Command("summary"))
    async def summary(m: Message):
        await m.answer(await svc.summary(m.from_user.id))

    @router.message(Command("undo"))
    async def undo(m: Message):
        await m.answer(await svc.undo(m.from_user.id))

    @router.message(Command("export"))
    async def export(m: Message, command: CommandObject, bot: Bot):
        u = await svc.user(m.from_user.id)
        fmt = (command.args or "pdf").strip().lower()
        if fmt not in ("pdf", "jpg"):
            return await m.answer(t("need_fmt", u["lang"]))
        trip = await svc.active_trip(u)
        if not trip:
            return await m.answer(t("no_trip", u["lang"]))
        rep = await repo.report(svc.db, u["id"], trip["id"], svc.s.tz)
        await bot.send_chat_action(m.chat.id, "upload_document")
        data = await render_file(build_html(trip["name"], rep, u["lang"], svc.s.font_dir), fmt)
        # sent as a document so Telegram does not recompress or crop a long JPG
        await m.answer_document(BufferedInputFile(data, f"trip-{trip['id']}.{fmt}"))

    @router.message(F.text.startswith("/"))
    async def unknown_command(m: Message):
        await m.answer(t("unknown", (await svc.user(m.from_user.id))["lang"]))

    @router.message(F.text)
    async def free_text(m: Message):
        lang_ = (await svc.user(m.from_user.id))["lang"]
        for r in await svc.free_text(m.from_user.id, m.chat.id, m.message_id, m.text):
            kb = None
            if r.confirm_id:
                kb = keyboard([(t("yes", lang_), f"ok:{r.confirm_id}"), (t("no", lang_), f"no:{r.confirm_id}")])
            await m.answer(r.text, reply_markup=kb)

    @router.callback_query(F.data.regexp(r"^(trip|ok|no):\d+$"))
    async def callback(c: CallbackQuery):
        action, ident = c.data.split(":")
        if action == "trip":
            text = await svc.switch(c.from_user.id, int(ident))
        else:
            text = await svc.decide(c.from_user.id, int(ident), action == "ok")
        await c.answer()
        if isinstance(c.message, Message):
            original = c.message.text if action != "trip" else ""
            await c.message.edit_text(f"{text}\n{original.partition(chr(10))[2]}".strip())

    @router.errors()
    async def on_error(event):
        log.exception("handler failed", exc_info=event.exception)
        msg = event.update.message
        if msg:
            await msg.answer("⚠️ Error. Please try again. / အမှားဖြစ်ပါသည်၊ ထပ်ကြိုးစားပါ။")

    return router
