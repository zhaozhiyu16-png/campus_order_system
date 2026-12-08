# --- 3. POST 路由：送出訂單與購物車結帳 ---
from datetime import datetime
from typing import List, Literal, Optional
import sqlite3
from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field, field_validator

router = APIRouter(prefix="/orders", tags=["Orders"])


class CartItem(BaseModel):
    item_id: int = Field(..., gt=0)
    quantity: int = Field(..., ge=1)


class OrderRequest(BaseModel):
    student_id: str = Field(..., min_length=1)
    customer_name: str = Field(..., min_length=1)
    pickup_time: Optional[str] = None
    items: List[CartItem] = Field(..., min_length=1)

    @field_validator("student_id", "customer_name")
    @classmethod
    def validate_non_blank(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("不可為空白")
        return cleaned


AllowedOrderStatus = Literal["待接單", "製作中", "可取餐", "已取消"]


class OrderStatusUpdate(BaseModel):
    status: AllowedOrderStatus
    estimated_completion_time: Optional[str] = None


def ensure_orders_table(conn: sqlite3.Connection):
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id TEXT NOT NULL,
            customer_name TEXT NOT NULL,
            total_price INTEGER NOT NULL,
            status TEXT DEFAULT '待接單',
            estimated_completion_time TEXT,
            pickup_time TEXT,
            created_at TEXT NOT NULL
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS order_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id INTEGER NOT NULL,
            item_id INTEGER NOT NULL,
            quantity INTEGER NOT NULL,
            price INTEGER NOT NULL
        )
    """)

    cursor.execute("PRAGMA table_info(orders)")
    columns = {row["name"] for row in cursor.fetchall()}
    if "status" not in columns:
        cursor.execute("ALTER TABLE orders ADD COLUMN status TEXT DEFAULT '待接單'")
    if "estimated_completion_time" not in columns:
        cursor.execute("ALTER TABLE orders ADD COLUMN estimated_completion_time TEXT")
    if "pickup_time" not in columns:
        cursor.execute("ALTER TABLE orders ADD COLUMN pickup_time TEXT")
    conn.commit()


def get_db_connection():
    conn = sqlite3.connect("shop.db")
    conn.row_factory = sqlite3.Row
    ensure_orders_table(conn)
    return conn


@router.post("", status_code=status.HTTP_201_CREATED, summary="提交訂單與購物車結帳")
def create_order(order: OrderRequest):
    # 1. 後端檢查項目：檢查營業時間 (暫時註解)
    # current_hour = datetime.now().hour
    # if not (9 <= current_hour < 21):
    #     raise HTTPException(status_code=400, detail="目前非營業時間，無法接單。")

    conn = get_db_connection()
    cursor = conn.cursor()

    total_price = 0
    order_details = []

    try:
        for item in order.items:
            # 2. 後端檢查項目：檢查品項是否存在與上架狀態
            cursor.execute("SELECT * FROM menu WHERE id = ? AND is_available = 1", (item.item_id,))
            db_item = cursor.fetchone()
            if not db_item:
                raise HTTPException(status_code=404, detail=f"商品 ID {item.item_id} 不存在或已下架。")

            subtotal = db_item["price"] * item.quantity
            total_price += subtotal
            order_details.append((item.item_id, item.quantity, db_item["price"]))

        # 3. 寫入訂單主檔（包含學號與姓名）
        cursor.execute(
     """INSERT INTO orders
    (student_id, customer_name, total_price, status, pickup_time, created_at)
     VALUES (?, ?, ?, ?, ?, ?)""",
    (
    order.student_id,
     order.customer_name,
    total_price,
    "待接單",
    order.pickup_time,
    datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    ),
        )

        order_id = cursor.lastrowid

        # 4. 寫入訂單明細
        for item_id, quantity, price in order_details:
            cursor.execute(
                "INSERT INTO order_items (order_id, item_id, quantity, price) VALUES (?, ?, ?, ?)",
                (order_id, item_id, quantity, price)
            )

        conn.commit()
    except HTTPException:
        conn.rollback()
        raise
    except Exception as e:
        conn.rollback()
        raise e
    finally:
        conn.close()

    return {
        "status": "success",
        "message": "訂單建立成功",
        "data": {
            "order_id": order_id,
            "student_id": order.student_id,
            "customer_name": order.customer_name,
            "total_price": total_price,
            "items_count": len(order.items)
        }
    }

@router.get("", summary="查詢訂單列表或學生個人訂單")
def get_orders(student_id: Optional[str] = None):
    conn = get_db_connection()
    cursor = conn.cursor()

    try:
        # 有輸入學號：只查詢該學生的訂單
        if student_id:
            cursor.execute(
                """
                SELECT *
                FROM orders
                WHERE student_id = ?
                ORDER BY id DESC
                """,
                (student_id,)
            )
        else:
            # 沒有輸入學號：查詢全部訂單
            cursor.execute(
                """
                SELECT *
                FROM orders
                ORDER BY id DESC
                """
            )

        orders = cursor.fetchall()
        result = []

        # 逐筆取得訂單及其餐點明細
        for order in orders:
            cursor.execute(
                """
                SELECT
                    oi.item_id,
                    m.name AS name,
                    oi.quantity,
                    oi.price
                FROM order_items oi
                LEFT JOIN menu m ON oi.item_id = m.id
                WHERE oi.order_id = ?
                """,
                (order["id"],)
            )

            items = cursor.fetchall()

            result.append({
                "order_id": order["id"],
                "student_id": order["student_id"],
                "customer_name": order["customer_name"],
                "total_price": order["total_price"],
                "status": order["status"],
                "created_at": order["created_at"],
                "estimated_completion_time": order["estimated_completion_time"],
                "pickup_time": order["pickup_time"],
                "items": [
                    {
                        "item_id": item["item_id"],
                        "name": item["name"] or "餐點資料不存在",
                        "quantity": item["quantity"],
                        "price": item["price"]
                    }
                    for item in items
                ]
            })

    finally:
        conn.close()

    return {
        "status": "success",
        "data": result
    }

@router.patch("/{order_id}/status", summary="更新訂單狀態與預計完成時間")
def update_order_status(order_id: int, update_data: OrderStatusUpdate):
    conn = get_db_connection()
    cursor = conn.cursor()

    try:
        cursor.execute("SELECT * FROM orders WHERE id = ?", (order_id,))
        order = cursor.fetchone()

        if not order:
            raise HTTPException(
                status_code=404,
                detail=f"找不到編號為 {order_id} 的訂單。"
            )

        # 防止已取消的訂單再次修改狀態
        if order["status"] == "已取消":
            raise HTTPException(
                status_code=400,
                detail="已取消的訂單無法修改狀態。"
            )

        new_eta = (
            update_data.estimated_completion_time
            if update_data.estimated_completion_time is not None
            else order["estimated_completion_time"]
        )


        cursor.execute(
            """
            UPDATE orders
            SET status = ?, estimated_completion_time = ?
            WHERE id = ?
            """,
            (update_data.status, new_eta, order_id),
        )
        conn.commit()
    except HTTPException:
        conn.rollback()
        raise
    except Exception as e:
        conn.rollback()
        raise e
    finally:
        conn.close()

    return {
        "status": "success",
        "message": f"訂單 #{order_id} 狀態已更新為：{update_data.status}",
        "data": {
            "order_id": order_id,
            "status": update_data.status,
            "estimated_completion_time": new_eta,
        },
}