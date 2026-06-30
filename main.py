"""
🇸🇩 USDT - السوداني | البوت الرئيسي النهائي
يتطلب: pip install python-telegram-bot apscheduler
"""

import logging
from telegram import (
    Update, InlineKeyboardButton, InlineKeyboardMarkup,
    ReplyKeyboardMarkup, KeyboardButton
)
from telegram.ext import (
    Application, CommandHandler, MessageHandler,
    CallbackQueryHandler, ContextTypes, ConversationHandler, filters
)

from config import *
from database import *
from messages import *
from orders import (
    handle_accept_order, handle_reject_order,
    handle_counter_start, handle_counter_price,
    handle_counter_response, handle_paid,
    handle_receipt_photo, handle_confirm_receipt,
    handle_match, handle_wait_time,
    handle_done, handle_admin_receipt,
    handle_rating, handle_review_text, handle_skip_review,
    handle_fraud, handle_violation_response,
    handle_wrong_transfer, handle_ban_user,
    handle_new_offer_price, order_timeout
)
from admin import (
    admin_panel, toggle_availability,
    admin_prices, edit_buy_price, save_buy_price,
    edit_sell_price, save_sell_price,
    admin_inventory, edit_available, save_available,
    edit_requested, save_requested,
    edit_price_limit, save_price_limit,
    admin_texts, edit_how_to_use, save_how_to_use,
    edit_terms, save_terms,
    admin_schedule, edit_day_schedule, save_day_schedule,
    admin_balance, edit_balance, save_balance,
    edit_balance_min, save_balance_min,
    admin_accounts, edit_admin_bank, save_admin_bank,
    edit_admin_binance, save_admin_binance,
    admin_admins, add_admin, save_add_admin,
    remove_admin, confirm_remove_admin,
    EDIT_BUY_PRICE, EDIT_SELL_PRICE,
    EDIT_AVAILABLE, EDIT_REQUESTED, EDIT_PRICE_LIMIT,
    EDIT_HOW_TO_USE, EDIT_TERMS, EDIT_SCHEDULE,
    EDIT_BALANCE, EDIT_BALANCE_MIN,
    EDIT_ADMIN_BANK, EDIT_ADMIN_BINANCE,
    ADD_ADMIN,
)

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# ══════════════════════════════════════
# حالات المحادثة
# ══════════════════════════════════════
(
    AGREE_TERMS,
    REG_NAME, REG_BANK, REG_BINANCE, REG_PHONE, REG_SHARE,
) = range(6)

# ══════════════════════════════════════
# القائمة الرئيسية الثابتة
# ══════════════════════════════════════
def main_keyboard():
    return ReplyKeyboardMarkup([
        ["📖 طريقة الاستخدام"],
        ["💹 السعر"],
        ["📢 تقديم عرض"],
        ["💰 شراء", "💸 بيع"],
        ["📦 المخزون", "📡 الاتصال"],
        ["📜 الشروط والأحكام"],
    ], resize_keyboard=True, is_persistent=True)

# ══════════════════════════════════════
# مساعدات
# ══════════════════════════════════════
def is_available():
    s = get_settings()
    return s.get("available_status", False)

def price_arrow(current, previous, price_type):
    if current > previous:
        return "🟢🔺" if price_type == "buy" else "🔴🔺"
    elif current < previous:
        return "🔴🔻" if price_type == "buy" else "🟢🔻"
    return "🟢"

def format_price_message():
    s = get_settings()
    buy_arrow  = price_arrow(s["buy_price"], s["prev_buy_price"], "buy")
    sell_arrow = price_arrow(s["sell_price"], s["prev_sell_price"], "sell")
    from datetime import datetime
    now = datetime.now().strftime("%Y/%m/%d - %H:%M")
    return (
        f"💹 *السعر الحالي:*\n\n"
        f"💰 الشراء: {s['buy_price']:,} جنيه {buy_arrow}\n"
        f"💸 البيع:  {s['sell_price']:,} جنيه {sell_arrow}\n\n"
        f"⏰ آخر تحديث: {now}"
    )

# ══════════════════════════════════════
# /start
# ══════════════════════════════════════
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id

    if is_banned(user_id):
        await update.message.reply_text(MSG_BANNED)
        return ConversationHandler.END

    if is_agreed(user_id):
        await update.message.reply_text("أهلاً مجدداً 👋", reply_markup=main_keyboard())
        return ConversationHandler.END

    s = get_settings()
    terms = s.get("terms") or TERMS_TEXT
    keyboard = InlineKeyboardMarkup([[
        InlineKeyboardButton("✅ أوافق", callback_data="agree"),
        InlineKeyboardButton("❌ لا أوافق", callback_data="disagree"),
    ]])
    await update.message.reply_text(terms, reply_markup=keyboard, parse_mode="Markdown")
    return AGREE_TERMS

# ══════════════════════════════════════
# الموافقة
# ══════════════════════════════════════
async def handle_agree(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    if query.data == "disagree":
        await query.edit_message_text(MSG_DISAGREE)
        return ConversationHandler.END

    await query.edit_message_text("✅ شكراً على موافقتك!")
    s = get_settings()
    how_to = s.get("how_to_use") or HOW_TO_USE_TEXT
    await query.message.reply_text(how_to, parse_mode="Markdown")
    await query.message.reply_text(MSG_REG_NAME)
    return REG_NAME

# ══════════════════════════════════════
# التسجيل
# ══════════════════════════════════════
async def reg_name(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["name"] = update.message.text.strip()
    await update.message.reply_text(MSG_REG_BANK, parse_mode="Markdown")
    return REG_BANK

async def reg_bank(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text.strip()
    if text != "تخطي" and (not text.isdigit() or len(text) != 7):
        await update.message.reply_text("⚠️ رقم الحساب 7 أرقام، أو اكتب 'تخطي'")
        return REG_BANK
    context.user_data["bank"] = "" if text == "تخطي" else text
    await update.message.reply_text(MSG_REG_BINANCE, parse_mode="Markdown")
    return REG_BINANCE

async def reg_binance(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text.strip()
    if text != "تخطي" and (not text.isdigit() or len(text) != 9):
        await update.message.reply_text("⚠️ معرف Binance 9 أرقام، أو اكتب 'تخطي'")
        return REG_BINANCE
    context.user_data["binance"] = "" if text == "تخطي" else text
    await update.message.reply_text(MSG_REG_PHONE)
    return REG_PHONE

async def reg_phone(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["phone_manual"] = update.message.text.strip()
    keyboard = ReplyKeyboardMarkup(
        [[KeyboardButton("📲 مشاركة رقم الجوال", request_contact=True)]],
        resize_keyboard=True, one_time_keyboard=True
    )
    await update.message.reply_text(MSG_REG_SHARE, reply_markup=keyboard)
    return REG_SHARE

async def reg_share(update: Update, context: ContextTypes.DEFAULT_TYPE):
    contact = update.message.contact
    user = update.effective_user
    user_data = {
        "user_id": user.id,
        "username": user.username or "",
        "name": context.user_data["name"],
        "bank": context.user_data.get("bank", ""),
        "binance": context.user_data.get("binance", ""),
        "phone_manual": context.user_data.get("phone_manual", ""),
        "phone_telegram": contact.phone_number,
        "phone": contact.phone_number,
    }
    save_user(user.id, user_data)
    await update.message.reply_text(
        MSG_REG_SUCCESS.format(name=context.user_data["name"]),
        reply_markup=main_keyboard(),
        parse_mode="Markdown"
    )
    return ConversationHandler.END

# ══════════════════════════════════════
# معالجة النصوص العامة
# ══════════════════════════════════════
async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id

    if is_banned(user_id):
        await update.message.reply_text(MSG_BANNED)
        return

    # صورة من الأدمن (إيصال سداد)
    if update.message.photo and context.user_data.get(f"admin_receipt_{user_id}"):
        await handle_admin_receipt(update, context)
        return

    # صورة من العميل (إيصال دفع)
    if update.message.photo and context.user_data.get("awaiting_receipt_order"):
        await handle_receipt_photo(update, context)
        return

    # صورة منازعة
    if update.message.photo and context.user_data.get("awaiting_dispute_docs"):
        await handle_dispute_docs(update, context)
        return

    if not update.message.text:
        return

    text = update.message.text.strip()

    # الأدمن يكتب سعر مضاد
    if context.user_data.get(f"counter_order_{user_id}"):
        await handle_counter_price(update, context)
        return

    # العميل في تفاوض
    if context.user_data.get(f"negotiating_{user_id}"):
        await handle_new_offer_price(update, context)
        return

    # بيانات الاستلام
    if context.user_data.get(f"receive_data_{user_id}"):
        await handle_receive_data(update, context)
        return

    # تعليق التقييم
    if context.user_data.get(f"rating_order_{user_id}"):
        await handle_review_text(update, context)
        return

    # كمية الطلب
    if context.user_data.get("awaiting_amount"):
        await handle_amount(update, context)
        return

    # سعر العرض
    if context.user_data.get("awaiting_price"):
        await handle_price(update, context)
        return

    # وصف المنازعة
    if context.user_data.get("awaiting_dispute_desc"):
        await handle_dispute_desc_text(update, context)
        return

    # المقترح
    if context.user_data.get("awaiting_suggest"):
        await handle_suggest_text(update, context)
        return

    await handle_menu(update, context)

# ══════════════════════════════════════
# القائمة الرئيسية
# ══════════════════════════════════════
async def handle_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text
    user_id = update.effective_user.id

    if not is_agreed(user_id):
        await update.message.reply_text("اكتب /start للبدء.")
        return

    if text == "📖 طريقة الاستخدام":
        s = get_settings()
        await update.message.reply_text(s.get("how_to_use") or HOW_TO_USE_TEXT, parse_mode="Markdown")

    elif text == "💹 السعر":
        await update.message.reply_text(format_price_message(), parse_mode="Markdown")

    elif text == "📦 المخزون":
        s = get_settings()
        max_usdt = int(s["price_limit"] / s["buy_price"])
        display = min(s["available"], max_usdt)
        msg = f"📦 *المخزون*\n\n✅ المتاح: {display} USDT\n📋 المطلوب: {s['requested']} USDT"
        if s["requested"] > display:
            msg += "\n\n⚠️ الكمية المطلوبة تتجاوز المتاح"
        await update.message.reply_text(msg, parse_mode="Markdown")

    elif text == "📜 الشروط والأحكام":
        s = get_settings()
        await update.message.reply_text(s.get("terms") or TERMS_TEXT, parse_mode="Markdown")

    elif text in ["💰 شراء", "💸 بيع"]:
        if not is_available():
            await update.message.reply_text(MSG_NOT_AVAILABLE)
            return
        s = get_settings()
        is_buy = text == "💰 شراء"
        price = s["buy_price"] if is_buy else s["sell_price"]
        action_text = "شراء" if is_buy else "بيع"
        context.user_data.update({
            "order_type": "buy" if is_buy else "sell",
            "order_price": price,
            "is_offer": False,
            "awaiting_amount": True,
        })
        await update.message.reply_text(
            f"{'💰' if is_buy else '💸'} *{action_text} USDT*\n\n"
            f"💱 السعر الحالي: {price:,} جنيه للدولار\n\n"
            f"أدخل الكمية التي تريد {action_text}ها بالـ USDT:",
            parse_mode="Markdown"
        )

    elif text == "📢 تقديم عرض":
        if not is_available():
            await update.message.reply_text(MSG_NOT_AVAILABLE)
            return
        keyboard = InlineKeyboardMarkup([[
            InlineKeyboardButton("💰 شراء", callback_data="offer_buy"),
            InlineKeyboardButton("💸 بيع", callback_data="offer_sell"),
        ]])
        await update.message.reply_text("📢 *تقديم عرض*\n\nاختر نوع العملية:", reply_markup=keyboard, parse_mode="Markdown")

    elif text == "📡 الاتصال":
        if not is_available():
            await update.message.reply_text(MSG_NOT_AVAILABLE)
            return
        keyboard = InlineKeyboardMarkup([
            [InlineKeyboardButton("❓ استفسار", callback_data="contact_inquiry")],
            [InlineKeyboardButton("⚖️ تقديم منازعة", callback_data="contact_dispute")],
            [InlineKeyboardButton("🔹 أخرى", callback_data="contact_other")],
        ])
        await update.message.reply_text("📡 *الاتصال*\n\nاختر نوع طلبك:", reply_markup=keyboard, parse_mode="Markdown")

# ══════════════════════════════════════
# تقديم عرض
# ══════════════════════════════════════
async def handle_offer_type(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    is_buy = query.data == "offer_buy"
    context.user_data.update({
        "order_type": "buy" if is_buy else "sell",
        "is_offer": True,
        "negotiation_count": 0,
        "awaiting_amount": True,
    })
    action_text = "شراء" if is_buy else "بيع"
    await query.edit_message_text(f"أدخل الكمية التي ترغب في {action_text}ها بالـ USDT:")

# ══════════════════════════════════════
# إدخال الكمية
# ══════════════════════════════════════
async def handle_amount(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        amount = float(update.message.text.strip())
        if amount <= 0:
            raise ValueError
    except ValueError:
        await update.message.reply_text("⚠️ يرجى إدخال كمية صحيحة.")
        return

    s = get_settings()
    if not context.user_data.get("is_offer"):
        max_usdt = int(s["price_limit"] / s["buy_price"])
        if amount > min(s["available"], max_usdt):
            await update.message.reply_text("⚠️ الكمية المطلوبة تتجاوز المتاح.")
            return

    context.user_data["order_amount"] = amount
    context.user_data["awaiting_amount"] = False

    if context.user_data.get("is_offer"):
        context.user_data["awaiting_price"] = True
        action_text = "الشراء" if context.user_data["order_type"] == "buy" else "البيع"
        await update.message.reply_text(f"💱 اكتب سعر {action_text} للدولار الواحد بالجنيه:")
    else:
        price = context.user_data["order_price"]
        total = amount * price
        await update.message.reply_text(
            MSG_AMOUNT_CONFIRMED.format(amount=amount, price=price, total=total),
            parse_mode="Markdown"
        )
        await update.message.reply_text(MSG_ORDER_SENT)
        await send_order_to_admin(update, context)

# ══════════════════════════════════════
# إدخال السعر (عرض)
# ══════════════════════════════════════
async def handle_price(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        price = float(update.message.text.strip())
    except ValueError:
        await update.message.reply_text("⚠️ يرجى إدخال سعر صحيح.")
        return

    s = get_settings()
    is_buy = context.user_data["order_type"] == "buy"
    if is_buy and price <= s["buy_price"]:
        await update.message.reply_text(MSG_PRICE_REJECTED.format(condition="أعلى من", price=s["buy_price"]))
        return
    if not is_buy and price >= s["sell_price"]:
        await update.message.reply_text(MSG_PRICE_REJECTED.format(condition="أقل من", price=s["sell_price"]))
        return

    context.user_data["order_price"] = price
    context.user_data["awaiting_price"] = False
    amount = context.user_data["order_amount"]
    total = amount * price
    action_text = "شراء" if is_buy else "بيع"

    await update.message.reply_text(
        f"📋 *تفاصيل طلب {action_text}:*\n\n"
        f"🔹 الكمية: {amount} USDT\n"
        f"🔹 السعر: {price:,} جنيه للدولار\n"
        f"━━━━━━━━━━━━━━━━\n"
        f"📊 الإجمالي: {total:,} جنيه\n\n{MSG_ORDER_SENT}",
        parse_mode="Markdown"
    )
    await send_order_to_admin(update, context)

# ══════════════════════════════════════
# إرسال الطلب للأدمن
# ══════════════════════════════════════
async def send_order_to_admin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    user_db = get_user(user.id)
    user_data = user_db["current"] if user_db else {}
    is_buy = context.user_data["order_type"] == "buy"
    amount = context.user_data["order_amount"]
    price = context.user_data["order_price"]
    total = amount * price
    is_offer = context.user_data.get("is_offer", False)

    order_id = get_next_order_id("buy" if is_buy else "sell")
    save_order(order_id, {
        "user_id": user.id, "username": user.username or "",
        "type": "buy" if is_buy else "sell",
        "amount": amount, "price": price, "total": total, "is_offer": is_offer,
    })

    type_emoji = "🟢" if is_buy else "🔴"
    type_text = "يرغب في شراء USDT" if is_buy else "يرغب في بيع USDT"
    action_text = "شراء" if is_buy else "بيع"

    buttons = [[
        InlineKeyboardButton("✅ قبول", callback_data=f"accept_{order_id}"),
        InlineKeyboardButton("❌ رفض", callback_data=f"reject_{order_id}"),
    ]]
    if is_offer:
        buttons[0].insert(1, InlineKeyboardButton("🔄 عرض مضاد", callback_data=f"counter_{order_id}"))

    for admin_id in ADMINS:
        await context.bot.send_message(
            chat_id=admin_id,
            text=(
                f"🔔 طلب {action_text} جديد! | رقم الطلب: {order_id}\n"
                f"{type_emoji} العميل {type_text}\n\n"
                f"👤 الاسم: {user_data.get('name','')}\n"
                f"📱 معرف تيليغرام: @{user.username or 'غير متوفر'}\n"
                f"🏦 رقم الحساب: {user_data.get('bank','غير متوفر')}\n"
                f"💎 Binance ID: {user_data.get('binance','غير متوفر')}\n"
                f"📞 رقم الجوال: {user_data.get('phone','')}\n\n"
                f"💰 الكمية: {amount} USDT\n"
                f"💱 السعر: {price:,} جنيه\n"
                f"📊 الإجمالي: {total:,} جنيه"
            ),
            reply_markup=InlineKeyboardMarkup(buttons)
        )

# ══════════════════════════════════════
# بيانات الاستلام
# ══════════════════════════════════════
async def handle_receive_data(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    order_id = context.user_data.get(f"receive_data_{user_id}")
    if not order_id:
        return
    order = get_order(order_id)
    text = update.message.text.strip()
    update_order(order_id, {"receive_data": text, "status": "awaiting_verification"})
    user_data = get_user(user_id)["current"] if get_user(user_id) else {}
    is_buy = order["type"] == "buy"
    for admin_id in ADMINS:
        keyboard = InlineKeyboardMarkup([[
            InlineKeyboardButton("✅ مطابق", callback_data=f"match_{order_id}"),
            InlineKeyboardButton("❌ غير مطابق", callback_data=f"nomatch_{order_id}"),
        ]])
        type_emoji = "🟢" if is_buy else "🔴"
        type_text = "يرغب في شراء USDT" if is_buy else "يرغب في بيع USDT"
        await context.bot.send_message(
            chat_id=admin_id,
            text=(
                f"🔔 بيانات استلام | طلب رقم {order_id}\n"
                f"{type_emoji} العميل {type_text}\n\n"
                f"👤 الاسم: {user_data.get('name','')}\n"
                f"📱 @{update.effective_user.username or 'غير متوفر'}\n\n"
                f"📝 البيانات المدخلة:\n{text}"
            ),
            reply_markup=keyboard
        )
    del context.user_data[f"receive_data_{user_id}"]

# ══════════════════════════════════════
# الاتصال - Callbacks
# ══════════════════════════════════════
FAQ = {
    "faq_1": "اضغط زر 💰 شراء، أدخل الكمية، وحوّل المبلغ للحساب الذي سيظهر لك.",
    "faq_2": "اضغط زر 💸 بيع، أدخل الكمية، وحوّل USDT للمحفظة التي ستظهر لك.",
    "faq_3": "يتم تأكيد طلبك خلال 15 دقيقة كحد أقصى.",
    "faq_4": "اضغط زر 💹 السعر لمعرفة السعر الحالي.",
    "faq_5": "التحويل عبر بنـــكك أو Binance.",
    "faq_6": "تواصل مع المشغّل عبر زر 📡 الاتصال.",
    "faq_7": "نعم، جميع بياناتك خاصة ولا تُشارك مع أي طرف ثالث.",
    "faq_8": "اضغط زر 📢 تقديم عرض وأدخل السعر الذي تريده.",
}

async def handle_contact_cb(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    if query.data == "contact_inquiry":
        keyboard = InlineKeyboardMarkup([
            [InlineKeyboardButton(f"{i+1}️⃣ {list(FAQ.values())[i][:30]}...", callback_data=f"faq_{i+1}")]
            for i in range(len(FAQ))
        ] + [[InlineKeyboardButton("💬 تواصل مع المشغّل", callback_data="faq_live")]])
        await query.edit_message_text("❓ *الأسئلة الشائعة*\n\nاختر سؤالك:", reply_markup=keyboard, parse_mode="Markdown")

    elif query.data == "contact_dispute":
        orders = get_user_completed_orders(query.from_user.id)
        if not orders:
            await query.edit_message_text("⚠️ لا توجد طلبات مكتملة.")
            return
        from datetime import datetime
        buttons = []
        for o in orders:
            dt = datetime.fromisoformat(o["created_at"]).strftime("%Y/%m/%d - %H:%M")
            t = "شراء" if o["type"] == "buy" else "بيع"
            e = "🟢" if o["type"] == "buy" else "🔴"
            buttons.append([InlineKeyboardButton(
                f"{e} {t} | {o['amount']} USDT | {o['total']:,} جنيه | {dt}",
                callback_data=f"dispute_{o['id']}"
            )])
        await query.edit_message_text("⚖️ اختر الطلب:", reply_markup=InlineKeyboardMarkup(buttons))

    elif query.data == "contact_other":
        keyboard = InlineKeyboardMarkup([
            [InlineKeyboardButton("📝 تحديث البيانات", callback_data="other_update")],
            [InlineKeyboardButton("📢 قناة الدعم", callback_data="other_support")],
            [InlineKeyboardButton("💡 كتابة مقترح", callback_data="other_suggest")],
        ])
        await query.edit_message_text("🔹 *أخرى*", reply_markup=keyboard, parse_mode="Markdown")

async def handle_faq_cb(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    key = query.data
    faq_keys = list(FAQ.keys())
    idx = int(key.split("_")[1]) - 1
    if 0 <= idx < len(faq_keys):
        await query.edit_message_text(f"❓ {FAQ[faq_keys[idx]]}")
    elif key == "faq_live":
        await query.edit_message_text("💬 تم تحويلك للتحدث مع المشغّل.\nاكتب استفسارك:")
        for admin_id in ADMINS:
            await context.bot.send_message(
                admin_id,
                f"🔔 طلب دعم مباشر!\n👤 @{query.from_user.username}\nID: {query.from_user.id}"
            )

async def handle_other_cb(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    if query.data == "other_update":
        user_data = get_user(query.from_user.id)
        d = user_data["current"] if user_data else {}
        await query.edit_message_text(
            f"📝 *بياناتك الحالية:*\n\n"
            f"👤 الاسم: {d.get('name','')}\n"
            f"🏦 رقم الحساب: {d.get('bank','غير متوفر')}\n"
            f"💎 Binance ID: {d.get('binance','غير متوفر')}\n"
            f"📞 رقم الجوال: {d.get('phone','')}\n\n"
            f"اكتب /start لإعادة التسجيل وتحديث بياناتك.",
            parse_mode="Markdown"
        )
    elif query.data == "other_support":
        await query.edit_message_text("📢 *قناة الدعم*\n\n👉 [لينك القناة]", parse_mode="Markdown")
    elif query.data == "other_suggest":
        context.user_data["awaiting_suggest"] = True
        await query.edit_message_text("💡 قم بكتابة مقترحك:")

async def handle_suggest_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    suggest = update.message.text
    context.user_data["awaiting_suggest"] = False
    await update.message.reply_text("✅ شكراً! تم إرسال مقترحك.")
    from datetime import datetime
    try:
        await context.bot.send_message(
            chat_id=CHANNEL_SUGGESTIONS,
            text=(
                f"💡 *مقترح جديد!*\n\n"
                f"👤 @{user.username or 'غير متوفر'}\n"
                f"🆔 {user.id}\n"
                f"📝 {suggest}\n"
                f"⏰ {datetime.now().strftime('%Y/%m/%d - %H:%M')}"
            ),
            parse_mode="Markdown"
        )
    except Exception:
        pass

# ══════════════════════════════════════
# المنازعة
# ══════════════════════════════════════
async def handle_dispute_select(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    order_id = int(query.data.split("_")[1])
    context.user_data["dispute_order"] = order_id
    context.user_data["awaiting_dispute_desc"] = True
    await query.edit_message_text("📝 اكتب وصفاً تفصيلياً لمشكلتك:")

async def handle_dispute_desc_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["dispute_desc"] = update.message.text
    context.user_data["awaiting_dispute_desc"] = False
    context.user_data["awaiting_dispute_docs"] = True
    await update.message.reply_text("📎 أرفق المستندات الداعمة:\n⚠️ الإرفاق إلزامي")

async def handle_dispute_docs(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.user_data.get("awaiting_dispute_docs"):
        return
    photo = update.message.photo[-1] if update.message.photo else None
    if not photo:
        await update.message.reply_text("⚠️ يرجى إرفاق صورة.")
        return
    order_id = context.user_data.get("dispute_order")
    desc = context.user_data.get("dispute_desc", "")
    user = update.effective_user
    user_data = get_user(user.id)["current"] if get_user(user.id) else {}
    context.user_data["awaiting_dispute_docs"] = False
    await update.message.reply_text("✅ تم إرسال منازعتك، سيتم مراجعتها قريباً.")
    for admin_id in ADMINS:
        keyboard = InlineKeyboardMarkup([[
            InlineKeyboardButton("✅ قبول المنازعة", callback_data=f"dispute_accept_{order_id}"),
            InlineKeyboardButton("❌ رفض", callback_data=f"dispute_reject_{order_id}"),
        ]])
        await context.bot.send_photo(
            chat_id=admin_id, photo=photo.file_id,
            caption=(
                f"⚖️ منازعة جديدة! | طلب {order_id}\n\n"
                f"👤 {user_data.get('name','')}\n"
                f"📱 @{user.username or 'غير متوفر'}\n"
                f"📝 {desc}"
            ),
            reply_markup=keyboard
        )

async def handle_dispute_response(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    parts = query.data.split("_")
    action = parts[1]
    order_id = int(parts[2])
    order = get_order(order_id)
    if action == "accept":
        await query.edit_message_caption(f"✅ تم قبول المنازعة للطلب {order_id}")
        await context.bot.send_message(order["user_id"], "✅ تم قبول منازعتك وسيتم التواصل معك قريباً.")
    else:
        await query.edit_message_caption(f"❌ تم رفض المنازعة للطلب {order_id}")
        await context.bot.send_message(
            order["user_id"],
            "❌ تم رفض منازعتك.\nتم التحقق من المعاملة وهي صحيحة.\nفي حال الاعتراض تواصل مع قناة الدعم:\n[لينك القناة]"
        )

# ══════════════════════════════════════
# التشغيل
# ══════════════════════════════════════
def main():
    app = Application.builder().token(BOT_TOKEN).build()

    # محادثة التسجيل
    conv = ConversationHandler(
        entry_points=[CommandHandler("start", start)],
        states={
            AGREE_TERMS: [CallbackQueryHandler(handle_agree, pattern="^(agree|disagree)$")],
            REG_NAME:    [MessageHandler(filters.TEXT & ~filters.COMMAND, reg_name)],
            REG_BANK:    [MessageHandler(filters.TEXT & ~filters.COMMAND, reg_bank)],
            REG_BINANCE: [MessageHandler(filters.TEXT & ~filters.COMMAND, reg_binance)],
            REG_PHONE:   [MessageHandler(filters.TEXT & ~filters.COMMAND, reg_phone)],
            REG_SHARE:   [MessageHandler(filters.CONTACT, reg_share)],
        },
        fallbacks=[CommandHandler("start", start)],
    )

    # محادثة لوحة الأدمن
    admin_conv = ConversationHandler(
        entry_points=[CommandHandler("admin", admin_panel)],
        states={
            EDIT_BUY_PRICE:    [MessageHandler(filters.TEXT & ~filters.COMMAND, save_buy_price)],
            EDIT_SELL_PRICE:   [MessageHandler(filters.TEXT & ~filters.COMMAND, save_sell_price)],
            EDIT_AVAILABLE:    [MessageHandler(filters.TEXT & ~filters.COMMAND, save_available)],
            EDIT_REQUESTED:    [MessageHandler(filters.TEXT & ~filters.COMMAND, save_requested)],
            EDIT_PRICE_LIMIT:  [MessageHandler(filters.TEXT & ~filters.COMMAND, save_price_limit)],
            EDIT_HOW_TO_USE:   [MessageHandler(filters.TEXT & ~filters.COMMAND, save_how_to_use)],
            EDIT_TERMS:        [MessageHandler(filters.TEXT & ~filters.COMMAND, save_terms)],
            EDIT_SCHEDULE:     [MessageHandler(filters.TEXT & ~filters.COMMAND, save_day_schedule)],
            EDIT_BALANCE:      [MessageHandler(filters.TEXT & ~filters.COMMAND, save_balance)],
            EDIT_BALANCE_MIN:  [MessageHandler(filters.TEXT & ~filters.COMMAND, save_balance_min)],
            EDIT_ADMIN_BANK:   [MessageHandler(filters.TEXT & ~filters.COMMAND, save_admin_bank)],
            EDIT_ADMIN_BINANCE:[MessageHandler(filters.TEXT & ~filters.COMMAND, save_admin_binance)],
            ADD_ADMIN:         [MessageHandler(filters.TEXT & ~filters.COMMAND, save_add_admin)],
        },
        fallbacks=[CommandHandler("admin", admin_panel)],
    )

    app.add_handler(conv)
    app.add_handler(admin_conv)

    # Callbacks
    app.add_handler(CallbackQueryHandler(handle_offer_type,        pattern="^offer_(buy|sell)$"))
    app.add_handler(CallbackQueryHandler(handle_accept_order,      pattern="^accept_\\d+$"))
    app.add_handler(CallbackQueryHandler(handle_reject_order,      pattern="^reject_\\d+$"))
    app.add_handler(CallbackQueryHandler(handle_counter_start,     pattern="^counter_\\d+$"))
    app.add_handler(CallbackQueryHandler(handle_counter_response,  pattern="^counter_(accept|reject)_\\d+$"))
    app.add_handler(CallbackQueryHandler(handle_paid,              pattern="^paid_\\d+$"))
    app.add_handler(CallbackQueryHandler(handle_confirm_receipt,   pattern="^confirm_\\d+$"))
    app.add_handler(CallbackQueryHandler(handle_match,             pattern="^(match|nomatch)_\\d+$"))
    app.add_handler(CallbackQueryHandler(handle_wait_time,         pattern="^wait_\\d+_\\d+$"))
    app.add_handler(CallbackQueryHandler(handle_done,              pattern="^done_\\d+$"))
    app.add_handler(CallbackQueryHandler(handle_rating,            pattern="^rate_\\d+_\\d+$"))
    app.add_handler(CallbackQueryHandler(handle_skip_review,       pattern="^skip_review_\\d+$"))
    app.add_handler(CallbackQueryHandler(handle_fraud,             pattern="^(fraud_fake|fraud_old|fraud_diff|violation_comment)_\\d+$"))
    app.add_handler(CallbackQueryHandler(handle_violation_response,pattern="^vio_(agree|disagree|back)_\\d+$"))
    app.add_handler(CallbackQueryHandler(handle_wrong_transfer,    pattern="^wrongtransfer_(yes|no)_\\d+$"))
    app.add_handler(CallbackQueryHandler(handle_ban_user,          pattern="^ban_"))
    app.add_handler(CallbackQueryHandler(handle_contact_cb,        pattern="^contact_"))
    app.add_handler(CallbackQueryHandler(handle_faq_cb,            pattern="^faq_"))
    app.add_handler(CallbackQueryHandler(handle_other_cb,          pattern="^other_"))
    app.add_handler(CallbackQueryHandler(handle_dispute_select,    pattern="^dispute_\\d+$"))
    app.add_handler(CallbackQueryHandler(handle_dispute_response,  pattern="^dispute_(accept|reject)_\\d+$"))
    app.add_handler(CallbackQueryHandler(toggle_availability,      pattern="^admin_toggle$"))
    app.add_handler(CallbackQueryHandler(admin_prices,             pattern="^admin_prices$"))
    app.add_handler(CallbackQueryHandler(edit_buy_price,           pattern="^edit_buy_price$"))
    app.add_handler(CallbackQueryHandler(edit_sell_price,          pattern="^edit_sell_price$"))
    app.add_handler(CallbackQueryHandler(admin_inventory,          pattern="^admin_inventory$"))
    app.add_handler(CallbackQueryHandler(edit_available,           pattern="^edit_available$"))
    app.add_handler(CallbackQueryHandler(edit_requested,           pattern="^edit_requested$"))
    app.add_handler(CallbackQueryHandler(edit_price_limit,         pattern="^edit_price_limit$"))
    app.add_handler(CallbackQueryHandler(admin_texts,              pattern="^admin_texts$"))
    app.add_handler(CallbackQueryHandler(edit_how_to_use,          pattern="^edit_how_to_use$"))
    app.add_handler(CallbackQueryHandler(edit_terms,               pattern="^edit_terms$"))
    app.add_handler(CallbackQueryHandler(admin_schedule,           pattern="^admin_schedule$"))
    app.add_handler(CallbackQueryHandler(edit_day_schedule,        pattern="^edit_day_"))
    app.add_handler(CallbackQueryHandler(admin_balance,            pattern="^admin_balance$"))
    app.add_handler(CallbackQueryHandler(edit_balance,             pattern="^edit_balance$"))
    app.add_handler(CallbackQueryHandler(edit_balance_min,         pattern="^edit_balance_min$"))
    app.add_handler(CallbackQueryHandler(admin_accounts,           pattern="^admin_accounts$"))
    app.add_handler(CallbackQueryHandler(edit_admin_bank,          pattern="^edit_admin_bank$"))
    app.add_handler(CallbackQueryHandler(edit_admin_binance,       pattern="^edit_admin_binance$"))
    app.add_handler(CallbackQueryHandler(admin_admins,             pattern="^admin_admins$"))
    app.add_handler(CallbackQueryHandler(add_admin,                pattern="^add_admin$"))
    app.add_handler(CallbackQueryHandler(remove_admin,             pattern="^remove_admin$"))
    app.add_handler(CallbackQueryHandler(confirm_remove_admin,     pattern="^del_admin_\\d+$"))

    # رسائل عامة
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))
    app.add_handler(MessageHandler(filters.PHOTO, handle_text))

    print("✅ البوت شغّال...")
    app.run_polling(drop_pending_updates=True)

if __name__ == "__main__":
    main()
