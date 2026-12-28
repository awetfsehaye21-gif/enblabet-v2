import os
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, WebAppInfo
from telegram.ext import (
    Application, CommandHandler, CallbackQueryHandler,
    MessageHandler, filters, ContextTypes, ConversationHandler
)
from db import (
    init_db, create_user, get_user, get_agent, get_all_agents,
    add_deposit, get_user_deposits, add_message, get_setting
)

BOT_TOKEN = "8194665087:AAHIUuzCCp2Zja4EZxr1V7o-qbesw7HGrqc"
WEBAPP_URL = "https://awetfsehaye21-gif.github.io/enblabet-v2/"
SUPPORT_ADMIN_ID = 8697347468

DEP_AMT, DEP_AGENT = range(2)

async def start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    u = update.effective_user
    user = create_user(u.id, u.username, u.first_name)
    if user["blocked"]:
        await update.message.reply_text("🚫 አካውንትዎ ታግዷል።")
        return
    kb = [
        [InlineKeyboardButton("🎮 Open Web App", web_app=WebAppInfo(url=WEBAPP_URL))],
        [InlineKeyboardButton("💰 ብር ማየት", callback_data="balance"),
         InlineKeyboardButton("💵 ብር ማስገባት", callback_data="deposit")],
        [InlineKeyboardButton("📩 Support", callback_data="support")],
    ]
    await update.message.reply_text(
        f"👋 <b>እንኳን ደህና መጣህ {user['first_name']}!</b>\n\n"
        f"🆔 User ID: <code>{user['user_id']}</code>\n"
        f"💰 Balance: <b>{user['balance']:.2f} ETB</b>",
        parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup(kb)
    )

async def cb_balance(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query; await q.answer()
    u = get_user(q.from_user.id)
    await q.edit_message_text(
        f"💰 <b>Balance</b>\n\n💳 <b>{u['balance']:.2f} ETB</b>\n"
        f"🆔 User ID: <code>{u['user_id']}</code>",
        parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 ወደ ኋላ", callback_data="menu")]])
    )

async def cb_menu(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query; await q.answer()
    u = get_user(q.from_user.id)
    kb = [
        [InlineKeyboardButton("🎮 Open Web App", web_app=WebAppInfo(url=WEBAPP_URL))],
        [InlineKeyboardButton("💰 ብር ማየት", callback_data="balance"),
         InlineKeyboardButton("💵 ብር ማስገባት", callback_data="deposit")],
        [InlineKeyboardButton("📩 Support", callback_data="support")],
    ]
    await q.edit_message_text(
        f"🏠 <b>ዋና ምናሌ</b>\n\n💰 Balance: <b>{u['balance']:.2f} ETB</b>",
        parse_mode="HTML", reply_markup=InlineKeyboardMarkup(kb)
    )

async def cb_deposit(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query; await q.answer()
    min_dep = get_setting("min_deposit", "50")
    max_dep = get_setting("max_deposit", "15000")
    await q.edit_message_text(
        f"💵 <b>ብር ማስገባት</b>\n\n"
        f"💰 ዝቅተኛ: <b>{min_dep} ETB</b>\n"
        f"💰 ከፍተኛ: <b>{max_dep} ETB</b>\n\n"
        f"መጠን ያስገቡ፦",
        parse_mode="HTML"
    )
    return DEP_AMT

async def dep_amt(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    try:
        amt = float(update.message.text)
    except:
        await update.message.reply_text("❌ ትክክለኛ ቁጥር ያስገቡ")
        return DEP_AMT
    min_dep = float(get_setting("min_deposit", "50"))
    max_dep = float(get_setting("max_deposit", "15000"))
    if amt < min_dep:
        await update.message.reply_text(f"❌ ቢያንስ {min_dep} ETB")
        return DEP_AMT
    if amt > max_dep:
        await update.message.reply_text(f"❌ ከፍተኛው {max_dep} ETB ነው")
        return DEP_AMT
    ctx.user_data["dep_amt"] = amt
    agents = [a for a in get_all_agents() if a["role"] == "admin"]
    kb = [[InlineKeyboardButton(f"{a['username']}", callback_data=f"depagent_{a['tg_id']}")] for a in agents]
    await update.message.reply_text(
        f"💰 <b>{amt:.2f} ETB</b>\n\nAgent ይምረጡ፦",
        parse_mode="HTML", reply_markup=InlineKeyboardMarkup(kb)
    )
    return DEP_AGENT

async def dep_agent(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query; await q.answer()
    agent_tg_id = int(q.data.split("_")[1])
    amt = ctx.user_data.get("dep_amt", 0)
    agent = get_agent(agent_tg_id)
    u = get_user(q.from_user.id)
    did, ref = add_deposit(u["tg_id"], agent_tg_id, agent["username"], amt, "Telebirr")
    await q.edit_message_text(
        f"✅ <b>Deposit ጥያቄ ተልኳል!</b>\n\n"
        f"💰 {amt:.2f} ETB\n👤 Agent: {agent['username']}\n"
        f"🔖 Ref: <code>{ref}</code>\n\n"
        f"Agent ሲያረጋግጥ ብር ይጨመራል።",
        parse_mode="HTML"
    )
    try:
        await ctx.bot.send_message(
            agent_tg_id,
            f"📩 <b>አዲስ Deposit ጥያቄ</b>\n\n"
            f"👤 {u['first_name']} (@{u['username'] or 'N/A'})\n"
            f"🆔 <code>{u['tg_id']}</code>\n💰 {amt:.2f} ETB\n🔖 {ref}\n\n"
            f"ለማጽደቅ: /approve {did}",
            parse_mode="HTML"
        )
    except: pass
    return ConversationHandler.END

async def cb_support(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query; await q.answer()
    await q.edit_message_text(
        "📩 <b>Support</b>\n\nመልእክትዎን ይላኩ። Admin በቅርቡ ይመልስልዎታል።",
        parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 ወደ ኋላ", callback_data="menu")]])
    )

async def cmd_balance(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    u = get_user(update.effective_user.id)
    if not u: return
    await update.message.reply_text(
        f"💰 <b>Balance</b>\n\n💳 <b>{u['balance']:.2f} ETB</b>\n"
        f"🆔 User ID: <code>{u['user_id']}</code>",
        parse_mode="HTML"
    )

async def handle_message(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    u = update.effective_user
    user = get_user(u.id)
    if not user: return
    mid = add_message(u.id, update.message.text)
    await update.message.reply_text("✅ መልእክትዎ ተልኳል። Admin በቅርቡ ይመልስልዎታል።")
    try:
        await ctx.bot.send_message(
            SUPPORT_ADMIN_ID,
            f"📩 <b>አዲስ መልእክት</b>\n\n"
            f"👤 {u.first_name} (@{u.username or 'N/A'})\n🆔 <code>{u.id}</code>\n\n"
            f"💬 {update.message.text}\n\n/reply {mid} MESSAGE",
            parse_mode="HTML"
        )
    except: pass

def main():
    init_db()
    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("balance", cmd_balance))
    app.add_handler(ConversationHandler(
        entry_points=[CallbackQueryHandler(cb_deposit, pattern="^deposit$")],
        states={
            DEP_AMT: [MessageHandler(filters.TEXT & ~filters.COMMAND, dep_amt)],
            DEP_AGENT: [CallbackQueryHandler(dep_agent, pattern="^depagent_")],
        },
        fallbacks=[CommandHandler("start", start)],
    ))
    app.add_handler(CallbackQueryHandler(cb_balance, pattern="^balance$"))
    app.add_handler(CallbackQueryHandler(cb_menu, pattern="^menu$"))
    app.add_handler(CallbackQueryHandler(cb_support, pattern="^support$"))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    print("User Bot ተጀምሯል ✅")
    app.run_polling()

if __name__ == "__main__":
    main()
