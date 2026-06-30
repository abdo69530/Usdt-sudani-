import json
import os
from datetime import datetime

# ══════════════════════════════════════
# قاعدة البيانات (JSON بسيطة)
# ══════════════════════════════════════

DB_FILE = "database.json"

def load_db():
    if not os.path.exists(DB_FILE):
        return {
            "users": {},
            "orders": {},
            "fraud_archive": {},
            "settings": {
                "buy_price": 5100,
                "sell_price": 5500,
                "prev_buy_price": 5100,
                "prev_sell_price": 5500,
                "available": 500,
                "requested": 400,
                "price_limit": 200000,
                "balance": 0,
                "balance_min": 0,
                "available_status": True,
                "schedule": {},
                "how_to_use": "",
                "terms": ""
            },
            "order_counters": {
                "buy": 1000,
                "sell": 5000
            }
        }
    with open(DB_FILE, "r", encoding="utf-8") as f:
        return json.load(f)

def save_db(db):
    with open(DB_FILE, "w", encoding="utf-8") as f:
        json.dump(db, f, ensure_ascii=False, indent=2)

def get_next_order_id(order_type):
    """احصل على رقم الطلب التالي"""
    db = load_db()
    if order_type == "buy":
        db["order_counters"]["buy"] += 1
        order_id = db["order_counters"]["buy"]
    else:
        db["order_counters"]["sell"] += 1
        order_id = db["order_counters"]["sell"]
    save_db(db)
    return order_id

def save_user(user_id, data):
    db = load_db()
    if str(user_id) not in db["users"]:
        db["users"][str(user_id)] = {"history": []}
    # احفظ البيانات القديمة في التاريخ
    old_data = db["users"][str(user_id)].get("current", {})
    if old_data:
        db["users"][str(user_id)]["history"].append({
            "data": old_data,
            "updated_at": datetime.now().isoformat()
        })
    db["users"][str(user_id)]["current"] = data
    db["users"][str(user_id)]["agreed"] = True
    save_db(db)

def get_user(user_id):
    db = load_db()
    return db["users"].get(str(user_id), None)

def is_agreed(user_id):
    user = get_user(user_id)
    return user is not None and user.get("agreed", False)

def is_banned(user_id):
    user = get_user(user_id)
    return user is not None and user.get("banned", False)

def ban_user(user_id, reason):
    db = load_db()
    if str(user_id) in db["users"]:
        db["users"][str(user_id)]["banned"] = True
        db["users"][str(user_id)]["ban_reason"] = reason
        db["users"][str(user_id)]["ban_date"] = datetime.now().isoformat()
        # أضف للأرشيف
        db["fraud_archive"][str(user_id)] = {
            **db["users"][str(user_id)].get("current", {}),
            "ban_reason": reason,
            "ban_date": datetime.now().isoformat()
        }
    save_db(db)

def save_order(order_id, data):
    db = load_db()
    db["orders"][str(order_id)] = {
        **data,
        "created_at": datetime.now().isoformat(),
        "status": "pending"
    }
    save_db(db)

def update_order(order_id, updates):
    db = load_db()
    if str(order_id) in db["orders"]:
        db["orders"][str(order_id)].update(updates)
    save_db(db)

def get_order(order_id):
    db = load_db()
    return db["orders"].get(str(order_id), None)

def get_user_completed_orders(user_id):
    db = load_db()
    return [
        {"id": k, **v}
        for k, v in db["orders"].items()
        if v.get("user_id") == user_id and v.get("status") == "completed"
    ]

def get_settings():
    db = load_db()
    return db["settings"]

def update_settings(updates):
    db = load_db()
    db["settings"].update(updates)
    save_db(db)
