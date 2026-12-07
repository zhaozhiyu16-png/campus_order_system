from datetime import datetime
import os
import sqlite3
from fastapi import FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

app = FastAPI(
    title="校園小吃線上點餐系統 API",
    description="Asia University Campus Snack Ordering System",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

CATEGORIES = [
    "炸物",
    "飲料",
    "甜點",
    "燒烤",
    "台式",
    "中式",
    "美式",
    "日式",
]

# 8 個分類 × 各 10 道餐點 = 共 80 道
SEED_MENU_ITEMS = [
    # 炸物 (10)
    ("酥脆炸雞腿", 75, "炸物"),
    ("無骨鹹酥雞", 65, "炸物"),
    ("黃金脆薯", 50, "炸物"),
    ("香酥雞塊", 55, "炸物"),
    ("洋蔥圈", 50, "炸物"),
    ("甜不辣", 45, "炸物"),
    ("炸花枝丸", 50, "炸物"),
    ("炸四季豆", 50, "炸物"),
    ("脆皮雞排", 85, "炸物"),
    ("起司條", 60, "炸物"),

    # 飲料 (10)
    ("珍珠奶茶", 50, "飲料"),
    ("阿薩姆紅茶", 35, "飲料"),
    ("四季春青茶", 35, "飲料"),
    ("茉莉綠茶", 35, "飲料"),
    ("紅茶拿鐵", 60, "飲料"),
    ("冰美式咖啡", 55, "飲料"),
    ("拿鐵咖啡", 65, "飲料"),
    ("冬瓜檸檬", 45, "飲料"),
    ("蜂蜜綠茶", 45, "飲料"),
    ("可可牛奶", 60, "飲料"),

    # 甜點 (10)
    ("原味雞蛋糕", 45, "甜點"),
    ("爆漿卡士達雞蛋糕", 55, "甜點"),
    ("傳統手工豆花", 45, "甜點"),
    ("芋圓嫩仙草", 55, "甜點"),
    ("焦糖布丁", 50, "甜點"),
    ("紅豆湯圓", 55, "甜點"),
    ("抹茶紅豆銅鑼燒", 50, "甜點"),
    ("原味鬆餅", 60, "甜點"),
    ("巧克力泡芙", 45, "甜點"),
    ("芒果奶酪", 55, "甜點"),

    # 燒烤 (10)
    ("醬燒雞肉串", 45, "燒烤"),
    ("孜然羊肉串", 55, "燒烤"),
    ("鹽烤豬五花串", 50, "燒烤"),
    ("醬烤甜玉米", 45, "燒烤"),
    ("烤杏鮑菇", 45, "燒烤"),
    ("照燒雞翅", 60, "燒烤"),
    ("烤糯米腸", 40, "燒烤"),
    ("烤豆干串", 35, "燒烤"),
    ("明太子烤雞腿", 85, "燒烤"),
    ("烤青椒串", 35, "燒烤"),

    # 台式 (10)
    ("香噴噴滷肉飯", 60, "台式"),
    ("香煎雞腿便當", 100, "台式"),
    ("控肉飯便當", 95, "台式"),
    ("排骨酥麵", 85, "台式"),
    ("嘉義火雞肉飯", 65, "台式"),
    ("蚵仔麵線", 60, "台式"),
    ("瓜仔肉飯", 55, "台式"),
    ("沙茶牛肉燴飯", 105, "台式"),
    ("虱目魚肚粥", 110, "台式"),
    ("古早味乾拌麵", 55, "台式"),

    # 中式 (10)
    ("宮保雞丁蓋飯", 105, "中式"),
    ("麻婆豆腐飯", 85, "中式"),
    ("揚州蛋炒飯", 85, "中式"),
    ("紅燒牛肉麵", 125, "中式"),
    ("酸辣湯餃", 80, "中式"),
    ("蔥油餅", 40, "中式"),
    ("鮮肉小籠包", 90, "中式"),
    ("糖醋里肌飯", 105, "中式"),
    ("青椒牛肉炒飯", 95, "中式"),
    ("韭菜水餃", 75, "中式"),

    # 美式 (10)
    ("經典牛肉漢堡", 110, "美式"),
    ("起司培根堡", 125, "美式"),
    ("咔啦脆雞堡", 105, "美式"),
    ("美式熱狗堡", 75, "美式"),
    ("BBQ烤雞翅", 95, "美式"),
    ("起司通心粉", 95, "美式"),
    ("墨西哥雞肉捲", 95, "美式"),
    ("燻雞起司三明治", 80, "美式"),
    ("凱撒雞肉沙拉", 90, "美式"),
    ("蒜香奶油筆管麵", 110, "美式"),

    # 日式 (10)
    ("日式豬排丼", 115, "日式"),
    ("親子丼", 105, "日式"),
    ("鮭魚烤飯糰", 55, "日式"),
    ("日式炒烏龍麵", 95, "日式"),
    ("炸蝦天婦羅丼", 125, "日式"),
    ("味噌拉麵", 120, "日式"),
    ("醬油拉麵", 115, "日式"),
    ("日式炸雞塊定食", 125, "日式"),
    ("明太子玉子燒", 65, "日式"),
    ("章魚燒", 65, "日式"),
]


def init_db():
    conn = sqlite3.connect("shop.db")
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS menu (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            price INTEGER NOT NULL,
            category TEXT NOT NULL DEFAULT '台式',
            is_available INTEGER DEFAULT 1,
            created_at TEXT
        )
    """)

    # 若舊資料表尚未有 category 欄位，自動補上
    cursor.execute("PRAGMA table_info(menu)")
    columns = [col[1] for col in cursor.fetchall()]
    if "category" not in columns:
        cursor.execute("ALTER TABLE menu ADD COLUMN category TEXT NOT NULL DEFAULT '台式'")

    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    cursor.execute("SELECT name FROM menu")
    existing_names = {row[0] for row in cursor.fetchall()}

    missing_items = [
        (name, price, category, 1, now_str)
        for name, price, category in SEED_MENU_ITEMS
        if name not in existing_names
    ]
    if missing_items:
        cursor.executemany(
            """
            INSERT INTO menu (name, price, category, is_available, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            missing_items,
        )

    conn.commit()
    conn.close()


@app.on_event("startup")
def startup_event():
    init_db()


class MenuItemCreate(BaseModel):
    name: str
    price: int
    category: str = "台式"
    is_available: int = 1

class MerchantLogin(BaseModel):
    password: str


@app.post("/merchant/login", summary="商家登入驗證")
def merchant_login(login: MerchantLogin):
    correct_password = os.getenv("MERCHANT_PASSWORD", "123456")

    if login.password != correct_password:
        raise HTTPException(
            status_code=401,
            detail="密碼錯誤，請重新輸入"
        )

    return {
        "status": "success",
        "message": "商家登入成功"
    }


@app.get("/menus", summary="列出所有開放中的餐點與價格")
def get_menus(category: str | None = None):
    conn = sqlite3.connect("shop.db")
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    if category and category != "全部餐點":
        cursor.execute(
            "SELECT * FROM menu WHERE is_available = 1 AND category = ? ORDER BY id ASC",
            (category,),
        )
    else:
        cursor.execute("SELECT * FROM menu WHERE is_available = 1 ORDER BY id ASC")
    rows = cursor.fetchall()
    conn.close()
    return {"status": "success", "data": [dict(row) for row in rows]}


@app.post(
    "/menus",
    status_code=status.HTTP_201_CREATED,
    summary="新增一筆餐點項目",
)
def create_menu_item(item: MenuItemCreate):
    if item.price <= 0:
        raise HTTPException(status_code=400, detail="餐點價格必須大於 0")

    created_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    conn = sqlite3.connect("shop.db")
    cursor = conn.cursor()
    cursor.execute(
        """
        INSERT INTO menu (name, price, category, is_available, created_at)
        VALUES (?, ?, ?, ?, ?)
        """,
        (item.name, item.price, item.category, item.is_available, created_at),
    )
    conn.commit()
    new_id = cursor.lastrowid
    conn.close()

    return {
        "status": "success",
        "message": "餐點新增成功",
        "data": {
            "id": new_id,
            "name": item.name,
            "price": item.price,
            "category": item.category,
            "is_available": item.is_available,
            "created_at": created_at,
        },
    }

@app.delete("/menus/{menu_id}", summary="刪除一筆餐點")
def delete_menu_item(menu_id: int):
    conn = sqlite3.connect("shop.db")
    cursor = conn.cursor()

    cursor.execute("SELECT id FROM menu WHERE id = ?", (menu_id,))
    existing_item = cursor.fetchone()

    if existing_item is None:
        conn.close()
        raise HTTPException(status_code=404, detail="找不到這筆餐點")

    cursor.execute("DELETE FROM menu WHERE id = ?", (menu_id,))
    conn.commit()
    conn.close()

    return {
        "status": "success",
        "message": "餐點刪除成功",
        "data": {"id": menu_id}
    }

from orders import router as orders_router
import random
import httpx


def _build_fallback_recommendation(items: list[dict]) -> str:
    if not items:
        return "今天校園小吃攤位準時開張！快來挑一份喜歡的餐點，避開排隊人潮準時取餐吧～"
    names = "、".join(f"{item['name']}（${item['price']}）" for item in items[:3])
    return (
        f"【今日校園人氣推薦】今天幫你搭出這幾款熱門選擇：{names}！"
        f"不管是下課趕時間還是想好好吃一頓，現在線上先點好，再到現場取餐最省時～"
    )


async def _call_llm_recommendation(items: list[dict]) -> str | None:
    menu_text = "、".join(
        f"{item['name']}（{item['category']}，${item['price']}）" for item in items
    )
    prompt = (
        f"你是校園小吃點餐系統的貼心推薦小幫手。請根據以下今日供應餐點：{menu_text}，"
        f"用繁體中文寫一段 2～3 句、語氣親切有活力的「今日推薦文案」，"
        f"提醒同學線上點餐可減少排隊等候，不要使用 markdown 標題或過多表情符號。"
    )

    # 1. 優先檢查 NVIDIA_API_KEY（OpenAI 相容格式）
    nvidia_key = os.getenv("NVIDIA_API_KEY", "").strip()
    if nvidia_key:
        try:
            async with httpx.AsyncClient(timeout=8.0) as client:
                resp = await client.post(
                    "https://integrate.api.nvidia.com/v1/chat/completions",
                    headers={
                        "Authorization": f"Bearer {nvidia_key}",
                        "Content-Type": "application/json",
                    },
                    json={
                        "model": "nvidia/nemotron-3.5-lightning-30b-a3b",
                        "messages": [{"role": "user", "content": prompt}],
                        "temperature": 0.7,
                        "max_tokens": 180,
                    },
                )
                if resp.status_code == 200:
                    data = resp.json()
                    content = (
                        data.get("choices", [{}])[0]
                        .get("message", {})
                        .get("content", "")
                        .strip()
                    )
                    if content:
                        return content
        except Exception:
            pass

    # 2. 次選檢查 GEMINI_API_KEY
    gemini_key = os.getenv("GEMINI_API_KEY", "").strip()
    if gemini_key:
        try:
            async with httpx.AsyncClient(timeout=8.0) as client:
                resp = await client.post(
                    f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={gemini_key}",
                    headers={"Content-Type": "application/json"},
                    json={
                        "contents": [{"parts": [{"text": prompt}]}],
                    },
                )
                if resp.status_code == 200:
                    data = resp.json()
                    parts = (
                        data.get("candidates", [{}])[0]
                        .get("content", {})
                        .get("parts", [])
                    )
                    content = "".join(p.get("text", "") for p in parts).strip()
                    if content:
                        return content
        except Exception:
            pass

    return None


@app.get("/ai-recommend", summary="取得今日 AI 推薦文案（支援 LLM 與預設保底）")
async def get_ai_recommendation():
    conn = sqlite3.connect("shop.db")
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute("SELECT id, name, price, category FROM menu WHERE is_available = 1")
    all_rows = [dict(r) for r in cursor.fetchall()]
    conn.close()

    # 盡量從不同分類各挑 1 道，最多 4 道
    picked: list[dict] = []
    seen_categories: set[str] = set()
    shuffled = all_rows[:]
    random.shuffle(shuffled)
    for row in shuffled:
        cat = row.get("category", "")
        if cat not in seen_categories:
            picked.append(row)
            seen_categories.add(cat)
        if len(picked) >= 4:
            break

    llm_text = await _call_llm_recommendation(picked)
    if llm_text:
        return {
            "status": "success",
            "source": "llm",
            "items": picked,
            "recommendation": llm_text,
        }

    return {
        "status": "success",
        "source": "fallback",
        "items": picked,
        "recommendation": _build_fallback_recommendation(picked),
    }
app.include_router(orders_router)

# 若專案資料夾內有 html 檔，直接掛載根目錄方便從瀏覽器開啟
base_dir = os.path.dirname(os.path.abspath(__file__))
app.mount("/", StaticFiles(directory=base_dir, html=True), name="static")