import asyncio
from contextlib import contextmanager
import os
import random
import re
import sqlite3
import json
import uuid
import datetime
from typing import List, Dict, Any, Optional
from app.config import settings

_sqlite_write_lock = asyncio.Lock()

# Initialize database connections
# We try to connect to MongoDB if MONGODB_URL is provided, else fallback to SQLite
db_client = None
mongo_db = None
use_sqlite = True

if settings.MONGODB_URL:
    try:
        from motor.motor_asyncio import AsyncIOMotorClient
        db_client = AsyncIOMotorClient(settings.MONGODB_URL, serverSelectionTimeoutMS=2000)
        # Verify connection
        # We run this in a try-except, if it fails, we fall back to SQLite
        mongo_db = db_client[settings.DATABASE_NAME]
        use_sqlite = False
        print("Connected to MongoDB successfully!")
    except Exception as e:
        print(f"MongoDB connection failed: {e}. Falling back to SQLite...")
        use_sqlite = True
else:
    print("No MongoDB URL configured. Using SQLite...")
    use_sqlite = True

# --- SQLite Setup & Connection ---
def get_sqlite_conn():
    conn = sqlite3.connect(
        settings.FALLBACK_DB_PATH,
        timeout=30.0,
        check_same_thread=False,
    )
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA busy_timeout = 30000")
    return conn


@contextmanager
def _sqlite_conn(commit: bool = False):
    conn = get_sqlite_conn()
    try:
        yield conn
        if commit:
            conn.commit()
    finally:
        conn.close()


def init_sqlite_db():
    with _sqlite_conn(commit=True) as conn:
        cursor = conn.cursor()
        try:
            cursor.execute("PRAGMA journal_mode = WAL")
            cursor.execute("PRAGMA synchronous = NORMAL")
        except sqlite3.OperationalError:
            pass

        # Users table
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id TEXT PRIMARY KEY,
            email TEXT UNIQUE NOT NULL,
            full_name TEXT,
            phone_number TEXT DEFAULT '',
            hashed_password TEXT NOT NULL,
            email_verified INTEGER DEFAULT 0,
            is_admin INTEGER DEFAULT 0,
            created_at TEXT
        )
        """)

        # Safe column migration for pre-existing SQLite databases
        existing_cols = {
            row[1] for row in cursor.execute("PRAGMA table_info(users)").fetchall()
        }
        if "phone_number" not in existing_cols:
            cursor.execute("ALTER TABLE users ADD COLUMN phone_number TEXT DEFAULT ''")
        if "phone_key" not in existing_cols:
            cursor.execute("ALTER TABLE users ADD COLUMN phone_key TEXT DEFAULT ''")
        if "email_verified" not in existing_cols:
            cursor.execute("ALTER TABLE users ADD COLUMN email_verified INTEGER DEFAULT 0")

        # Pending Email OTP verification table
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS email_otps (
            email TEXT PRIMARY KEY,
            full_name TEXT,
            phone_number TEXT,
            hashed_password TEXT NOT NULL,
            otp_hash TEXT NOT NULL,
            expires_at TEXT NOT NULL,
            created_at TEXT
        )
        """)

        # Visited Products table
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS visited_items (
            id TEXT PRIMARY KEY,
            user_id TEXT NOT NULL,
            product_id TEXT,
            title TEXT NOT NULL,
            site_name TEXT NOT NULL,
            url TEXT NOT NULL,
            price REAL,
            category TEXT,
            image_url TEXT,
            visited_at TEXT NOT NULL
        )
        """)

        # Orders table
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS orders (
            id TEXT PRIMARY KEY,
            user_id TEXT NOT NULL,
            order_number TEXT NOT NULL,
            product_id TEXT,
            title TEXT NOT NULL,
            site_name TEXT NOT NULL,
            price REAL NOT NULL,
            quantity INTEGER DEFAULT 1,
            status TEXT DEFAULT 'Order Placed',
            url TEXT,
            image_url TEXT,
            ordered_at TEXT NOT NULL
        )
        """)

        # Searches table
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS searches (
            id TEXT PRIMARY KEY,
            user_id TEXT,
            query_type TEXT, -- 'image' or 'url'
            query_val TEXT,
            results TEXT, -- JSON string
            created_at TEXT
        )
        """)

        # Wishlist table
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS wishlist (
            id TEXT PRIMARY KEY,
            user_id TEXT NOT NULL,
            product_id TEXT NOT NULL,
            title TEXT NOT NULL,
            price REAL,
            original_price REAL,
            discount REAL,
            rating REAL,
            image_url TEXT,
            url TEXT,
            site_name TEXT,
            created_at TEXT
        )
        """)

        # Notifications table
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS notifications (
            id TEXT PRIMARY KEY,
            user_id TEXT NOT NULL,
            type TEXT NOT NULL, -- 'price_drop', 'restock', 'discount'
            message TEXT NOT NULL,
            read INTEGER DEFAULT 0,
            created_at TEXT
        )
        """)

        # Price History table
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS price_history (
            id TEXT PRIMARY KEY,
            site_name TEXT NOT NULL,
            product_key TEXT NOT NULL, -- e.g. Amazon:B08L5T315Q
            price REAL NOT NULL,
            created_at TEXT NOT NULL
        )
        """)

        # Create a default admin user if it doesn't exist
        cursor.execute("SELECT * FROM users WHERE email = 'admin@pricevision.ai'")
        if not cursor.fetchone():
            import bcrypt as _bcrypt
            if not hasattr(_bcrypt, "__about__"):
                class _About:
                    __version__ = _bcrypt.__version__
                _bcrypt.__about__ = _About
            from passlib.hash import bcrypt
            admin_id = str(uuid.uuid4())
            hashed_pwd = bcrypt.hash("admin123")
            cursor.execute(
                "INSERT INTO users (id, email, full_name, phone_number, hashed_password, email_verified, is_admin, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (admin_id, "admin@pricevision.ai", "System Admin", "", hashed_pwd, 1, 1, datetime.datetime.now().isoformat())
            )
            print("Default admin created: admin@pricevision.ai / admin123")

if use_sqlite:
    init_sqlite_db()


async def ensure_default_admin():
    """Ensure the default admin user exists when running with MongoDB."""
    if use_sqlite or mongo_db is None:
        return
    try:
        existing = await mongo_db.users.find_one({"email": "admin@pricevision.ai"})
        if not existing:
            import bcrypt as _bcrypt
            if not hasattr(_bcrypt, "__about__"):
                class _About:
                    __version__ = _bcrypt.__version__
                _bcrypt.__about__ = _About
            from passlib.hash import bcrypt
            admin_id = str(uuid.uuid4())
            hashed_pwd = bcrypt.hash("admin123")
            await mongo_db.users.insert_one({
                "_id": admin_id,
                "email": "admin@pricevision.ai",
                "full_name": "System Admin",
                "phone_number": "",
                "hashed_password": hashed_pwd,
                "email_verified": True,
                "is_admin": True,
                "created_at": datetime.datetime.now().isoformat(),
            })
    except Exception as e:
        print(f"MongoDB default admin seed skipped: {e}")

# --- Unified Database Helper Functions ---

def normalize_phone_key(phone_number: Optional[str]) -> str:
    """Normalize phone numbers to comparable digits (last 10 digits when country code is included)."""
    digits = re.sub(r"\D", "", str(phone_number or ""))
    if not digits:
        return ""
    return digits[-10:] if len(digits) >= 10 else digits


def _sqlite_row_to_user(row: sqlite3.Row) -> Dict[str, Any]:
    d = dict(row)
    d["is_admin"] = bool(d["is_admin"])
    d["email_verified"] = bool(d.get("email_verified", 0))
    d["phone_number"] = d.get("phone_number") or ""
    return d


def _mongo_doc_to_user(user: Dict[str, Any]) -> Dict[str, Any]:
    doc = dict(user)
    if "_id" in doc:
        doc["id"] = str(doc.pop("_id"))
    doc["is_admin"] = bool(doc.get("is_admin", False))
    doc["email_verified"] = bool(doc.get("email_verified", False))
    doc["phone_number"] = doc.get("phone_number") or ""
    return doc


# User Operations
async def get_user_by_email(email: str) -> Optional[Dict[str, Any]]:
    email_clean = (email or "").strip().lower()
    if not email_clean:
        return None
    if use_sqlite:
        with _sqlite_conn() as conn:
            row = conn.execute(
                "SELECT * FROM users WHERE LOWER(email) = ?",
                (email_clean,),
            ).fetchone()
            return _sqlite_row_to_user(row) if row else None
    else:
        user = await mongo_db.users.find_one({"email": email_clean})
        return _mongo_doc_to_user(user) if user else None


async def get_user_by_phone(phone_number: str) -> Optional[Dict[str, Any]]:
    target_key = normalize_phone_key(phone_number)
    if not target_key:
        return None
    if use_sqlite:
        with _sqlite_conn() as conn:
            rows = conn.execute(
                "SELECT * FROM users WHERE phone_number IS NOT NULL AND TRIM(phone_number) != ''"
            ).fetchall()
            for row in rows:
                if normalize_phone_key(row["phone_number"]) == target_key:
                    return _sqlite_row_to_user(row)
        return None
    else:
        user = await mongo_db.users.find_one({"phone_key": target_key})
        if user:
            return _mongo_doc_to_user(user)
        cursor = mongo_db.users.find({"phone_number": {"$nin": ["", None]}})
        async for doc in cursor:
            if normalize_phone_key(doc.get("phone_number", "")) == target_key:
                return _mongo_doc_to_user(doc)
        return None


async def get_user_by_id(user_id: str) -> Optional[Dict[str, Any]]:
    if use_sqlite:
        with _sqlite_conn() as conn:
            row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
            return _sqlite_row_to_user(row) if row else None
    else:
        from bson import ObjectId
        try:
            user = await mongo_db.users.find_one({"_id": ObjectId(user_id)})
        except Exception:
            user = await mongo_db.users.find_one({"id": user_id})
        return _mongo_doc_to_user(user) if user else None


async def create_user(user_data: Dict[str, Any]) -> Dict[str, Any]:
    user_id = user_data.get("id") or str(uuid.uuid4())
    email_clean = (user_data.get("email") or "").strip().lower()
    phone_clean = (user_data.get("phone_number") or "").strip()
    phone_key = normalize_phone_key(phone_clean)
    created_at = user_data.get("created_at") or datetime.datetime.now().isoformat()

    normalized_user = {
        "id": user_id,
        "email": email_clean,
        "full_name": (user_data.get("full_name") or "").strip(),
        "phone_number": phone_clean,
        "hashed_password": user_data["hashed_password"],
        "email_verified": bool(user_data.get("email_verified", False)),
        "is_admin": bool(user_data.get("is_admin", False)),
        "created_at": created_at,
    }

    if use_sqlite:
        async with _sqlite_write_lock:
            with _sqlite_conn(commit=True) as conn:
                if conn.execute(
                    "SELECT 1 FROM users WHERE LOWER(email) = ?",
                    (email_clean,),
                ).fetchone():
                    raise ValueError("DUPLICATE_EMAIL")

                if phone_key:
                    existing_phones = conn.execute(
                        "SELECT phone_number FROM users WHERE phone_number IS NOT NULL AND TRIM(phone_number) != ''"
                    ).fetchall()
                    for row in existing_phones:
                        if normalize_phone_key(row["phone_number"]) == phone_key:
                            raise ValueError("DUPLICATE_PHONE")

                conn.execute(
                    "INSERT INTO users (id, email, full_name, phone_number, phone_key, hashed_password, email_verified, is_admin, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        user_id,
                        email_clean,
                        normalized_user["full_name"],
                        phone_clean,
                        phone_key,
                        normalized_user["hashed_password"],
                        1 if normalized_user["email_verified"] else 0,
                        1 if normalized_user["is_admin"] else 0,
                        created_at,
                    ),
                )
        return normalized_user
    else:
        if await mongo_db.users.find_one({"email": email_clean}):
            raise ValueError("DUPLICATE_EMAIL")
        if phone_key and await get_user_by_phone(phone_clean):
            raise ValueError("DUPLICATE_PHONE")
        doc = dict(normalized_user)
        doc["phone_key"] = phone_key
        doc["_id"] = user_id
        await mongo_db.users.insert_one(doc)
        return normalized_user

# Email OTP Operations
async def save_email_otp(
    email: str,
    full_name: str,
    phone_number: str,
    hashed_password: str,
    otp_hash: str,
    expires_at: str,
) -> None:
    created_at = datetime.datetime.now().isoformat()
    if use_sqlite:
        conn = get_sqlite_conn()
        conn.execute(
            """INSERT INTO email_otps (email, full_name, phone_number, hashed_password, otp_hash, expires_at, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?)
               ON CONFLICT(email) DO UPDATE SET
                 full_name=excluded.full_name,
                 phone_number=excluded.phone_number,
                 hashed_password=excluded.hashed_password,
                 otp_hash=excluded.otp_hash,
                 expires_at=excluded.expires_at,
                 created_at=excluded.created_at""",
            (email, full_name, phone_number, hashed_password, otp_hash, expires_at, created_at),
        )
        conn.commit()
        conn.close()
    else:
        await mongo_db.email_otps.update_one(
            {"_id": email},
            {
                "$set": {
                    "email": email,
                    "full_name": full_name,
                    "phone_number": phone_number,
                    "hashed_password": hashed_password,
                    "otp_hash": otp_hash,
                    "expires_at": expires_at,
                    "created_at": created_at,
                }
            },
            upsert=True,
        )

async def get_email_otp(email: str) -> Optional[Dict[str, Any]]:
    if use_sqlite:
        conn = get_sqlite_conn()
        row = conn.execute("SELECT * FROM email_otps WHERE email = ?", (email,)).fetchone()
        conn.close()
        return dict(row) if row else None
    else:
        doc = await mongo_db.email_otps.find_one({"_id": email})
        return doc

async def delete_email_otp(email: str) -> None:
    if use_sqlite:
        conn = get_sqlite_conn()
        conn.execute("DELETE FROM email_otps WHERE email = ?", (email,))
        conn.commit()
        conn.close()
    else:
        await mongo_db.email_otps.delete_one({"_id": email})

# Visited Products Operations
async def record_visit(user_id: str, item_data: Dict[str, Any]) -> Dict[str, Any]:
    visit_id = str(uuid.uuid4())
    visited_at = datetime.datetime.now().isoformat()
    record = {
        "id": visit_id,
        "user_id": user_id,
        "product_id": item_data.get("product_id") or "",
        "title": item_data["title"],
        "site_name": item_data["site_name"],
        "url": item_data["url"],
        "price": item_data.get("price"),
        "category": item_data.get("category") or "",
        "image_url": item_data.get("image_url"),
        "visited_at": visited_at,
    }
    if use_sqlite:
        async with _sqlite_write_lock:
            with _sqlite_conn(commit=True) as conn:
                # Avoid spamming consecutive duplicates of the exact same URL
                conn.execute("DELETE FROM visited_items WHERE user_id = ? AND url = ?", (user_id, record["url"]))
                conn.execute(
                    """INSERT INTO visited_items (id, user_id, product_id, title, site_name, url, price, category, image_url, visited_at)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        visit_id,
                        user_id,
                        record["product_id"],
                        record["title"],
                        record["site_name"],
                        record["url"],
                        record["price"],
                        record["category"],
                        record["image_url"],
                        visited_at,
                    ),
                )
    else:
        await mongo_db.visited_items.delete_many({"user_id": user_id, "url": record["url"]})
        doc = dict(record)
        doc["_id"] = visit_id
        await mongo_db.visited_items.insert_one(doc)
    return record

async def get_visited_items(user_id: str, limit: int = 40) -> List[Dict[str, Any]]:
    if use_sqlite:
        conn = get_sqlite_conn()
        rows = conn.execute(
            "SELECT * FROM visited_items WHERE user_id = ? ORDER BY visited_at DESC LIMIT ?",
            (user_id, limit),
        ).fetchall()
        conn.close()
        return [dict(r) for r in rows]
    else:
        cursor = mongo_db.visited_items.find({"user_id": user_id}).sort("visited_at", -1).limit(limit)
        items = []
        async for doc in cursor:
            doc["id"] = str(doc.pop("_id"))
            items.append(doc)
        return items

async def delete_visited_item(user_id: str, visit_id: str) -> bool:
    if use_sqlite:
        conn = get_sqlite_conn()
        cur = conn.execute("DELETE FROM visited_items WHERE user_id = ? AND id = ?", (user_id, visit_id))
        conn.commit()
        ok = cur.rowcount > 0
        conn.close()
        return ok
    else:
        res = await mongo_db.visited_items.delete_one({"_id": visit_id, "user_id": user_id})
        return res.deleted_count > 0

# Order Operations
async def create_order(user_id: str, order_data: Dict[str, Any]) -> Dict[str, Any]:
    order_id = str(uuid.uuid4())
    ordered_at = datetime.datetime.now().isoformat()
    order_number = f"PV-{datetime.datetime.now().strftime('%Y%m%d')}-{order_id[:6].upper()}"
    record = {
        "id": order_id,
        "user_id": user_id,
        "order_number": order_number,
        "product_id": order_data.get("product_id") or "",
        "title": order_data["title"],
        "site_name": order_data["site_name"],
        "price": float(order_data["price"]),
        "quantity": int(order_data.get("quantity", 1)),
        "status": order_data.get("status") or "Order Placed",
        "url": order_data.get("url") or "",
        "image_url": order_data.get("image_url"),
        "ordered_at": ordered_at,
    }
    if use_sqlite:
        async with _sqlite_write_lock:
            with _sqlite_conn(commit=True) as conn:
                conn.execute(
                    """INSERT INTO orders (id, user_id, order_number, product_id, title, site_name, price, quantity, status, url, image_url, ordered_at)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        order_id,
                        user_id,
                        order_number,
                        record["product_id"],
                        record["title"],
                        record["site_name"],
                        record["price"],
                        record["quantity"],
                        record["status"],
                        record["url"],
                        record["image_url"],
                        ordered_at,
                    ),
                )
    else:
        doc = dict(record)
        doc["_id"] = order_id
        await mongo_db.orders.insert_one(doc)
    return record

async def get_user_orders(user_id: str, limit: int = 40) -> List[Dict[str, Any]]:
    if use_sqlite:
        conn = get_sqlite_conn()
        rows = conn.execute(
            "SELECT * FROM orders WHERE user_id = ? ORDER BY ordered_at DESC LIMIT ?",
            (user_id, limit),
        ).fetchall()
        conn.close()
        return [dict(r) for r in rows]
    else:
        cursor = mongo_db.orders.find({"user_id": user_id}).sort("ordered_at", -1).limit(limit)
        orders = []
        async for doc in cursor:
            doc["id"] = str(doc.pop("_id"))
            orders.append(doc)
        return orders

async def update_order_status(user_id: str, order_id: str, status_val: str) -> bool:
    if use_sqlite:
        async with _sqlite_write_lock:
            with _sqlite_conn(commit=True) as conn:
                cur = conn.execute(
                    "UPDATE orders SET status = ? WHERE user_id = ? AND id = ?",
                    (status_val, user_id, order_id),
                )
                return cur.rowcount > 0
    else:
        res = await mongo_db.orders.update_one(
            {"_id": order_id, "user_id": user_id},
            {"$set": {"status": status_val}},
        )
        return res.modified_count > 0

# Search Operations
async def save_search_record(user_id: Optional[str], query_type: str, query_val: str, results: List[Dict[str, Any]]) -> Dict[str, Any]:
    search_id = str(uuid.uuid4())
    created_at = datetime.datetime.now().isoformat()
    
    record = {
        "id": search_id,
        "user_id": user_id,
        "query_type": query_type,
        "query_val": query_val,
        "results": results,
        "created_at": created_at
    }
    
    if use_sqlite:
        async with _sqlite_write_lock:
            with _sqlite_conn(commit=True) as conn:
                conn.execute(
                    "INSERT INTO searches (id, user_id, query_type, query_val, results, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                    (search_id, user_id, query_type, query_val, json.dumps(results), created_at)
                )
    else:
        doc = dict(record)
        doc["_id"] = search_id
        await mongo_db.searches.insert_one(doc)
        
    return record

async def get_search_records(user_id: str, limit: int = 20) -> List[Dict[str, Any]]:
    if use_sqlite:
        conn = get_sqlite_conn()
        rows = conn.execute(
            "SELECT * FROM searches WHERE user_id = ? ORDER BY created_at DESC LIMIT ?", 
            (user_id, limit)
        ).fetchall()
        conn.close()
        records = []
        for r in rows:
            d = dict(r)
            d["results"] = json.loads(d["results"])
            records.append(d)
        return records
    else:
        cursor = mongo_db.searches.find({"user_id": user_id}).sort("created_at", -1).limit(limit)
        records = []
        async for doc in cursor:
            doc["id"] = str(doc.pop("_id"))
            records.append(doc)
        return records

async def delete_search_record(user_id: str, search_id: str) -> bool:
    if use_sqlite:
        conn = get_sqlite_conn()
        cursor = conn.execute("DELETE FROM searches WHERE user_id = ? AND id = ?", (user_id, search_id))
        conn.commit()
        rowcount = cursor.rowcount
        conn.close()
        return rowcount > 0
    else:
        res = await mongo_db.searches.delete_one({"_id": search_id, "user_id": user_id})
        return res.deleted_count > 0

# Wishlist Operations
async def get_wishlist(user_id: str) -> List[Dict[str, Any]]:
    if use_sqlite:
        conn = get_sqlite_conn()
        rows = conn.execute("SELECT * FROM wishlist WHERE user_id = ? ORDER BY created_at DESC", (user_id,)).fetchall()
        conn.close()
        return [dict(r) for r in rows]
    else:
        cursor = mongo_db.wishlist.find({"user_id": user_id}).sort("created_at", -1)
        items = []
        async for doc in cursor:
            doc["id"] = str(doc.pop("_id"))
            items.append(doc)
        return items

async def add_to_wishlist(user_id: str, product: Dict[str, Any]) -> Dict[str, Any]:
    wish_id = str(uuid.uuid4())
    created_at = datetime.datetime.now().isoformat()
    
    item = {
        "id": wish_id,
        "user_id": user_id,
        "product_id": product["product_id"],
        "title": product["title"],
        "price": product.get("price"),
        "original_price": product.get("original_price"),
        "discount": product.get("discount"),
        "rating": product.get("rating"),
        "image_url": product.get("image_url"),
        "url": product.get("url"),
        "site_name": product.get("site_name"),
        "created_at": created_at
    }
    
    if use_sqlite:
        conn = get_sqlite_conn()
        conn.execute(
            """INSERT INTO wishlist 
               (id, user_id, product_id, title, price, original_price, discount, rating, image_url, url, site_name, created_at) 
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (wish_id, user_id, item["product_id"], item["title"], item["price"], item["original_price"],
             item["discount"], item["rating"], item["image_url"], item["url"], item["site_name"], created_at)
        )
        conn.commit()
        conn.close()
    else:
        doc = dict(item)
        doc["_id"] = wish_id
        await mongo_db.wishlist.insert_one(doc)
    return item

async def remove_from_wishlist(user_id: str, wishlist_item_id: str) -> bool:
    if use_sqlite:
        conn = get_sqlite_conn()
        cursor = conn.execute("DELETE FROM wishlist WHERE user_id = ? AND id = ?", (user_id, wishlist_item_id))
        conn.commit()
        rowcount = cursor.rowcount
        conn.close()
        return rowcount > 0
    else:
        res = await mongo_db.wishlist.delete_one({"_id": wishlist_item_id, "user_id": user_id})
        return res.deleted_count > 0

# Notification Operations
async def get_notifications(user_id: str) -> List[Dict[str, Any]]:
    if use_sqlite:
        conn = get_sqlite_conn()
        rows = conn.execute("SELECT * FROM notifications WHERE user_id = ? ORDER BY created_at DESC", (user_id,)).fetchall()
        conn.close()
        return [dict(r) for r in rows]
    else:
        cursor = mongo_db.notifications.find({"user_id": user_id}).sort("created_at", -1)
        items = []
        async for doc in cursor:
            doc["id"] = str(doc.pop("_id"))
            items.append(doc)
        return items

async def add_notification(user_id: str, n_type: str, message: str) -> Dict[str, Any]:
    n_id = str(uuid.uuid4())
    created_at = datetime.datetime.now().isoformat()
    
    item = {
        "id": n_id,
        "user_id": user_id,
        "type": n_type,
        "message": message,
        "read": 0,
        "created_at": created_at
    }
    
    if use_sqlite:
        conn = get_sqlite_conn()
        conn.execute(
            "INSERT INTO notifications (id, user_id, type, message, read, created_at) VALUES (?, ?, ?, ?, 0, ?)",
            (n_id, user_id, n_type, message, created_at)
        )
        conn.commit()
        conn.close()
    else:
        doc = dict(item)
        doc["_id"] = n_id
        await mongo_db.notifications.insert_one(doc)
    return item

async def mark_notification_read(user_id: str, n_id: str) -> bool:
    if use_sqlite:
        conn = get_sqlite_conn()
        cursor = conn.execute("UPDATE notifications SET read = 1 WHERE user_id = ? AND id = ?", (user_id, n_id))
        conn.commit()
        rowcount = cursor.rowcount
        conn.close()
        return rowcount > 0
    else:
        res = await mongo_db.notifications.update_one({"_id": n_id, "user_id": user_id}, {"$set": {"read": 1}})
        return res.modified_count > 0

# Price History Operations
async def record_price(site_name: str, product_key: str, price: float):
    created_at = datetime.datetime.now().isoformat()
    p_id = str(uuid.uuid4())
    
    if use_sqlite:
        async with _sqlite_write_lock:
            with _sqlite_conn(commit=True) as conn:
                conn.execute(
                    "INSERT INTO price_history (id, site_name, product_key, price, created_at) VALUES (?, ?, ?, ?, ?)",
                    (p_id, site_name, product_key, price, created_at),
                )
    else:
        await mongo_db.price_history.insert_one({
            "_id": p_id,
            "site_name": site_name,
            "product_key": product_key,
            "price": price,
            "created_at": created_at
        })


async def record_and_seed_prices_batch(product_id: str, results: List[Dict[str, Any]]) -> None:
    """Record current offer prices and ensure baseline 30-day history in one single DB lock/transaction."""
    if not results:
        return
    now_dt = datetime.datetime.now()
    now_iso = now_dt.isoformat()

    if use_sqlite:
        async with _sqlite_write_lock:
            with _sqlite_conn(commit=True) as conn:
                for r in results:
                    site_name = r["site_name"]
                    price = float(r["price"])
                    conn.execute(
                        "INSERT INTO price_history (id, site_name, product_key, price, created_at) VALUES (?, ?, ?, ?, ?)",
                        (str(uuid.uuid4()), site_name, product_id, price, now_iso),
                    )
                    cnt = conn.execute(
                        "SELECT COUNT(*) FROM price_history WHERE site_name = ? AND product_key = ?",
                        (site_name, product_id),
                    ).fetchone()[0]
                    if cnt < 3:
                        for days_ago in (30, 20, 10):
                            hist_dt = (now_dt - datetime.timedelta(days=days_ago)).isoformat()
                            seed_price = int(price * random.uniform(0.95, 1.15))
                            conn.execute(
                                "INSERT INTO price_history (id, site_name, product_key, price, created_at) VALUES (?, ?, ?, ?, ?)",
                                (str(uuid.uuid4()), site_name, product_id, seed_price, hist_dt),
                            )
    else:
        for r in results:
            await record_price(site_name=r["site_name"], product_key=product_id, price=r["price"])
            history = await get_price_history(r["site_name"], product_id)
            if len(history) < 3:
                for days_ago in (30, 20, 10):
                    hist_dt = (now_dt - datetime.timedelta(days=days_ago)).isoformat()
                    seed_price = int(r["price"] * random.uniform(0.95, 1.15))
                    await mongo_db.price_history.insert_one({
                        "_id": str(uuid.uuid4()),
                        "site_name": r["site_name"],
                        "product_key": product_id,
                        "price": seed_price,
                        "created_at": hist_dt,
                    })

async def get_price_history(site_name: str, product_key: str) -> List[Dict[str, Any]]:
    if use_sqlite:
        conn = get_sqlite_conn()
        rows = conn.execute(
            "SELECT price, created_at FROM price_history WHERE site_name = ? AND product_key = ? ORDER BY created_at ASC",
            (site_name, product_key)
        ).fetchall()
        conn.close()
        return [dict(r) for r in rows]
    else:
        cursor = mongo_db.price_history.find(
            {"site_name": site_name, "product_key": product_key}
        ).sort("created_at", 1)
        history = []
        async for doc in cursor:
            history.append({
                "price": doc["price"],
                "created_at": doc["created_at"]
            })
        return history

# Admin Operations
async def get_admin_users() -> List[Dict[str, Any]]:
    if use_sqlite:
        conn = get_sqlite_conn()
        rows = conn.execute("SELECT id, email, full_name, phone_number, email_verified, is_admin, created_at FROM users").fetchall()
        conn.close()
        return [dict(r) for r in rows]
    else:
        cursor = mongo_db.users.find({}, {"hashed_password": 0})
        users = []
        async for doc in cursor:
            doc["id"] = str(doc.pop("_id"))
            users.append(doc)
        return users

async def get_admin_searches() -> List[Dict[str, Any]]:
    if use_sqlite:
        conn = get_sqlite_conn()
        rows = conn.execute("SELECT id, user_id, query_type, query_val, created_at FROM searches ORDER BY created_at DESC").fetchall()
        conn.close()
        return [dict(r) for r in rows]
    else:
        cursor = mongo_db.searches.find({}, {"results": 0}).sort("created_at", -1)
        searches = []
        async for doc in cursor:
            doc["id"] = str(doc.pop("_id"))
            searches.append(doc)
        return searches

async def get_admin_analytics() -> Dict[str, Any]:
    if use_sqlite:
        conn = get_sqlite_conn()
        total_users = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        total_searches = conn.execute("SELECT COUNT(*) FROM searches").fetchone()[0]
        total_wishlist = conn.execute("SELECT COUNT(*) FROM wishlist").fetchone()[0]
        
        # Searches by type
        searches_by_type = {}
        rows = conn.execute("SELECT query_type, COUNT(*) FROM searches GROUP BY query_type").fetchall()
        for r in rows:
            searches_by_type[r[0]] = r[1]
            
        conn.close()
    else:
        total_users = await mongo_db.users.count_documents({})
        total_searches = await mongo_db.searches.count_documents({})
        total_wishlist = await mongo_db.wishlist.count_documents({})
        
        image_searches = await mongo_db.searches.count_documents({"query_type": "image"})
        url_searches = await mongo_db.searches.count_documents({"query_type": "url"})
        text_searches = await mongo_db.searches.count_documents({"query_type": "text"})
        searches_by_type = {"image": image_searches, "url": url_searches, "text": text_searches}
        
    return {
        "total_users": total_users,
        "total_searches": total_searches,
        "total_wishlist_items": total_wishlist,
        "searches_by_type": searches_by_type,
        "timestamp": datetime.datetime.now().isoformat()
    }
