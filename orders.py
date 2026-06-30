"""
نظام إدارة الطلبات الكامل
قبول / رفض / عرض مضاد / الإيصالات / كشف الاحتيال
"""

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes
from database import *
from messages import *
from config import *
from datetime import datetime, timedelta
import asyncio

# ══════════════════════════════════════
# قبول الطلب من الأدمن
# ══════════════════════════════════════
async def handle_accept_order(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    order_id = int(query.data.split("_")[1])
    order = get_order(order_id)
    if not order:
        await query.edit_message_text("⚠️ الطلب غير موجود.")
        return

    update_order(order_id, {"status": "accepted", "admin_id": query.from_user.id})
    s = get_settings()
    admin_name = ADMINS.get(query.from_user.id, "الأدمن")
    user_data = get_user(order["user_id"])["current"]
    is_buy = order["type"] == "buy"

    await query.edit_message_text(f"✅ تم قبول الطلب {order_id}")

    if is_buy:
        # العميل يدفع جنيه ← بيانات التحويل البنكي
        msg = (
            f"✅ *تم قبول طلبك بنجاح!*\n\n"
            f"يرجى تحويل المبلغ التالي إلى:\n"
            f"🏦 بنـــكك\n"
            f"🔢 رقم الحساب: `{s.get('admin_bank', 'XXXXXXX')}`\n"
            f"👤 الاسم: {admin_name}\n"
            f"💰 المبلغ: {order['total']:,} جنيه\n\n"
            f"⚠️ يرجى كتابة التعليق التالي حرفياً:\n"
            f"_من {user_data['name']} إلى {admin_name} مقابل خدمة مستلمة_\n\n"
            f"⏰ يجب إتمام السداد خلال 15 دقيقة"
        )
    else:
        # العميل يدفع USDT ← بيانات محفظة Binance
        msg = (
            f"✅ *تم قبول طلبك بنجاح!*\n\n"
            f"يرجى تحويل المبلغ عبر Binance إلى:\n"
            f"🔢 رقم المحفظة: `{s.get('admin_binance', 'XXXXXXXXX')}`\n"
            f"👤 الاسم المستعار: {s.get('admin_binance_name', 'XXXXX')}\n"
            f"💰 الكمية: {order['amount']} USDT\n\n"
            f"⏰ يجب إتمام السداد خلال 15 دقيقة"
        )

    keyboard = InlineKeyboardMarkup([[
        InlineKeyboardButton("✅ تم الدفع", callback_data=f"paid_{order_id}")
    ]])

    await context.bot.send_message(
        chat_id=order["user_id"],
        text=msg,
        reply_markup=keyboard,
        parse_mode="Markdown"
    )

    # بدء مؤقت الطلب
    context.job_queue.run_once(
        order_timeout,
        ORDER_TIMEOUT * 60,
        data={"order_id": order_id, "user_id": order["user_id"]},
        name=f"timeout_{order_id}"
    )

# ══════════════════════════════════════
# رفض الطلب من الأدمن
# ══════════════════════════════════════
async def handle_reject_order(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    order_id = int(query.data.split("_")[1])
    order = get_order(order_id)
    if not order:
        return

    update_order(order_id, {"status": "rejected"})
    await query.edit_message_text(f"❌ تم رفض الطلب {order_id}")
    await context.bot.send_message(
        chat_id=order["user_id"],
        text=MSG_ORDER_REJECTED
    )

# ══════════════════════════════════════
# عرض مضاد من الأدمن
# ══════════════════════════════════════
async def handle_counter_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    order_id = int(query.data.split("_")[1])
    context.user_data[f"counter_order_{query.from_user.id}"] = order_id
    await query.edit_message_text(f"🔄 اكتب السعر المضاد للطلب {order_id}:")
    return "WAITING_COUNTER"

async def handle_counter_price(update: Update, context: ContextTypes.DEFAULT_TYPE):
    admin_id = update.effective_user.id
    order_id = context.user_data.get(f"counter_order_{admin_id}")
    if not order_id:
        return

    try:
        counter_price = float(update.message.text.strip())
    except ValueError:
        await update.message.reply_text("⚠️ يرجى إدخال سعر صحيح.")
        return

    order = get_order(order_id)
    if not order:
        return

    amount = order["amount"]
    total = amount * counter_price
    update_order(order_id, {"counter_price": counter_price, "status": "counter_offered"})

    keyboard = InlineKeyboardMarkup([[
        InlineKeyboardButton("✅ موافق", callback_data=f"counter_accept_{order_id}"),
        InlineKeyboardButton("❌ رفض", callback_data=f"counter_reject_{order_id}"),
    ]])

    action_text = "الشراء" if order["type"] == "buy" else "البيع"
    await context.bot.send_message(
        chat_id=order["user_id"],
        text=(
            f"📢 *عرض مضاد من المشغّل*\n\n"
            f"🔹 الكمية: {amount} USDT\n"
            f"🔹 السعر المقترح: {counter_price:,} جنيه للدولار\n"
            f"━━━━━━━━━━━━━━━━\n"
            f"📊 الإجمالي: {total:,} جنيه"
        ),
        reply_markup=keyboard,
        parse_mode="Markdown"
    )
    await update.message.reply_text(f"✅ تم إرسال العرض المضاد للطلب {order_id}")

# ══════════════════════════════════════
# رد العميل على العرض المضاد
# ══════════════════════════════════════
async def handle_counter_response(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    parts = query.data.split("_")
    action = parts[1]
    order_id = int(parts[2])
    order = get_order(order_id)

    if action == "accept":
        # وافق على العرض المضاد
        new_price = order["counter_price"]
        new_total = order["amount"] * new_price
        update_order(order_id, {"price": new_price, "total": new_total, "status": "accepted"})
        await query.edit_message_text(
            f"✅ *تم قبول العرض!*\n\n"
            f"🔹 الكمية: {order['amount']} USDT\n"
            f"🔹 السعر: {new_price:,} جنيه\n"
            f"📊 الإجمالي: {new_total:,} جنيه\n\n"
            f"⏳ جارٍ معالجة طلبك...",
            parse_mode="Markdown"
        )
        # أبلغ الأدمن
        for admin_id in ADMINS:
            await context.bot.send_message(
                admin_id,
                f"✅ العميل وافق على العرض المضاد للطلب {order_id}\nالسعر الجديد: {new_price:,} جنيه"
            )

    elif action == "reject":
        # رفض — تحقق من عدد المحاولات
        count = order.get("negotiation_count", 0) + 1
        if count >= MAX_NEGOTIATION:
            update_order(order_id, {"status": "cancelled"})
            await query.edit_message_text(MSG_MAX_NEGOTIATION)
            return

        update_order(order_id, {"negotiation_count": count, "status": "negotiating"})
        await query.edit_message_text(
            f"أدخل السعر الذي تريده:\n_(المحاولة {count} من {MAX_NEGOTIATION})_",
            parse_mode="Markdown"
        )
        context.user_data[f"negotiating_{query.from_user.id}"] = order_id

# ══════════════════════════════════════
# العميل يدخل سعر جديد بعد الرفض
# ══════════════════════════════════════
async def handle_new_offer_price(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    order_id = context.user_data.get(f"negotiating_{user_id}")
    if not order_id:
        return False

    try:
        new_price = float(update.message.text.strip())
    except ValueError:
        await update.message.reply_text("⚠️ يرجى إدخال سعر صحيح.")
        return True

    order = get_order(order_id)
    s = get_settings()
    is_buy = order["type"] == "buy"

    if is_buy and new_price <= s["buy_price"]:
        await update.message.reply_text(MSG_PRICE_REJECTED.format(condition="أعلى من", price=s["buy_price"]))
        return True
    if not is_buy and new_price >= s["sell_price"]:
        await update.message.reply_text(MSG_PRICE_REJECTED.format(condition="أقل من", price=s["sell_price"]))
        return True

    update_order(order_id, {"price": new_price, "total": order["amount"] * new_price})
    new_total = order["amount"] * new_price
    action_text = "شراء" if is_buy else "بيع"

    for admin_id in ADMINS:
        buttons = [
            [
                InlineKeyboardButton("✅ قبول", callback_data=f"accept_{order_id}"),
                InlineKeyboardButton("🔄 عرض مضاد", callback_data=f"counter_{order_id}"),
                InlineKeyboardButton("❌ رفض", callback_data=f"reject_{order_id}"),
            ]
        ]
        await context.bot.send_message(
            chat_id=admin_id,
            text=(
                f"🔄 عرض جديد | طلب {order_id}\n"
                f"💰 الكمية: {order['amount']} USDT\n"
                f"💱 السعر الجديد: {new_price:,} جنيه\n"
                f"📊 الإجمالي: {new_total:,} جنيه"
            ),
            reply_markup=InlineKeyboardMarkup(buttons)
        )
    await update.message.reply_text("✅ تم إرسال عرضك الجديد، الرجاء الانتظار...")
    del context.user_data[f"negotiating_{user_id}"]
    return True

# ══════════════════════════════════════
# العميل يضغط "تم الدفع" ← يرفع الإيصال
# ══════════════════════════════════════
async def handle_paid(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    order_id = int(query.data.split("_")[1])
    update_order(order_id, {"status": "awaiting_receipt"})
    context.user_data["awaiting_receipt_order"] = order_id
    await query.edit_message_text("📎 يرجى إرفاق صورة إيصال الدفع:")

async def handle_receipt_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    order_id = context.user_data.get("awaiting_receipt_order")
    if not order_id:
        return

    order = get_order(order_id)
    if not order or order["status"] != "awaiting_receipt":
        return

    photo = update.message.photo[-1] if update.message.photo else None
    if not photo:
        await update.message.reply_text("⚠️ يرجى إرسال صورة واضحة للإيصال.")
        return

    update_order(order_id, {"receipt_file_id": photo.file_id, "status": "receipt_received"})
    await update.message.reply_text("✅ تم استلام الإيصال، جارٍ المراجعة...")

    user_data = get_user(user_id)["current"]
    is_buy = order["type"] == "buy"
    type_emoji = "🟢" if is_buy else "🔴"
    type_text = "يرغب في شراء USDT" if is_buy else "يرغب في بيع USDT"

    # أرسل للأدمن مع خيارات التحقق من الاحتيال
    for admin_id in ADMINS:
        keyboard = InlineKeyboardMarkup([
            [
                InlineKeyboardButton("✅ تأكيد الاستلام", callback_data=f"confirm_{order_id}"),
                InlineKeyboardButton("❌ رفض", callback_data=f"reject_receipt_{order_id}"),
            ],
            [
                InlineKeyboardButton("🚨 إيصال مزور", callback_data=f"fraud_fake_{order_id}"),
                InlineKeyboardButton("📅 إيصال قديم", callback_data=f"fraud_old_{order_id}"),
            ],
            [
                InlineKeyboardButton("👤 حساب مختلف", callback_data=f"fraud_diff_{order_id}"),
                InlineKeyboardButton("💬 بدون تعليق", callback_data=f"violation_comment_{order_id}"),
            ],
        ])

        await context.bot.send_photo(
            chat_id=admin_id,
            photo=photo.file_id,
            caption=(
                f"🔔 إشعار دفع | طلب رقم {order_id}\n"
                f"{type_emoji} العميل {type_text}\n\n"
                f"👤 الاسم: {user_data.get('name', '')}\n"
                f"📱 معرف تيليغرام: @{update.effective_user.username or 'غير متوفر'}\n"
                f"🏦 رقم الحساب: {user_data.get('bank', 'غير متوفر')}\n"
                f"💎 Binance ID: {user_data.get('binance', 'غير متوفر')}\n"
                f"📞 رقم الجوال: {user_data.get('phone', '')}\n\n"
                f"💰 الكمية: {order['amount']} USDT\n"
                f"💱 السعر: {order['price']:,} جنيه\n"
                f"📊 الإجمالي: {order['total']:,} جنيه"
            ),
            reply_markup=keyboard
        )

# ══════════════════════════════════════
# تأكيد الاستلام من الأدمن
# ══════════════════════════════════════
async def handle_confirm_receipt(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    order_id = int(query.data.split("_")[1])
    order = get_order(order_id)
    update_order(order_id, {"status": "confirmed"})
    await query.edit_message_caption(f"✅ تم تأكيد استلام الإيصال للطلب {order_id}")

    is_buy = order["type"] == "buy"
    msg = MSG_ENTER_RECEIVE_USDT if is_buy else MSG_ENTER_RECEIVE_SDG
    await context.bot.send_message(chat_id=order["user_id"], text=msg)
    context.user_data[f"receive_data_{order['user_id']}"] = order_id

# ══════════════════════════════════════
# العميل يدخل بيانات الاستلام
# ══════════════════════════════════════
async def handle_receive_data(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    order_id = context.user_data.get(f"receive_data_{user_id}")
    if not order_id:
        return False

    order = get_order(order_id)
    text = update.message.text.strip()
    update_order(order_id, {"receive_data": text, "status": "awaiting_verification"})

    user_data = get_user(user_id)["current"]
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
                f"👤 الاسم: {user_data.get('name', '')}\n"
                f"📱 معرف تيليغرام: @{update.effective_user.username or 'غير متوفر'}\n\n"
                f"📝 البيانات المدخلة:\n{text}"
            ),
            reply_markup=keyboard
        )
    del context.user_data[f"receive_data_{user_id}"]
    return True

# ══════════════════════════════════════
# التحقق من المطابقة
# ══════════════════════════════════════
async def handle_match(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    parts = query.data.split("_")
    action = parts[0]
    order_id = int(parts[1])
    order = get_order(order_id)

    if action == "match":
        # اختر مدة الانتظار
        keyboard = InlineKeyboardMarkup([[
            InlineKeyboardButton("10 دقائق", callback_data=f"wait_10_{order_id}"),
            InlineKeyboardButton("15 دقيقة", callback_data=f"wait_15_{order_id}"),
        ], [
            InlineKeyboardButton("26 دقيقة", callback_data=f"wait_26_{order_id}"),
            InlineKeyboardButton("54 دقيقة", callback_data=f"wait_54_{order_id}"),
        ]])
        await query.edit_message_text(f"✅ البيانات مطابقة\nحدد مدة الانتظار:", reply_markup=keyboard)

    else:
        # غير مطابق
        await query.edit_message_text(f"❌ تم إخطار العميل بعدم المطابقة")
        await context.bot.send_message(
            chat_id=order["user_id"],
            text=MSG_DATA_MISMATCH
        )
        context.user_data[f"receive_data_{order['user_id']}"] = order_id

# ══════════════════════════════════════
# تحديد مدة الانتظار
# ══════════════════════════════════════
async def handle_wait_time(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    parts = query.data.split("_")
    minutes = int(parts[1])
    order_id = int(parts[2])
    order = get_order(order_id)

    update_order(order_id, {"wait_minutes": minutes, "status": "processing"})
    await query.edit_message_text(f"✅ تم تحديد مدة الانتظار: {minutes} دقيقة للطلب {order_id}")

    is_buy = order["type"] == "buy"
    amount = order["amount"]
    total = order["total"]

    if is_buy:
        msg = f"⏰ سيتم إيداع {amount} USDT في محفظتك خلال {minutes} دقيقة"
    else:
        msg = f"⏰ سيتم إيداع {total:,} جنيه في حسابك خلال {minutes} دقيقة"

    await context.bot.send_message(chat_id=order["user_id"], text=msg)

    # تنبيه لما يفضل 10 دقائق
    if minutes > 10:
        context.job_queue.run_once(
            remind_admin,
            (minutes - 10) * 60,
            data={"order_id": order_id, "admin_id": query.from_user.id},
            name=f"remind_{order_id}"
        )

# ══════════════════════════════════════
# تنبيه الأدمن قبل 10 دقائق
# ══════════════════════════════════════
async def remind_admin(context: ContextTypes.DEFAULT_TYPE):
    data = context.job.data
    order = get_order(data["order_id"])
    if not order:
        return

    keyboard = InlineKeyboardMarkup([[
        InlineKeyboardButton("✅ تم السداد", callback_data=f"done_{data['order_id']}"),
        InlineKeyboardButton("⚠️ مشكلة فنية", callback_data=f"tech_{data['order_id']}"),
    ]])

    await context.bot.send_message(
        chat_id=data["admin_id"],
        text=(
            f"⚠️ تنبيه! تبقى 10 دقائق على انتهاء مهلة طلب:\n"
            f"📋 رقم الطلب: {data['order_id']}\n"
            f"💰 {order['amount']} USDT\n"
            f"📊 {order['total']:,} جنيه"
        ),
        reply_markup=keyboard
    )

# ══════════════════════════════════════
# تم السداد - الأدمن يرفع الإيصال
# ══════════════════════════════════════
async def handle_done(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    order_id = int(query.data.split("_")[1])
    context.user_data[f"admin_receipt_{query.from_user.id}"] = order_id
    await query.edit_message_text(f"📎 أرفق صورة إيصال السداد للطلب {order_id}:")

async def handle_admin_receipt(update: Update, context: ContextTypes.DEFAULT_TYPE):
    admin_id = update.effective_user.id
    order_id = context.user_data.get(f"admin_receipt_{admin_id}")
    if not order_id:
        return False

    photo = update.message.photo[-1] if update.message.photo else None
    if not photo:
        return False

    order = get_order(order_id)
    update_order(order_id, {"status": "completed", "completed_at": datetime.now().isoformat()})

    # أرسل للعميل
    await context.bot.send_photo(
        chat_id=order["user_id"],
        photo=photo.file_id,
        caption=MSG_ORDER_COMPLETED.format(
            order_id=order_id,
            amount=order["amount"],
            price=order["price"],
            total=order["total"]
        )
    )

    # اطلب التقييم
    keyboard = InlineKeyboardMarkup([[
        InlineKeyboardButton("⭐", callback_data=f"rate_1_{order_id}"),
        InlineKeyboardButton("⭐⭐", callback_data=f"rate_2_{order_id}"),
        InlineKeyboardButton("⭐⭐⭐", callback_data=f"rate_3_{order_id}"),
        InlineKeyboardButton("⭐⭐⭐⭐", callback_data=f"rate_4_{order_id}"),
        InlineKeyboardButton("⭐⭐⭐⭐⭐", callback_data=f"rate_5_{order_id}"),
    ]])
    await context.bot.send_message(
        chat_id=order["user_id"],
        text=MSG_RATE,
        reply_markup=keyboard
    )

    del context.user_data[f"admin_receipt_{admin_id}"]
    await update.message.reply_text(f"✅ تم إكمال الطلب {order_id}")

    # نشر في قناة الطلبات (بدون اسم التاجر افتراضياً)
    await publish_completed_order(context, order_id, order, admin_id)
    return True

# ══════════════════════════════════════
# التقييم
# ══════════════════════════════════════
async def handle_rating(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    parts = query.data.split("_")
    stars = int(parts[1])
    order_id = int(parts[2])
    update_order(order_id, {"rating": stars})
    context.user_data[f"rating_order_{query.from_user.id}"] = order_id

    stars_text = "⭐" * stars
    await query.edit_message_text(
        f"شكراً على تقييمك {stars_text}\n\n"
        f"💬 اكتب تعليقك ومقترحاتك:\n_(أو اضغط تخطي)_",
        parse_mode="Markdown"
    )
    keyboard = InlineKeyboardMarkup([[
        InlineKeyboardButton("⏭️ تخطي", callback_data=f"skip_review_{order_id}")
    ]])
    await query.message.reply_markup(keyboard)

async def handle_review_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    order_id = context.user_data.get(f"rating_order_{user_id}")
    if not order_id:
        return False

    review = update.message.text
    order = get_order(order_id)
    update_order(order_id, {"review": review})
    await update.message.reply_text("✅ شكراً على تقييمك!")

    # نشر التقييم في القناة
    await publish_review(context, order_id, order, review)
    del context.user_data[f"rating_order_{user_id}"]
    return True

async def handle_skip_review(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    await query.edit_message_text("✅ شكراً على تقييمك!")

# ══════════════════════════════════════
# نشر الطلب المكتمل في القناة
# ══════════════════════════════════════
async def publish_completed_order(context, order_id, order, admin_id):
    from config import CHANNEL_COMPLETED, ADMINS
    admin_name = ADMINS.get(admin_id, "")
    type_text = "🟢 شراء" if order["type"] == "buy" else "🔴 بيع"
    stars = order.get("rating", 0)
    stars_text = "⭐" * stars if stars else "لم يُقيَّم بعد"
    review = order.get("review", "")

    msg = (
        f"✅ *طلب مكتمل!*\n\n"
        f"📋 نوع العملية: {type_text}\n"
        f"💰 المبلغ: {order['amount']} USDT\n"
        f"💵 الدفعية: {order['total']:,} جنيه\n"
    )
    if admin_name:
        msg += f"👤 التاجر: {admin_name}\n"
    msg += f"⭐ التقييم: {stars_text}\n"
    if review:
        msg += f"💬 التعليق: {review}\n"

    try:
        await context.bot.send_message(
            chat_id=CHANNEL_COMPLETED,
            text=msg,
            parse_mode="Markdown"
        )
    except Exception as e:
        pass

async def publish_review(context, order_id, order, review):
    from config import CHANNEL_COMPLETED
    stars = order.get("rating", 0)
    stars_text = "⭐" * stars if stars else ""
    try:
        await context.bot.send_message(
            chat_id=CHANNEL_COMPLETED,
            text=f"💬 *تقييم جديد للطلب {order_id}*\n{stars_text}\n{review}",
            parse_mode="Markdown"
        )
    except Exception:
        pass

# ══════════════════════════════════════
# كشف الاحتيال
# ══════════════════════════════════════
FRAUD_REASONS = {
    "fraud_fake": "إيصال مزور",
    "fraud_old": "إيصال بتاريخ قديم",
    "fraud_diff": "تحويل من حساب مختلف",
    "violation_comment": "تحويل بدون التعليق الإلزامي",
}

async def handle_fraud(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    parts = query.data.split("_", 2)
    fraud_key = "_".join(parts[:2])
    order_id = int(parts[2])
    order = get_order(order_id)
    reason = FRAUD_REASONS.get(fraud_key, "مخالفة")
    is_violation = fraud_key == "violation_comment" or fraud_key == "fraud_diff"

    await query.edit_message_caption(
        f"⚠️ تم تسجيل: {reason} للطلب {order_id}\n"
        f"سيتم إخطار العميل."
    )

    if is_violation:
        # مخالفة شرط ← رسالة مع موافق/غير موافق
        keyboard = InlineKeyboardMarkup([[
            InlineKeyboardButton("✅ موافق", callback_data=f"vio_agree_{order_id}"),
            InlineKeyboardButton("❌ غير موافق", callback_data=f"vio_disagree_{order_id}"),
        ]])
        msg = MSG_VIOLATION_DIFF_ACCOUNT if fraud_key == "fraud_diff" else MSG_VIOLATION_NO_COMMENT
        await context.bot.send_message(
            chat_id=order["user_id"],
            text=msg,
            reply_markup=keyboard
        )
    else:
        # احتيال ← إشعار للأدمن أولاً ثم رفض
        keyboard = InlineKeyboardMarkup([[
            InlineKeyboardButton("🚨 تأكيد الاحتيال وحظر", callback_data=f"ban_{order['user_id']}_{order_id}_{reason}"),
            InlineKeyboardButton("✅ تجاهل والمتابعة", callback_data=f"ignore_fraud_{order_id}"),
        ]])
        await query.message.reply_text(
            f"⚠️ تنبيه احتيال! | طلب {order_id}\n"
            f"السبب: {reason}\n"
            f"هل تريد حظر العميل؟",
            reply_markup=keyboard
        )

async def handle_violation_response(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    parts = query.data.split("_")
    action = parts[1]
    order_id = int(parts[2])
    order = get_order(order_id)

    if action == "agree":
        # وافق ← يسأل هل عمل تحويل خاطئ
        keyboard = InlineKeyboardMarkup([[
            InlineKeyboardButton("✅ نعم", callback_data=f"wrongtransfer_yes_{order_id}"),
            InlineKeyboardButton("❌ لا", callback_data=f"wrongtransfer_no_{order_id}"),
        ]])
        await query.edit_message_text(
            "هل قمت بخطوات التحويل الخاطئ داخل تطبيق بنكك؟",
            reply_markup=keyboard
        )
    else:
        # رفض ← رسالة قانونية
        keyboard = InlineKeyboardMarkup([[
            InlineKeyboardButton("🔙 رجوع", callback_data=f"vio_back_{order_id}")
        ]])
        await query.edit_message_text(MSG_VIOLATION_LEGAL, reply_markup=keyboard, parse_mode="Markdown")

async def handle_wrong_transfer(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    parts = query.data.split("_")
    action = parts[1]
    order_id = int(parts[2])
    order = get_order(order_id)

    if action == "yes":
        # أبلغ الأدمن
        for admin_id in ADMINS:
            await context.bot.send_message(
                admin_id,
                f"🔔 العميل أفاد بإجراء التحويل الخاطئ للطلب {order_id}\nيرجى التحقق."
            )
        await query.edit_message_text("✅ تم إشعار المشغّل، سيتم التحقق والرد قريباً.")
    else:
        await query.edit_message_text("يرجى إجراء خطوات التحويل الخاطئ داخل تطبيق بنكك أولاً.")

async def handle_ban_user(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    parts = query.data.split("_", 3)
    user_id = int(parts[1])
    order_id = int(parts[2])
    reason = parts[3] if len(parts) > 3 else "احتيال"

    ban_user(user_id, reason)
    await query.edit_message_text(f"🚨 تم حظر المستخدم {user_id} بسبب: {reason}")

    # أبلغ العميل
    await context.bot.send_message(
        chat_id=user_id,
        text=f"🚫 تم حظرك من استخدام البوت.\nللاعتراض أو الاستفسار يرجى التواصل مع قناة الدعم:\n[لينك القناة]"
    )

    # نشر في قناة التجار
    user_data = get_user(user_id)
    if user_data:
        d = user_data.get("current", {})
        try:
            await context.bot.send_message(
                chat_id=CHANNEL_FRAUD,
                text=(
                    f"⚠️ *تحذير احتيال!*\n\n"
                    f"👤 الاسم: {d.get('name', '')}\n"
                    f"📱 معرف تيليغرام: @{d.get('username', '')}\n"
                    f"📞 رقم الجوال: {d.get('phone', '')}\n"
                    f"🏦 رقم الحساب: {d.get('bank', '')}\n"
                    f"💎 Binance ID: {d.get('binance', '')}\n"
                    f"⚠️ السبب: {reason}"
                ),
                parse_mode="Markdown"
            )
        except Exception:
            pass

# ══════════════════════════════════════
# مهلة الطلب (15 دقيقة)
# ══════════════════════════════════════
async def order_timeout(context: ContextTypes.DEFAULT_TYPE):
    data = context.job.data
    order = get_order(data["order_id"])
    if order and order["status"] not in ["completed", "cancelled"]:
        update_order(data["order_id"], {"status": "timeout"})
        await context.bot.send_message(
            chat_id=data["user_id"],
            text="⏰ انتهت مهلة الطلب (15 دقيقة).\nيمكنك تقديم طلب جديد."
        )
