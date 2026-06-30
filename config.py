# ══════════════════════════════════════
# إعدادات بوت USDT - السوداني
# ══════════════════════════════════════

# ── التوكنات ──
BOT_TOKEN = "ضع_توكن_البوت_هنا"
ADMIN_BOT_TOKEN = "ضع_توكن_بوت_الأدمن_هنا"

# ── ID الأدمن الرئيسي ──
MAIN_ADMIN_ID = 7349061965

# ── قائمة الأدمنز (يمكن إضافة أكثر من أدمن) ──
ADMINS = {
    7349061965: "اسم الأدمن الرئيسي"
}

# ── ID القنوات ──
CHANNEL_SUGGESTIONS = "-1003910098533"  # USDT Sudani Suggestions       # قناة المقترحات
CHANNEL_COMPLETED   = "-1004324015125"  # USDT Sudani Completed Orders # قناة الطلبات المكتملة
CHANNEL_FRAUD       = "-1004453010301"  # Usdt sudani managers  # قناة الاحتيال
CHANNEL_SUPPORT     = "-1003863125708"  # USDT Sudani Support             # قناة الدعم

# ── إعدادات البوت ──
BOT_NAME = "🇸🇩 USDT - السوداني"

# ── إعدادات المخزون ──
DEFAULT_AVAILABLE  = 500    # الكمية المتاحة USDT
DEFAULT_REQUESTED  = 400    # الكمية المطلوبة USDT
DEFAULT_PRICE_LIMIT = 200000  # سقف العرض بالجنيه السوداني

# ── إعدادات الأسعار الابتدائية ──
DEFAULT_BUY_PRICE  = 5100   # سعر الشراء
DEFAULT_SELL_PRICE = 5500   # سعر البيع

# ── مدد الانتظار (بالدقائق) ──
WAIT_TIMES = [10, 15, 26, 54]

# ── حد الأرشفة الإلزامية ──
ARCHIVE_LIMIT = 200000  # الطلبات فوق هذا المبلغ لا تُحذف أبداً

# ── عدد محاولات التفاوض ──
MAX_NEGOTIATION = 3

# ── مهلة الطلب ──
ORDER_TIMEOUT = 15  # دقيقة

# ── تنبيه الرصيد ──
BALANCE_WARNING_MINUTES = 10  # تنبيه قبل انتهاء المهلة
