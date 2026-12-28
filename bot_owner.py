import os
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application, CommandHandler, CallbackQueryHandler,
    MessageHandler, filters, ContextTypes
)
from db import (
    init_db, get_all_agents, get_pending_purchases, approve_purchase,
    reject_purchase, get_stats, set_setting, get_setting, add_points
)

BOT_TOKEN = "9295241850:AAEaIPxEH2XG80fjZpeUNMcN3fHkDbapTwk"
OWNER_ID = 8697347468

def is_owner(tg_id):
    return tg_id == OWNER_ID

async def start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    u = update.effective_user
    if not is_owner(u.id):
        await update.message.reply_text("🚫 ይህ ቦት ለOwner ብቻ ነው።")
        return
    s = get_stats()
    pending = get_pending_purchases()
    text = (
        f"👑 <b>Owner Panel</b>\n\n"
        f"👥 Users: {s['total']}\n"
        f"💰 Total Balance: {s['balance']:.2f} ETB\n"
        f"📥 Deposits: {s['deposits']:.2f} ETB\n"
        f"⏳ Pending Deposits: {s['pending']}\n"
        f"💼 Total Agent Points: {s['points']:.2f}\n"
        f"🛒 Pending Purchases: {len(pending)}"
    )
    kb = [
        [InlineKeyboardButton("🛒 Pending Purchases", callback_data="pending_purchase")],
        [InlineKeyboardButton("💼 Agents", callback_data="agents")],
        [InlineKeyboardButton("📊 Stats", callback_data="stats")],
    ]
    await update.message.reply_text(text, parse_mode="HTML", reply_markup=InlineKeyboardMarkup(kb))

async def cb_pending_purchase(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query; await q.answer()
    txs = get_pending_purchases()
    if not txs:
        await q.edit_message_text("✅ ምንም pending የለም")
        return
    text = "🛒 <b>Pending Purchases</b>\n\n"
    for t in txs[:10]:
        text += (
            f"🔖 {t['ref']} | 💰 {t['amount']:.2f} ETB\n"
            f"👨‍💼 Agent: <code>{t['agent_tg_id']}</code>\n\n"
            f"/approve_purchase {t['id']}\n/reject_purchase {t['id']}\n\n"
        )
    await q.edit_message_text(text, parse_mode="HTML")

async def cb_agents(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query; await q.answer()
    agents = get_all_agents()
    text = "💼 <b>Agents</b>\n\n"
    for a in agents:
        text += (
            f"{'👑' if a['role']=='owner' else '👨‍💼'} {a['name']} (@{a['username']})\n"
            f"   💼 Points: {a['points']:.2f} | 🛒 {a['total_purchased']:.2f} | 📥 {a['total_deposits_approved']:.2f}\n\n"
        )
    await q.edit_message_text(text, parse_mode="HTML")

async def cb_stats(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query; await q.answer()
    s = get_stats()
    text = (
        f"📊 <b>Stats</b>\n\n"
        f"👥 Users: {s['total']}\n💰 Balance: {s['balance']:.2f}\n"
        f"📥 Deposits: {s['deposits']:.2f}\n⏳ Pending: {s['pending']}\n"
        f"💼 Total Points: {s['points']:.2f}"
    )
    await q.edit_message_text(text, parse_mode="HTML")

async def cmd_approve_purchase(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not is_owner(update.effective_user.id): return
    if not ctx.args:
        await update.message.reply_text("አጠቃቀም: /approve_purchase PURCHASE_ID")
        return
    pid = int(ctx.args[0])
    result = approve_purchase(pid, update.effective_user.id)
    if not result:
        await update.message.reply_text("❌ Purchase አልተገኘም")
        return
    await update.message.reply_text(f"✅ Purchase #{pid} ተፈቅዷል!")
    try:
        await ctx.bot.send_message(
            result["agent_tg_id"],
            f"✅ Purchase ተፈቅዷል!\n💼 +{result['amount']:.2f} Points ተጨምሯል።"
        )
    except: pass

async def cmd_reject_purchase(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not is_owner(update.effective_user.id): return
    if not ctx.args:
        await update.message.reply_text("አጠቃቀም: /reject_purchase PURCHASE_ID")
        return
    pid = int(ctx.args[0])
    result = reject_purchase(pid)
    if not result:
        await update.message.reply_text("❌ Purchase አልተገኘም")
        return
    await update.message.reply_text(f"❌ Purchase #{pid} ተከልክሏል")

async def cmd_give_points(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not is_owner(update.effective_user.id): return
    if len(ctx.args) < 2:
        await update.message.reply_text("አጠቃቀም: /givepoints AGENT_TG_ID AMOUNT")
        return
    agent_id = int(ctx.args[0])
    amt = float(ctx.args[1])
    add_points(agent_id, amt)
    await update.message.reply_text(f"✅ {agent_id} +{amt:.2f} Points")
    try:
        await ctx.bot.send_message(agent_id, f"💼 +{amt:.2f} Points ተጨምሯል!")
    except: pass

async def cmd_setrate(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not is_owner(update.effective_user.id): return
    if len(ctx.args) < 2:
        await update.message.reply_text("አጠቃቀም: /setrate KEY VALUE")
        return
    key = ctx.args[0]
    value = ctx.args[1]
    set_setting(key, value)
    await update.message.reply_text(f"✅ {key} = {value}")

async def handle_message(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    u = update.effective_user
    if is_owner(u.id): return

def main():
    init_db()
    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("approve_purchase", cmd_approve_purchase))
    app.add_handler(CommandHandler("reject_purchase", cmd_reject_purchase))
    app.add_handler(CommandHandler("givepoints", cmd_give_points))
    app.add_handler(CommandHandler("setrate", cmd_setrate))
    app.add_handler(CallbackQueryHandler(cb_pending_purchase, pattern="^pending_purchase$"))
    app.add_handler(CallbackQueryHandler(cb_agents, pattern="^agents$"))
    app.add_handler(CallbackQueryHandler(cb_stats, pattern="^stats$"))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    print("Owner Bot ተጀምሯል ✅")
    app.run_polling()

if __name__ == "__main__":
    main()
