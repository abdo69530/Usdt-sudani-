"""
لوحة تحكم الأدمن الكاملة
تعديل الأسعار / المخزون / النصوص / أوقات العمل / إدارة الأدمنز
"""

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes, ConversationHandler
from database import *
from config import *
from datetime import datetime

# ══════════════════════════════════════
# حالات لوحة التحكم
# ══════════════════════════════════════
(
    ADMIN_MENU,
    EDIT_BUY_PRICE, EDIT_SELL_PRICE,
    EDIT_AVAILABLE, EDIT_REQUESTED, EDIT_PRICE_LIMIT,
    EDIT_HOW_TO_USE, EDIT_TERMS,
    EDIT_SCHEDULE,
    EDIT_BALANCE, EDIT_BALANCE_MIN,
    EDIT_ADMIN_BANK, EDIT_ADMIN_BINANCE,
    ADD_ADMIN, REMOVE_ADMIN,
    EDIT_SUPPORT_CHANNEL, EDIT_SUGGESTIONS_CHANNEL,
) = range(17)

# ══════════════════════════════════════
# أمر /admin
# ══════════════════════════════════════
async def admin_panel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id not in ADMINS:
        return

    s = get_settings()
    status = "🟢 متاح" if s.get("available_status") else "🔴 غير متاح"

    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("💱 تعديل الأسعار", callback_data="admin_prices")],
        [InlineKeyboardButton("📦 تعديل المخزون", callback_data="admin_inventory")],
        [InlineKeyboardButton("📝 تعديل النصوص", callback_data="admin_texts")],
        [InlineKeyboardButton("🕐 أوقات العمل", callback_data="admin_schedule")],
        [InlineKeyboardButton("💼 الرصيد", callback_data="admin_balance")],
        [InlineKeyboardButton("🏦 بيانات حساباتي", callback_data="admin_accounts")],
        [InlineKeyboardButton("👥 إدارة الأدمنز", callback_data="admin_admins")],
        [
            InlineKeyboardButton(f"{status}", callback_data="admin_toggle"),
        ],
    ])

    await update.message.reply_text(
        f"⚙️ *لوحة تحكم الأدمن*\n\n"
        f"💰 سعر الشراء: {s['buy_price']:,} جنيه\n"
        f"💸 سعر البيع: {s['sell_price']:,} جنيه\n"
        f"📦 المتاح: {s['available']} USDT\n"
        f"💼 الرصيد: {s.get('balance', 0):,} USDT\n"
        f"الحالة: {status}",
        reply_markup=keyboard,
        parse_mode="Markdown"
    )

# ══════════════════════════════════════
# تبديل الحالة (متاح/غير متاح)
# ══════════════════════════════════════
async def toggle_availability(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    s = get_settings()
    new_status = not s.get("available_status", False)
    update_settings({"available_status": new_status})
    status = "🟢 متاح" if new_status else "🔴 غير متاح"
    await query.answer(f"تم التغيير إلى: {status}", show_alert=True)
    await admin_panel_refresh(query, context)

# ══════════════════════════════════════
# تعديل الأسعار
# ══════════════════════════════════════
async def admin_prices(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    s = get_settings()
    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton(f"💰 سعر الشراء: {s['buy_price']:,}", callback_data="edit_buy_price")],
        [InlineKeyboardButton(f"💸 سعر البيع: {s['sell_price']:,}", callback_data="edit_sell_price")],
        [InlineKeyboardButton("🔙 رجوع", callback_data="admin_back")],
    ])
    await query.edit_message_text("💱 *تعديل الأسعار*", reply_markup=keyboard, parse_mode="Markdown")

async def edit_buy_price(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    context.user_data["admin_editing"] = "buy_price"
    await query.edit_message_text("💰 أدخل سعر الشراء الجديد (بالجنيه):")
    return EDIT_BUY_PRICE

async def save_buy_price(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id not in ADMINS:
        return
    try:
        price = float(update.message.text.strip())
        s = get_settings()
        update_settings({"prev_buy_price": s["buy_price"], "buy_price": price})
        await update.message.reply_text(f"✅ تم تحديث سعر الشراء إلى {price:,} جنيه")
    except ValueError:
        await update.message.reply_text("⚠️ يرجى إدخال رقم صحيح.")
    return ConversationHandler.END

async def edit_sell_price(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    context.user_data["admin_editing"] = "sell_price"
    await query.edit_message_text("💸 أدخل سعر البيع الجديد (بالجنيه):")
    return EDIT_SELL_PRICE

async def save_sell_price(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id not in ADMINS:
        return
    try:
        price = float(update.message.text.strip())
        s = get_settings()
        update_settings({"prev_sell_price": s["sell_price"], "sell_price": price})
        await update.message.reply_text(f"✅ تم تحديث سعر البيع إلى {price:,} جنيه")
    except ValueError:
        await update.message.reply_text("⚠️ يرجى إدخال رقم صحيح.")
    return ConversationHandler.END

# ══════════════════════════════════════
# تعديل المخزون
# ══════════════════════════════════════
async def admin_inventory(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    s = get_settings()
    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton(f"✅ المتاح: {s['available']} USDT", callback_data="edit_available")],
        [InlineKeyboardButton(f"📋 المطلوب: {s['requested']} USDT", callback_data="edit_requested")],
        [InlineKeyboardButton(f"🔒 السقف: {s['price_limit']:,} جنيه", callback_data="edit_price_limit")],
        [InlineKeyboardButton("🔙 رجوع", callback_data="admin_back")],
    ])
    await query.edit_message_text("📦 *تعديل المخزون*", reply_markup=keyboard, parse_mode="Markdown")

async def edit_available(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    await query.edit_message_text("✅ أدخل الكمية المتاحة الجديدة (USDT):")
    return EDIT_AVAILABLE

async def save_available(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id not in ADMINS:
        return
    try:
        val = float(update.message.text.strip())
        update_settings({"available": val})
        await update.message.reply_text(f"✅ تم تحديث المتاح إلى {val} USDT")
    except ValueError:
        await update.message.reply_text("⚠️ يرجى إدخال رقم صحيح.")
    return ConversationHandler.END

async def edit_requested(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    await query.edit_message_text("📋 أدخل الكمية المطلوبة الجديدة (USDT):")
    return EDIT_REQUESTED

async def save_requested(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id not in ADMINS:
        return
    try:
        val = float(update.message.text.strip())
        update_settings({"requested": val})
        await update.message.reply_text(f"✅ تم تحديث المطلوب إلى {val} USDT")
    except ValueError:
        await update.message.reply_text("⚠️ يرجى إدخال رقم صحيح.")
    return ConversationHandler.END

async def edit_price_limit(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    await query.edit_message_text("🔒 أدخل سقف العرض الجديد (بالجنيه):")
    return EDIT_PRICE_LIMIT

async def save_price_limit(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id not in ADMINS:
        return
    try:
        val = float(update.message.text.strip())
        update_settings({"price_limit": val})
        await update.message.reply_text(f"✅ تم تحديث السقف إلى {val:,} جنيه")
    except ValueError:
        await update.message.reply_text("⚠️ يرجى إدخال رقم صحيح.")
    return ConversationHandler.END

# ══════════════════════════════════════
# تعديل النصوص
# ══════════════════════════════════════
async def admin_texts(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("📖 طريقة الاستخدام", callback_data="edit_how_to_use")],
        [InlineKeyboardButton("📜 الشروط والأحكام", callback_data="edit_terms")],
        [InlineKeyboardButton("🔙 رجوع", callback_data="admin_back")],
    ])
    await query.edit_message_text("📝 *تعديل النصوص*", reply_markup=keyboard, parse_mode="Markdown")

async def edit_how_to_use(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    await query.edit_message_text("📖 أرسل النص الجديد لطريقة الاستخدام:")
    return EDIT_HOW_TO_USE

async def save_how_to_use(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id not in ADMINS:
        return
    update_settings({"how_to_use": update.message.text})
    await update.message.reply_text("✅ تم تحديث نص طريقة الاستخدام")
    return ConversationHandler.END

async def edit_terms(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    await query.edit_message_text("📜 أرسل النص الجديد للشروط والأحكام:")
    return EDIT_TERMS

async def save_terms(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id not in ADMINS:
        return
    update_settings({"terms": update.message.text})
    await update.message.reply_text("✅ تم تحديث الشروط والأحكام")
    return ConversationHandler.END

# ══════════════════════════════════════
# أوقات العمل
# ══════════════════════════════════════
DAYS_AR = {
    "sat": "السبت", "sun": "الأحد", "mon": "الاثنين",
    "tue": "الثلاثاء", "wed": "الأربعاء", "thu": "الخميس", "fri": "الجمعة"
}

async def admin_schedule(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    s = get_settings()
    schedule = s.get("schedule", {})

    buttons = []
    for day_key, day_name in DAYS_AR.items():
        day_schedule = schedule.get(day_key, "غير محدد")
        buttons.append([InlineKeyboardButton(
            f"{day_name}: {day_schedule}",
            callback_data=f"edit_day_{day_key}"
        )])
    buttons.append([InlineKeyboardButton("🔙 رجوع", callback_data="admin_back")])

    await query.edit_message_text(
        "🕐 *أوقات العمل الأسبوعية*\nاضغط على اليوم لتعديله:",
        reply_markup=InlineKeyboardMarkup(buttons),
        parse_mode="Markdown"
    )

async def edit_day_schedule(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    day_key = query.data.split("_")[2]
    context.user_data["editing_day"] = day_key
    day_name = DAYS_AR.get(day_key, day_key)
    keyboard = InlineKeyboardMarkup([[
        InlineKeyboardButton("🚫 إغلاق", callback_data=f"day_closed_{day_key}")
    ]])
    await query.edit_message_text(
        f"🕐 {day_name}\nأدخل وقت العمل (مثال: 09:00 - 22:00)\nأو اضغط إغلاق:",
        reply_markup=keyboard
    )
    return EDIT_SCHEDULE

async def save_day_schedule(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id not in ADMINS:
        return
    day_key = context.user_data.get("editing_day")
    if not day_key:
        return ConversationHandler.END
    s = get_settings()
    schedule = s.get("schedule", {})
    schedule[day_key] = update.message.text.strip()
    update_settings({"schedule": schedule})
    day_name = DAYS_AR.get(day_key, day_key)
    await update.message.reply_text(f"✅ تم تحديث وقت عمل {day_name}")
    return ConversationHandler.END

# ══════════════════════════════════════
# الرصيد
# ══════════════════════════════════════
async def admin_balance(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    s = get_settings()
    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton(f"💼 الرصيد الحالي: {s.get('balance', 0)} USDT", callback_data="edit_balance")],
        [InlineKeyboardButton(f"⚠️ الحد الأدنى: {s.get('balance_min', 0)} USDT", callback_data="edit_balance_min")],
        [InlineKeyboardButton("🔙 رجوع", callback_data="admin_back")],
    ])
    await query.edit_message_text("💼 *إدارة الرصيد*", reply_markup=keyboard, parse_mode="Markdown")

async def edit_balance(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    await query.edit_message_text("💼 أدخل الرصيد الابتدائي (USDT):")
    return EDIT_BALANCE

async def save_balance(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id not in ADMINS:
        return
    try:
        val = float(update.message.text.strip())
        update_settings({"balance": val})
        await update.message.reply_text(f"✅ تم تحديث الرصيد إلى {val} USDT")
    except ValueError:
        await update.message.reply_text("⚠️ يرجى إدخال رقم صحيح.")
    return ConversationHandler.END

async def edit_balance_min(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    await query.edit_message_text("⚠️ أدخل الحد الأدنى للرصيد (USDT):")
    return EDIT_BALANCE_MIN

async def save_balance_min(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id not in ADMINS:
        return
    try:
        val = float(update.message.text.strip())
        update_settings({"balance_min": val})
        await update.message.reply_text(f"✅ تم تحديث الحد الأدنى إلى {val} USDT")
    except ValueError:
        await update.message.reply_text("⚠️ يرجى إدخال رقم صحيح.")
    return ConversationHandler.END

# ══════════════════════════════════════
# بيانات حسابات الأدمن
# ══════════════════════════════════════
async def admin_accounts(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    s = get_settings()
    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton(f"🏦 رقم حسابي: {s.get('admin_bank', 'غير محدد')}", callback_data="edit_admin_bank")],
        [InlineKeyboardButton(f"💎 Binance: {s.get('admin_binance', 'غير محدد')}", callback_data="edit_admin_binance")],
        [InlineKeyboardButton(f"👤 الاسم المستعار: {s.get('admin_binance_name', 'غير محدد')}", callback_data="edit_admin_binance_name")],
        [InlineKeyboardButton("🔙 رجوع", callback_data="admin_back")],
    ])
    await query.edit_message_text("🏦 *بيانات حساباتي*", reply_markup=keyboard, parse_mode="Markdown")

async def edit_admin_bank(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    await query.edit_message_text("🏦 أدخل رقم حسابك في بنـــكك (7 أرقام):")
    return EDIT_ADMIN_BANK

async def save_admin_bank(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id not in ADMINS:
        return
    val = update.message.text.strip()
    update_settings({"admin_bank": val})
    await update.message.reply_text(f"✅ تم تحديث رقم الحساب")
    return ConversationHandler.END

async def edit_admin_binance(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    await query.edit_message_text("💎 أدخل معرف Binance الخاص بك:")
    return EDIT_ADMIN_BINANCE

async def save_admin_binance(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id not in ADMINS:
        return
    val = update.message.text.strip()
    update_settings({"admin_binance": val})
    await update.message.reply_text(f"✅ تم تحديث معرف Binance")
    return ConversationHandler.END

# ══════════════════════════════════════
# إدارة الأدمنز
# ══════════════════════════════════════
async def admin_admins(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    if query.from_user.id != MAIN_ADMIN_ID:
        await query.answer("⛔ هذا الخيار للأدمن الرئيسي فقط.", show_alert=True)
        return

    admins_list = "\n".join([f"• {name} ({aid})" for aid, name in ADMINS.items()])
    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("➕ إضافة أدمن", callback_data="add_admin")],
        [InlineKeyboardButton("➖ حذف أدمن", callback_data="remove_admin")],
        [InlineKeyboardButton("🔙 رجوع", callback_data="admin_back")],
    ])
    await query.edit_message_text(
        f"👥 *إدارة الأدمنز*\n\n{admins_list}",
        reply_markup=keyboard,
        parse_mode="Markdown"
    )

async def add_admin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    await query.edit_message_text("➕ أدخل ID التيليغرام للأدمن الجديد واسمه:\n(مثال: 123456789 اسم الأدمن)")
    return ADD_ADMIN

async def save_add_admin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != MAIN_ADMIN_ID:
        return
    try:
        parts = update.message.text.strip().split(" ", 1)
        admin_id = int(parts[0])
        admin_name = parts[1] if len(parts) > 1 else "أدمن جديد"
        ADMINS[admin_id] = admin_name
        await update.message.reply_text(f"✅ تم إضافة الأدمن: {admin_name} ({admin_id})")
    except Exception:
        await update.message.reply_text("⚠️ صيغة خاطئة. مثال: 123456789 اسم الأدمن")
    return ConversationHandler.END

async def remove_admin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    buttons = [
        [InlineKeyboardButton(f"❌ {name}", callback_data=f"del_admin_{aid}")]
        for aid, name in ADMINS.items()
        if aid != MAIN_ADMIN_ID
    ]
    buttons.append([InlineKeyboardButton("🔙 رجوع", callback_data="admin_admins")])
    await query.edit_message_text("➖ اختر الأدمن لحذفه:", reply_markup=InlineKeyboardMarkup(buttons))

async def confirm_remove_admin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    admin_id = int(query.data.split("_")[2])
    if admin_id in ADMINS:
        name = ADMINS.pop(admin_id)
        await query.edit_message_text(f"✅ تم حذف الأدمن: {name}")

# ══════════════════════════════════════
# رجوع للقائمة الرئيسية
# ══════════════════════════════════════
async def admin_panel_refresh(query, context):
    s = get_settings()
    status = "🟢 متاح" if s.get("available_status") else "🔴 غير متاح"
    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("💱 تعديل الأسعار", callback_data="admin_prices")],
        [InlineKeyboardButton("📦 تعديل المخزون", callback_data="admin_inventory")],
        [InlineKeyboardButton("📝 تعديل النصوص", callback_data="admin_texts")],
        [InlineKeyboardButton("🕐 أوقات العمل", callback_data="admin_schedule")],
        [InlineKeyboardButton("💼 الرصيد", callback_data="admin_balance")],
        [InlineKeyboardButton("🏦 بيانات حساباتي", callback_data="admin_accounts")],
        [InlineKeyboardButton("👥 إدارة الأدمنز", callback_data="admin_admins")],
        [InlineKeyboardButton(f"{status}", callback_data="admin_toggle")],
    ])
    await query.edit_message_text(
        f"⚙️ *لوحة تحكم الأدمن*\n\nالحالة: {status}",
        reply_markup=keyboard,
        parse_mode="Markdown"
    )
