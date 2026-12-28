import os
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, WebAppInfo
from telegram.ext import (
    Application, CommandHandler, CallbackQueryHandler,
    MessageHandler, filters, ContextTypes
)
from db import (
    init_db, get_user, get_agent, get_all_agents,
    get_pending_deposits, approve_deposit, reject_deposit,
    add_message, get_open_messages, reply_message,
    add_purchase, get_setting, get_stats
)

BOT_TOKEN = "9115681739:AAGp1IQ77TdTpUitMKXHt3mn5lua-eLnHf8"
OWNER_ID = 8697347468

def is_agent(tg_id):
    a = get_agent(tg_id)
    return a and a["status"] == "active"

async def start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    u = update.effective_user
    if not is_agent(u.id):
        await update.message.reply_text("🚫 ይህ ቦት ለAgent Admin ብቻ ነው።")
        return
    a = get_agent(u.id)
    pending = get_pending_deposits()
    text = (
        f"👨‍💼 <b>Agent Panel</b>\n\n"
        f"👤 {a['name']} (@{a['username']})\n"
        f"💼 Points: <b>{a['points']:.2f}</b>\n"
        f"📥 Approved Deposits: {a['total_deposits_approved']:.2f}\n"
        f"🛒 Total Purchased: {a['total_purchased']:.2f}\n"
        f"⏳ Pending Deposits: {len(pending)}"
    )
    kb = [
        [InlineKeyboardButton("⏳ Pending Deposits", callback_data="pending_dep")],
        [InlineKeyboardButton("💼 Buy Points", callback_data="buy_points")],
        [InlineKeyboardButton("💬 Support Messages", callback_data="support_list")],
    ]
    await update.message.reply_text(text, parse_mode="HTML", reply_markup=InlineKeyboardMarkup(kb))

async def cb_pending_dep(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query; await q.answer()
    txs = get_pending_deposits()
    if not txs:
        await q.edit_message_text("✅ ምንም pending የለም")
        return
    text = "⏳ <b>Pending Deposits</b>\n\n"
    for t in txs[:10]:
        text += (
            f"🔖 {t['ref']} | 💰 {t['amount']:.2f} ETB\n"
            f"👤 User: <code>{t['user_tg_id']}</code>\n\n"
            f"/approve {t['id']}\n/reject {t['id']}\n\n"
        )
    await q.edit_message_text(text, parse_mode="HTML")

async def cb_buy_points(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query; await q.answer()
    min_p = get_setting("min_purchase", "25000")
    await q.edit_message_text(
        f"💼 <b>Buy Points</b>\n\n"
        f"💰 ዝቅተኛ: <b>{min_p} ETB</b>\n\n"
        f"ለመግዛት: /buy [amount]\nለምሳሌ: /buy 25000",
        parse_mode="HTML"
    )

async def cb_support_list(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query; await q.answer()
    msgs = get_open_messages()
    if not msgs:
        await q.edit_message_text("✅ ምንም መልእክት የለም")
        return
    text = "💬 <b>Support Messages</b>\n\n"
    for m in msgs[:10]:
        text += f"🎫 #{m['id']} | 🆔 <code>{m['user_tg_id']}</code>\n💬 {m['message'][:80]}\n\n/reply {m['id']} MESSAGE\n\n"
    await q.edit_message_text(text, parse_mode="HTML")

async def cmd_approve(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not is_agent(update.effective_user.id): return
    if not ctx.args:
        await update.message.reply_text("አጠቃቀም: /approve DEPOSIT_ID")
        return
    did = int(ctx.args[0])
    result = approve_deposit(did, update.effective_user.id)
    if not result:
        await update.message.reply_text("❌ Deposit አልተገኘም ወይም አስቀድሞ ተሰርቷል")
        return
    await update.message.reply_text(f"✅ Deposit #{did} ተፈቅዷል!")
    try:
        await ctx.bot.send_message(
            result["user_tg_id"],
            f"✅ Deposit ተፈቅዷል!\n💰 {result['amount']:.2f} ETB ተጨምሯል።"
        )
    except: pass

async def cmd_reject(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not is_agent(update.effective_user.id): return
    if not ctx.args:
        await update.message.reply_text("አጠቃቀም: /reject DEPOSIT_ID")
        return
    did = int(ctx.args[0])
    result = reject_deposit(did)
    if not result:
        await update.message.reply_text("❌ Deposit አልተገኘም")
        return
    await update.message.reply_text(f"❌ Deposit #{did} ተከልክሏል")

async def cmd_buy(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not is_agent(update.effective_user.id): return
    if not ctx.args:
        min_p = get_setting("min_purchase", "25000")
        await update.message.reply_text(f"አጠቃቀም: /buy {min_p}")
        return
    try:
        amt = float(ctx.args[0])
    except:
        await update.message.reply_text("❌ ትክክለኛ ቁጥር")
        return
    min_p = float(get_setting("min_purchase", "25000"))
    if amt < min_p:
        await update.message.reply_text(f"❌ ቢያንስ {min_p} ETB")
        return
    pid, ref = add_purchase(update.effective_user.id, amt)
    await update.message.reply_text(
        f"✅ <b>Purchase ጥያቄ ተልኳል!</b>\n\n"
        f"💰 {amt:.2f} ETB\n🔖 Ref: <code>{ref}</code>\n\n"
        f"Owner ሲያጸድቅ Points ይጨመራል።",
        parse_mode="HTML"
    )
    try:
        await ctx.bot.send_message(
            OWNER_ID,
            f"🛒 <b>አዲስ Purchase ጥያቄ</b>\n\n"
            f"👨‍💼 Agent: <code>{update.effective_user.id}</code>\n"
            f"💰 {amt:.2f} ETB\n🔖 {ref}\n\n"
            f"/approve_purchase {pid}",
            parse_mode="HTML"
        )
    except: pass

async def cmd_reply(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not is_agent(update.effective_user.id): return
    if len(ctx.args) < 2:
        await update.message.reply_text("አጠቃቀም: /reply MSG_ID MESSAGE")
        return
    mid = int(ctx.args[0]); msg = " ".join(ctx.args[1:])
    reply_message(mid, msg)
    await update.message.reply_text("✅ Reply sent")
    msgs = get_open_messages()
    for m in msgs:
        if m["id"] == mid:
            try:
                await ctx.bot.send_message(m["user_tg_id"], f"📩 <b>ምላሽ:</b>\n\n{msg}", parse_mode="HTML")
            except: pass

async def handle_message(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    u = update.effective_user
    if is_agent(u.id): return
    if update.message.text:
        await ctx.bot.send_message(OWNER_ID, f"📩 Message from {u.first_name} (@{u.username}):\n{update.message.text}")

def main():
    init_db()
    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("approve", cmd_approve))
    app.add_handler(CommandHandler("reject", cmd_reject))
    app.add_handler(CommandHandler("buy", cmd_buy))
    app.add_handler(CommandHandler("reply", cmd_reply))
    app.add_handler(CallbackQueryHandler(cb_pending_dep, pattern="^pending_dep$"))
    app.add_handler(CallbackQueryHandler(cb_buy_points, pattern="^buy_points$"))
    app.add_handler(CallbackQueryHandler(cb_support_list, pattern="^support_list$"))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    print("Agent Bot ተጀምሯል ✅")
    app.run_polling()

if __name__ == "__main__":
    main()
