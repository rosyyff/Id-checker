import os
import re
import html
import logging

from telegram import (
    Update,
    ReplyKeyboardMarkup,
    KeyboardButton,
    KeyboardButtonRequestUsers,
    KeyboardButtonRequestChat,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
)
from telegram.constants import ParseMode
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    ContextTypes,
    filters,
)

logging.basicConfig(level=logging.INFO)

TOKEN = os.environ.get("BOT_TOKEN", "PASTE_YOUR_BOT_TOKEN")

MENU = ReplyKeyboardMarkup(
    [
        [
            KeyboardButton("👤 User", request_users=KeyboardButtonRequestUsers(1)),
            KeyboardButton("🤖 Bot", request_users=KeyboardButtonRequestUsers(2, user_is_bot=True)),
        ],
        [
            KeyboardButton("👥 Group", request_chat=KeyboardButtonRequestChat(3, chat_is_channel=False)),
            KeyboardButton("📢 Channel", request_chat=KeyboardButtonRequestChat(4, chat_is_channel=True)),
        ],
        [KeyboardButton("🪪 My ID")],
    ],
    resize_keyboard=True,
    input_field_placeholder="ID, @username ya forwarded msg bhejo",
)

LINE = "━━━━━━━━━━━━━━━"


def e(text) -> str:
    return html.escape(str(text or ""))


def user_card(uid: int, name: str = "", username: str = "", bio: str = ""):
    shown = e(name) or "User"
    text = f"👤 <b>USER INFO</b>\n{LINE}\n"
    text += f"✨ <b>Name:</b> <a href=\"tg://user?id={uid}\">{shown}</a>\n"
    text += f"🆔 <b>ID:</b> <code>{uid}</code>\n"
    if username:
        text += f"🔗 <b>Username:</b> @{e(username)}\n"
    if bio:
        text += f"📝 <b>Bio:</b> {e(bio)}\n"
    text += f"{LINE}\n👆 Naam pe tap karke profile kholo"
    rows = [[InlineKeyboardButton("👤 Open Profile", url=f"tg://user?id={uid}")]]
    if username:
        rows.append([InlineKeyboardButton("🌐 Open via Username", url=f"https://t.me/{username}")])
    return text, InlineKeyboardMarkup(rows)


def chat_card(cid: int, title: str = "", username: str = "", kind: str = "chat", link: str = ""):
    icons = {"channel": "📢", "supergroup": "👥", "group": "👥"}
    icon = icons.get(kind, "💬")
    text = f"{icon} <b>{kind.upper()} INFO</b>\n{LINE}\n"
    text += f"✨ <b>Title:</b> {e(title) or 'Unknown'}\n"
    text += f"🆔 <b>ID:</b> <code>{cid}</code>\n"
    if username:
        text += f"🔗 <b>Username:</b> @{e(username)}\n"
    text += f"{LINE}\n"
    rows = []
    if username:
        link = f"https://t.me/{username}"
    if link:
        rows.append([InlineKeyboardButton(f"{icon} Open {kind.title()}", url=link)])
    else:
        text += "🔒 Private hai, link nahi mil sakta (bot admin ho to invite link ban sakta hai)"
    return text, InlineKeyboardMarkup(rows) if rows else None


async def send_user(update: Update, context: ContextTypes.DEFAULT_TYPE, uid: int):
    name = username = bio = ""
    try:
        c = await context.bot.get_chat(uid)
        name = c.full_name or c.title or ""
        username = c.username or ""
        bio = c.bio or ""
    except Exception:
        pass
    text, kb = user_card(uid, name, username, bio)
    await update.message.reply_html(text, reply_markup=kb, disable_web_page_preview=True)


async def send_chat(update: Update, context: ContextTypes.DEFAULT_TYPE, cid: int):
    title = username = link = ""
    kind = "chat"
    try:
        c = await context.bot.get_chat(cid)
        title, username, kind = c.title or "", c.username or "", c.type
        if not username:
            try:
                link = await context.bot.export_chat_invite_link(cid)
            except Exception:
                link = c.invite_link or ""
    except Exception:
        pass
    text, kb = chat_card(cid, title, username, kind, link)
    await update.message.reply_html(text, reply_markup=kb, disable_web_page_preview=True)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    u = update.effective_user
    text = (
        f"🌸 <b>Hey {e(u.first_name)}!</b>\n{LINE}\n"
        "Main <b>ID Finder Bot</b> hu ⚡\n\n"
        "📌 <b>Kaise use karein:</b>\n"
        "• Neeche ke buttons se User / Group / Channel select karo\n"
        "• Koi <b>ID</b> bhejo (jaise <code>7360994054</code>)\n"
        "• <b>@username</b> bhejo\n"
        "• Kisi ka message <b>forward</b> karo\n\n"
        "Result card ko aap kisi ko bhi forward kar sakte ho ➡️"
    )
    await update.message.reply_html(text, reply_markup=MENU)


async def my_id(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await send_user(update, context, update.effective_user.id)
    chat = update.effective_chat
    if chat.type != "private":
        await send_chat(update, context, chat.id)


async def users_shared(update: Update, context: ContextTypes.DEFAULT_TYPE):
    for x in update.message.users_shared.users:
        await send_user(update, context, x.user_id)


async def chat_shared(update: Update, context: ContextTypes.DEFAULT_TYPE):
    x = update.message.chat_shared
    await send_chat(update, context, x.chat_id)


async def forwarded(update: Update, context: ContextTypes.DEFAULT_TYPE):
    o = update.message.forward_origin
    if o.type == "user":
        await send_user(update, context, o.sender_user.id)
    elif o.type in ("chat", "channel"):
        c = o.sender_chat if o.type == "chat" else o.chat
        await send_chat(update, context, c.id)
    else:
        await update.message.reply_text(
            "🙈 Is user ne forward privacy on rakhi hai, ID nahi mil sakti."
        )


async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    t = update.message.text.strip()
    if t == "🪪 My ID":
        return await my_id(update, context)

    if re.fullmatch(r"-?\d{5,15}", t):
        n = int(t)
        return await (send_chat(update, context, n) if n < 0 else send_user(update, context, n))

    m = re.search(r"(?:@|t\.me/)([A-Za-z0-9_]{4,32})", t)
    if m:
        uname = "@" + m.group(1)
        try:
            c = await context.bot.get_chat(uname)
        except Exception:
            return await update.message.reply_text("❌ Ye username nahi mila ya private hai.")
        if c.type == "private":
            return await send_user(update, context, c.id)
        return await send_chat(update, context, c.id)

    await update.message.reply_text("🤔 ID, @username ya forwarded message bhejo, ya buttons use karo.")


def main():
    app = Application.builder().token(TOKEN).build()
    app.add_handler(CommandHandler(["start", "help"], start))
    app.add_handler(CommandHandler("id", my_id))
    app.add_handler(MessageHandler(filters.StatusUpdate.USERS_SHARED, users_shared))
    app.add_handler(MessageHandler(filters.StatusUpdate.CHAT_SHARED, chat_shared))
    app.add_handler(MessageHandler(filters.FORWARDED, forwarded))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))
    app.run_polling()


if __name__ == "__main__":
    main()
