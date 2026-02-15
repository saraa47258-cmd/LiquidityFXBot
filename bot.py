"""
Gold Market Analysis Telegram Bot
Main bot with commands, scheduled analysis, and Telegram integration
"""
import asyncio
import logging
import sys
from datetime import datetime
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    CallbackQueryHandler,
    ContextTypes,
)
from telegram.constants import ParseMode
from market_analyzer import GoldMarketAnalyzer
from chart_generator import ChartGenerator
import config

# ──────────────────────────────────────────────
#  LOGGING SETUP
# ──────────────────────────────────────────────
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler("bot.log", encoding="utf-8"),
    ],
)
logger = logging.getLogger(__name__)

# Global instances
analyzer = GoldMarketAnalyzer()
chart_gen = ChartGenerator()


# ──────────────────────────────────────────────
#  COMMAND HANDLERS
# ──────────────────────────────────────────────
async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /start command"""
    welcome = (
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "🏆 بوت تحليل سوق الذهب 🏆\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
        "مرحباً بك في بوت التحليل الشامل لسوق الذهب!\n\n"
        "🔹 اختر نوع الصفقات التي تريدها\n"
        "🔹 تحليل فني متقدم متعدد الأطر الزمنية\n"
        "🔹 مؤشرات RSI, MACD, Bollinger, Stochastic, ADX\n"
        "🔹 تحليل السيولة والحجم\n"
        "🔹 مستويات الدعم والمقاومة\n"
        "🔹 توصيات مع وقف خسارة وأهداف\n"
        "🔹 تحليل تلقائي كل ساعة\n\n"
        "👇 اختر نوع التداول أولاً:\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
    )

    keyboard = [
        [
            InlineKeyboardButton("⚡ سكالبنج (صفقات سريعة)", callback_data="set_type_scalping"),
        ],
        [
            InlineKeyboardButton("📊 تداول يومي (خلال اليوم)", callback_data="set_type_day_trading"),
        ],
        [
            InlineKeyboardButton("📈 سوينج (أيام-أسابيع)", callback_data="set_type_swing"),
        ],
        [
            InlineKeyboardButton("🏦 طويل المدى (استثمار)", callback_data="set_type_long_term"),
        ],
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)

    await update.message.reply_text(welcome, reply_markup=reply_markup)


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /help command"""
    help_text = (
        "📌 أوامر البوت:\n\n"
        "/start - بدء البوت واختيار نوع التداول\n"
        "/mode - تغيير نوع التداول\n"
        "/analyze - تحليل شامل لسوق الذهب\n"
        "/signal - إشارة تداول سريعة\n"
        "/chart - شارت فني مع المؤشرات\n"
        "/momentum - تحليل الزخم\n"
        "/sr - مستويات الدعم والمقاومة\n"
        "/fib - مستويات فيبوناتشي\n"
        "/alerts_on - تفعيل التنبيهات التلقائية\n"
        "/alerts_off - إيقاف التنبيهات التلقائية\n"
        "/status - حالة البوت\n"
        "/help - المساعدة\n\n"
        "📋 أنواع التداول:\n"
        "⚡ سكالبنج - صفقات سريعة (دقائق)\n"
        "📊 تداول يومي - صفقات خلال اليوم\n"
        "📈 سوينج - صفقات متوسطة المدى\n"
        "🏦 طويل المدى - استثمار\n"
    )
    await update.message.reply_text(help_text)


async def mode_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /mode command - Change trade type"""
    current_type = context.user_data.get("trade_type", config.DEFAULT_TRADE_TYPE)
    current_name = config.TRADE_TYPES[current_type]["name_ar"]

    text = (
        f"🔄 تغيير نوع التداول\n"
        f"━━━━━━━━━━━━━━━━━━━━━\n"
        f"📌 النوع الحالي: {current_name}\n\n"
        f"اختر نوع التداول الجديد:\n"
    )

    keyboard = [
        [InlineKeyboardButton("⚡ سكالبنج (صفقات سريعة)", callback_data="set_type_scalping")],
        [InlineKeyboardButton("📊 تداول يومي (خلال اليوم)", callback_data="set_type_day_trading")],
        [InlineKeyboardButton("📈 سوينج (أيام-أسابيع)", callback_data="set_type_swing")],
        [InlineKeyboardButton("🏦 طويل المدى (استثمار)", callback_data="set_type_long_term")],
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    await update.message.reply_text(text, reply_markup=reply_markup)


async def analyze_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /analyze command - Full analysis"""
    msg = await update.message.reply_text("⏳ جاري تحليل سوق الذهب... يرجى الانتظار")

    try:
        results = analyzer.full_analysis()
        if results:
            message = analyzer.format_analysis_message(results)
            # Split message if too long (Telegram limit 4096 chars)
            await _send_long_message(update, message)
            await msg.delete()
        else:
            await msg.edit_text("❌ فشل في جلب بيانات السوق. حاول مرة أخرى لاحقاً.")
    except Exception as e:
        logger.error(f"Error in analyze_command: {e}")
        await msg.edit_text(f"❌ حدث خطأ: {str(e)}")


async def signal_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /signal command - Quick signal"""
    msg = await update.message.reply_text("⏳ جاري حساب الإشارة...")

    try:
        results = analyzer.full_analysis()
        if results:
            message = analyzer.format_quick_signal("1h")
            await msg.edit_text(message)
        else:
            await msg.edit_text("❌ فشل في جلب البيانات")
    except Exception as e:
        logger.error(f"Error in signal_command: {e}")
        await msg.edit_text(f"❌ حدث خطأ: {str(e)}")


async def chart_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /chart command - Send chart"""
    msg = await update.message.reply_text("⏳ جاري إنشاء الشارت...")

    try:
        results = analyzer.full_analysis()
        if results and "1h" in analyzer.data:
            analysis_1h = results.get("1h")
            chart_buf = chart_gen.generate_full_chart(
                analyzer.data["1h"], analysis_1h, "1h"
            )
            if chart_buf:
                await update.message.reply_photo(
                    photo=chart_buf,
                    caption="📊 شارت تحليل الذهب - الإطار الزمني: ساعة"
                )
                await msg.delete()
            else:
                await msg.edit_text("❌ فشل في إنشاء الشارت")
        else:
            await msg.edit_text("❌ فشل في جلب البيانات")
    except Exception as e:
        logger.error(f"Error in chart_command: {e}")
        await msg.edit_text(f"❌ حدث خطأ: {str(e)}")


async def momentum_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /momentum command"""
    msg = await update.message.reply_text("⏳ جاري تحليل الزخم...")

    try:
        results = analyzer.full_analysis()
        if results and "1h" in results:
            m = results["1h"]["momentum"]
            text = (
                "📈 تحليل زخم الذهب\n"
                "━━━━━━━━━━━━━━━━━━━━━\n"
                f"💰 السعر: ${results['1h']['current_price']}\n\n"
                f"• RSI (14): {m['rsi']} → {m['rsi_signal']}\n"
                f"• MACD: {m['macd']} | Signal: {m['macd_signal']}\n"
                f"• Histogram: {m['macd_histogram']} ({m['histogram_momentum']})\n"
            )
            if m['macd_crossover']:
                text += f"• ⚡ تقاطع: {m['macd_crossover']}\n"
            text += (
                f"• Stoch %K: {m['stoch_k']} | %D: {m['stoch_d']} → {m['stoch_signal']}\n"
                f"• ADX: {m['adx']} → {m['trend_strength']}\n"
                f"• الاتجاه: {m['trend_direction']}\n"
            )

            # Send momentum chart
            if "1h" in analyzer.data:
                chart_buf = chart_gen.generate_momentum_chart(analyzer.data["1h"], "1h")
                if chart_buf:
                    await update.message.reply_photo(photo=chart_buf, caption=text)
                    await msg.delete()
                    return

            await msg.edit_text(text)
        else:
            await msg.edit_text("❌ فشل في التحليل")
    except Exception as e:
        logger.error(f"Error: {e}")
        await msg.edit_text(f"❌ خطأ: {str(e)}")


async def sr_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /sr command - Support/Resistance"""
    msg = await update.message.reply_text("⏳ جاري حساب المستويات...")

    try:
        results = analyzer.full_analysis()
        if results and "1h" in results:
            sr = results["1h"]["support_resistance"]
            fib = results["1h"]["fibonacci"]

            text = (
                "🔒 مستويات الدعم والمقاومة\n"
                "━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
                f"💰 السعر الحالي: ${results['1h']['current_price']}\n\n"
                f"📍 المحور: ${sr['pivot']}\n\n"
                f"🔴 المقاومات:\n"
                f"   R1: ${sr['R1']}\n"
                f"   R2: ${sr['R2']}\n"
                f"   R3: ${sr['R3']}\n\n"
                f"🟢 الدعوم:\n"
                f"   S1: ${sr['S1']}\n"
                f"   S2: ${sr['S2']}\n"
                f"   S3: ${sr['S3']}\n\n"
                f"📏 أعلى سعر أخير: ${sr['recent_high']}\n"
                f"📏 أدنى سعر أخير: ${sr['recent_low']}\n\n"
                f"🌀 مستويات فيبوناتشي:\n"
            )
            for key, val in fib.items():
                level = key.replace("fib_", "")
                text += f"   {float(level)*100:.1f}%: ${val}\n"

            await msg.edit_text(text)
        else:
            await msg.edit_text("❌ فشل في التحليل")
    except Exception as e:
        logger.error(f"Error: {e}")
        await msg.edit_text(f"❌ خطأ: {str(e)}")


async def fib_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /fib command - Fibonacci levels"""
    await sr_command(update, context)


async def alerts_on_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Enable automatic alerts"""
    chat_id = update.effective_chat.id
    context.bot_data.setdefault("alert_chats", set())
    context.bot_data["alert_chats"].add(chat_id)
    await update.message.reply_text(
        f"🔔 تم تفعيل التنبيهات التلقائية!\n"
        f"سيتم إرسال تحليل كل {config.ANALYSIS_INTERVAL_MINUTES} دقيقة."
    )


async def alerts_off_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Disable automatic alerts"""
    chat_id = update.effective_chat.id
    if "alert_chats" in context.bot_data:
        context.bot_data["alert_chats"].discard(chat_id)
    await update.message.reply_text("🔕 تم إيقاف التنبيهات التلقائية.")


async def status_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /status command"""
    alert_chats = context.bot_data.get("alert_chats", set())
    chat_id = update.effective_chat.id
    alerts_active = chat_id in alert_chats

    text = (
        "🤖 حالة البوت\n"
        "━━━━━━━━━━━━━━━━\n"
        f"✅ البوت يعمل\n"
        f"⏰ الوقت: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n"
        f"🔔 التنبيهات: {'مفعلة' if alerts_active else 'متوقفة'}\n"
        f"⏱️ فترة التنبيه: كل {config.ANALYSIS_INTERVAL_MINUTES} دقيقة\n"
        f"📊 رمز التداول: XAU/USD\n"
    )
    await update.message.reply_text(text)


# ──────────────────────────────────────────────
#  CALLBACK QUERY HANDLER (Inline Buttons)
# ──────────────────────────────────────────────
async def button_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle inline button presses"""
    query = update.callback_query
    await query.answer()

    data = query.data

    if data == "full_analysis":
        msg = await query.message.reply_text("⏳ جاري تحليل سوق الذهب الشامل...")
        try:
            results = analyzer.full_analysis()
            if results:
                message = analyzer.format_analysis_message(results)
                await _send_long_message_from_query(query, message)
                await msg.delete()
            else:
                await msg.edit_text("❌ فشل في جلب البيانات")
        except Exception as e:
            await msg.edit_text(f"❌ خطأ: {str(e)}")

    elif data == "quick_signal":
        msg = await query.message.reply_text("⏳ جاري حساب الإشارة...")
        try:
            results = analyzer.full_analysis()
            if results:
                message = analyzer.format_quick_signal("1h")
                await msg.edit_text(message)
            else:
                await msg.edit_text("❌ فشل")
        except Exception as e:
            await msg.edit_text(f"❌ خطأ: {str(e)}")

    elif data.startswith("analysis_"):
        tf = data.replace("analysis_", "")
        msg = await query.message.reply_text(f"⏳ جاري تحليل {tf}...")
        try:
            results = analyzer.full_analysis()
            if results and tf in results:
                message = analyzer.format_quick_signal(tf)
                # Also get full details
                r = results[tf]
                full_msg = message + "\n\n"
                full_msg += f"📈 الزخم:\n"
                full_msg += f"  RSI: {r['momentum']['rsi']} ({r['momentum']['rsi_signal']})\n"
                full_msg += f"  MACD: {r['momentum']['macd_signal_type']}\n"
                full_msg += f"  ADX: {r['momentum']['adx']} ({r['momentum']['trend_strength']})\n"
                full_msg += f"\n📊 الاتجاه: {r['trend']['trend']}\n"
                full_msg += f"☁️ Ichimoku: {r['trend']['ichimoku']}\n"
                await msg.edit_text(full_msg)
            else:
                await msg.edit_text("❌ فشل")
        except Exception as e:
            await msg.edit_text(f"❌ خطأ: {str(e)}")

    elif data == "momentum":
        msg = await query.message.reply_text("⏳ جاري تحليل الزخم...")
        try:
            results = analyzer.full_analysis()
            if results and "1h" in results:
                m = results["1h"]["momentum"]
                text = (
                    f"📈 زخم الذهب\n━━━━━━━━━━━━\n"
                    f"RSI: {m['rsi']} ({m['rsi_signal']})\n"
                    f"MACD: {m['macd']} ({m['macd_signal_type']})\n"
                    f"Stoch: {m['stoch_k']} ({m['stoch_signal']})\n"
                    f"ADX: {m['adx']} ({m['trend_strength']})\n"
                    f"الاتجاه: {m['trend_direction']}\n"
                )
                await msg.edit_text(text)
        except Exception as e:
            await msg.edit_text(f"❌ خطأ: {str(e)}")

    elif data == "chart":
        msg = await query.message.reply_text("⏳ جاري إنشاء الشارت...")
        try:
            results = analyzer.full_analysis()
            if results and "1h" in analyzer.data:
                chart_buf = chart_gen.generate_full_chart(
                    analyzer.data["1h"], results.get("1h"), "1h"
                )
                if chart_buf:
                    await query.message.reply_photo(
                        photo=chart_buf,
                        caption="📊 شارت الذهب - 1H"
                    )
                    await msg.delete()
                else:
                    await msg.edit_text("❌ فشل في إنشاء الشارت")
        except Exception as e:
            await msg.edit_text(f"❌ خطأ: {str(e)}")

    elif data == "sr_levels":
        msg = await query.message.reply_text("⏳ جاري الحساب...")
        try:
            results = analyzer.full_analysis()
            if results and "1h" in results:
                sr = results["1h"]["support_resistance"]
                text = (
                    f"🔒 الدعم/المقاومة\n━━━━━━━━━━━━\n"
                    f"المحور: ${sr['pivot']}\n"
                    f"R1: ${sr['R1']} | R2: ${sr['R2']} | R3: ${sr['R3']}\n"
                    f"S1: ${sr['S1']} | S2: ${sr['S2']} | S3: ${sr['S3']}\n"
                )
                await msg.edit_text(text)
        except Exception as e:
            await msg.edit_text(f"❌ خطأ: {str(e)}")

    elif data == "enable_alerts":
        chat_id = update.effective_chat.id
        context.bot_data.setdefault("alert_chats", set())
        context.bot_data["alert_chats"].add(chat_id)
        await query.message.reply_text(
            f"🔔 تم تفعيل التنبيهات كل {config.ANALYSIS_INTERVAL_MINUTES} دقيقة"
        )

    elif data == "disable_alerts":
        chat_id = update.effective_chat.id
        if "alert_chats" in context.bot_data:
            context.bot_data["alert_chats"].discard(chat_id)
        await query.message.reply_text("🔕 تم إيقاف التنبيهات")

    elif data == "help":
        text = (
            "📌 الأوامر:\n"
            "/analyze - تحليل شامل\n"
            "/signal - إشارة سريعة\n"
            "/chart - شارت فني\n"
            "/momentum - تحليل الزخم\n"
            "/sr - دعم ومقاومة\n"
            "/alerts_on - تفعيل تنبيهات\n"
            "/alerts_off - إيقاف تنبيهات\n"
        )
        await query.message.reply_text(text)


# ──────────────────────────────────────────────
#  SCHEDULED ANALYSIS
# ──────────────────────────────────────────────
async def scheduled_analysis(context: ContextTypes.DEFAULT_TYPE):
    """Run scheduled analysis and send to subscribed chats"""
    alert_chats = context.bot_data.get("alert_chats", set())
    if not alert_chats:
        return

    logger.info(f"🔄 Running scheduled analysis for {len(alert_chats)} chat(s)")

    try:
        results = analyzer.full_analysis()
        if results:
            # Send quick signal to all subscribed chats
            message = analyzer.format_quick_signal("1h")
            message += "\n\n"
            message += f"🎯 الإجماع: {results.get('consensus', 'N/A')}\n"
            message += f"📊 التقييم: {results.get('avg_score', 0)}/10\n"
            message += "\n💡 للتحليل الكامل اكتب /analyze"

            for chat_id in list(alert_chats):
                try:
                    await context.bot.send_message(
                        chat_id=chat_id,
                        text=message,
                    )
                    # Also send chart
                    if "1h" in analyzer.data:
                        chart_buf = chart_gen.generate_full_chart(
                            analyzer.data["1h"], results.get("1h"), "1h"
                        )
                        if chart_buf:
                            await context.bot.send_photo(
                                chat_id=chat_id,
                                photo=chart_buf,
                                caption="📊 شارت تحليل تلقائي"
                            )
                except Exception as e:
                    logger.error(f"Error sending to {chat_id}: {e}")

        logger.info("✅ Scheduled analysis completed")
    except Exception as e:
        logger.error(f"❌ Scheduled analysis error: {e}")


# ──────────────────────────────────────────────
#  HELPER FUNCTIONS
# ──────────────────────────────────────────────
async def _send_long_message(update, text, max_length=4000):
    """Send long messages by splitting them"""
    if len(text) <= max_length:
        await update.message.reply_text(text)
        return

    parts = []
    current = ""
    for line in text.split("\n"):
        if len(current) + len(line) + 1 > max_length:
            parts.append(current)
            current = line
        else:
            current += "\n" + line if current else line
    if current:
        parts.append(current)

    for part in parts:
        await update.message.reply_text(part)
        await asyncio.sleep(0.5)


async def _send_long_message_from_query(query, text, max_length=4000):
    """Send long messages from callback query"""
    if len(text) <= max_length:
        await query.message.reply_text(text)
        return

    parts = []
    current = ""
    for line in text.split("\n"):
        if len(current) + len(line) + 1 > max_length:
            parts.append(current)
            current = line
        else:
            current += "\n" + line if current else line
    if current:
        parts.append(current)

    for part in parts:
        await query.message.reply_text(part)
        await asyncio.sleep(0.5)


# ──────────────────────────────────────────────
#  ERROR HANDLER
# ──────────────────────────────────────────────
async def error_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle errors"""
    logger.error(f"Exception while handling an update: {context.error}")


# ──────────────────────────────────────────────
#  MAIN
# ──────────────────────────────────────────────
def main():
    """Start the bot"""
    logger.info("🚀 Starting Gold Analysis Bot...")

    # Build application
    app = Application.builder().token(config.TELEGRAM_TOKEN).build()

    # Command handlers
    app.add_handler(CommandHandler("start", start_command))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("analyze", analyze_command))
    app.add_handler(CommandHandler("signal", signal_command))
    app.add_handler(CommandHandler("chart", chart_command))
    app.add_handler(CommandHandler("momentum", momentum_command))
    app.add_handler(CommandHandler("sr", sr_command))
    app.add_handler(CommandHandler("fib", fib_command))
    app.add_handler(CommandHandler("alerts_on", alerts_on_command))
    app.add_handler(CommandHandler("alerts_off", alerts_off_command))
    app.add_handler(CommandHandler("status", status_command))

    # Callback query handler for inline buttons
    app.add_handler(CallbackQueryHandler(button_callback))

    # Error handler
    app.add_error_handler(error_handler)

    # Scheduled job - run analysis every X minutes
    job_queue = app.job_queue
    job_queue.run_repeating(
        scheduled_analysis,
        interval=config.ANALYSIS_INTERVAL_MINUTES * 60,
        first=60,  # First run after 60 seconds
    )

    logger.info("✅ Bot is running!")
    logger.info(f"📊 Scheduled analysis every {config.ANALYSIS_INTERVAL_MINUTES} minutes")

    # Start polling
    app.run_polling(allowed_updates=Update.ALL_TYPES, drop_pending_updates=True)


if __name__ == "__main__":
    main()
