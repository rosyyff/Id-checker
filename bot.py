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
    LinkPreviewOptions,
)
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    ContextTypes,
    filters,
)

logging.basicConfig(
    format="%(asctime)s %(name)s %(levelname)s %(message)s", level=logging.INFO
)
log = logging.getLogger("idfinder")

TOKEN = os.environ.get("BOT_TOKEN", "PASTE_YOUR_BOT_TOKEN")

NO_PREVIEW = LinkPreviewOptions(is_disabled=True)
LINE = "━━━━━━━━━━━━━━━"

MENU = ReplyKeyboardMarkup(
    [
        [
            KeyboardButton("👤 User", request_users=KeyboardButtonRequestUsers(1)),
            KeyboardButton(
                "🤖 Bot", request_users=KeyboardButtonRequestUsers(2, user_is_bot=True)
            ),
        ],
        [
            KeyboardButton(
                "👥 Group",
                request_chat=KeyboardButtonRequestChat(3, chat_is_channel=False),
            ),
            KeyboardButton(
                "📢 Channel",
                request_chat=KeyboardButtonRequestChat(4, chat_is_channel=True),
            ),
        ],
        [KeyboardButton("🪪 My ID")],
    ],
    resize_keyboard=True,
    input_field_placeholder="Send an ID, @username or a forwarded message",
)


def e(text) -> str:
    return html.escape(str(text or ""))


def user_card(uid: int, name: str = "", username: str = "", bio: str = ""):
    shown = e(name) or "User"
    text = f"👤 <b>USER INFO</b>\n{LINE}\n"
    text += f'✨ <b>Name:</b> <a href="tg://user?id={uid}">{shown}</a>\n'
    text += f"🆔 <b>ID:</b> <code>{uid}</code>\n"
    if username:
        text += f"🔗 <b>Username:</b> @{e(username)}\n"
    if bio:
        text += f"📝 <b>Bio:</b> {e(bio)}\n"
    text += f"{LINE}\n👆 Tap the name to open the profile"
    rows = [[InlineKeyboardButton("👤 Open Profile", url=f"tg://user?id={uid}")]]
    if username:
        rows.append(
            [InlineKeyboardButton("🌐 Open via Username", url=f"https://t.me/{username}")]
        )
    return text, InlineKeyboardMarkup(rows)


def chat_card(cid: int, title: str = "", username: str = "", kind: str = "chat", link: str = ""):
    icons = {"channel": "📢", "supergroup": "👥", "group": "👥"}
    icon = icons.get(kind, "💬")
    label = "GROUP" if kind in ("group", "supergroup") else kind.upper()
    text = f"{icon} <b>{label} INFO</b>\n{LINE}\n"
    text += f"✨ <b>Title:</b> {e(title) or 'Unknown'}\n"
    text += f"🆔 <b>ID:</b> <code>{cid}</code>\n"
    if username:
        text += f"🔗 <b>Username:</b> @{e(username)}\n"
    text += f"{LINE}\n"
    if username:
        link = f"https://t.me/{username}"
    if link:
        kb = InlineKeyboardMarkup(
            [[InlineKeyboardButton(f"{icon} Open {label.title()}", url=link)]]
        )
    else:
        kb = None
        text += "🔒 This chat is private, so no link is available.\nMake the bot an admin there to get an invite link."
    return text, kb


async def send_user(update: Update, context: ContextTypes.DEFAULT_TYPE, uid: int):
    name = username = bio = ""
    try:
        c = await context.bot.get_chat(uid)
        name = c.full_name or c.title or ""
        username = c.username or ""
        bio = c.bio or ""
    except Exception as ex:
        log.info("get_chat(%s) failed: %s", uid, ex)
    text, kb = user_card(uid, name, username, bio)
    await update.effective_message.reply_html(
        text, reply_markup=kb, link_preview_options=NO_PREVIEW
    )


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
    except Exception as ex:
        log.info("get_chat(%s) failed: %s", cid, ex)
    text, kb = chat_card(cid, title, username, kind, link)
    await update.effective_message.reply_html(
        text, reply_markup=kb, link_preview_options=NO_PREVIEW
    )


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    u = update.effective_user
    text = (
        f"🌸 <b>Hey {e(u.first_name)}!</b>\n{LINE}\n"
        "I am <b>ID Finder Bot</b> ⚡\n\n"
        "📌 <b>How to use:</b>\n"
        "• Use the buttons below to pick a User / Bot / Group / Channel\n"
        "• Send any numeric <b>ID</b>\n"
        "• Send a <b>@username</b> or t.me link\n"
        "• <b>Forward</b> any message to me\n\n"
        "You can forward my result card to anyone ➡️"
    )
    await update.effective_message.reply_html(text, reply_markup=MENU)


async def my_id(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await send_user(update, context, update.effective_user.id)
    chat = update.effective_chat
    if chat.type != "private":
        await send_chat(update, context, chat.id)


async def users_shared(update: Update, context: ContextTypes.DEFAULT_TYPE):
    for x in update.effective_message.users_shared.users:
        await send_user(update, context, x.user_id)


async def chat_shared(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await send_chat(update, context, update.effective_message.chat_shared.chat_id)


async def forwarded(update: Update, context: ContextTypes.DEFAULT_TYPE):
    o = update.effective_message.forward_origin
    if o.type == "user":
        await send_user(update, context, o.sender_user.id)
    elif o.type == "chat":
        await send_chat(update, context, o.sender_chat.id)
    elif o.type == "channel":
        await send_chat(update, context, o.chat.id)
    else:
        await update.effective_message.reply_text(
            "🙈 This user has hidden their account in forwards, so the ID is not available."
        )


async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.effective_message
    t = (msg.text or "").strip()

    if t == "🪪 My ID":
        return await my_id(update, context)

    if re.fullmatch(r"-?\d{5,15}", t):
        n = int(t)
        if n < 0:
            return await send_chat(update, context, n)
        return await send_user(update, context, n)

    m = re.search(r"(?:@|t\.me/)([A-Za-z0-9_]{4,32})", t)
    if m:
        try:
            c = await context.bot.get_chat("@" + m.group(1))
        except Exception:
            return await msg.reply_text("❌ Username not found, or it is private.")
        if c.type == "private":
            return await send_user(update, context, c.id)
        return await send_chat(update, context, c.id)

    await msg.reply_text(
        "🤔 Send an ID, a @username or a forwarded message, or use the buttons below.",
        reply_markup=MENU,
    )


async def on_error(update: object, context: ContextTypes.DEFAULT_TYPE):
    log.exception("Unhandled error", exc_info=context.error)
    if isinstance(update, Update) and update.effective_message:
        try:
            await update.effective_message.reply_text(
                "⚠️ Something went wrong. Please try again."
            )
        except Exception:
            pass


def main():
    app = Application.builder().token(TOKEN).build()
    app.add_handler(CommandHandler(["start", "help"], start))
    app.add_handler(CommandHandler("id", my_id))
    app.add_handler(MessageHandler(filters.StatusUpdate.USERS_SHARED, users_shared))
    app.add_handler(MessageHandler(filters.StatusUpdate.CHAT_SHARED, chat_shared))
    app.add_handler(MessageHandler(filters.FORWARDED, forwarded))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))
    app.add_error_handler(on_error)
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
    
