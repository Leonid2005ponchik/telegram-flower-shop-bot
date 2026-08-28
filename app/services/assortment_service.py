import logging
import sqlite3
from contextlib import closing
from datetime import datetime

from app.database.db import DATABASE
from app.validator.content import (
    PRODUCT_COMPOSITION_MAX,
    PRODUCT_DESCRIPTION_MAX,
    PRODUCT_TITLE_MAX,
)


logger = logging.getLogger(__name__)

PRODUCT_COLUMNS = """
    id, category, title, photo, composition, description, price, created_at,
    status, published_at, reserved_by, reserved_request_id, reserved_at, sold_at
"""


def _connection() -> sqlite3.Connection:
    connection = sqlite3.connect(DATABASE, timeout=10)
    connection.row_factory = sqlite3.Row
    return connection


def save_product(
    category: str,
    title: str,
    photo: str | None,
    composition: str,
    description: str,
    price: int,
) -> bool:
    """Сохраняет новый товар как черновик, пока администратор его не опубликует."""
    if not title.strip() or len(title.strip()) > PRODUCT_TITLE_MAX:
        return False
    if not composition.strip() or len(composition.strip()) > PRODUCT_COMPOSITION_MAX:
        return False
    if len((description or "").strip()) > PRODUCT_DESCRIPTION_MAX:
        return False
    try:
        with closing(_connection()) as connection:
            connection.execute(
                """
                INSERT INTO assortment (
                    category, title, photo, composition, description, price,
                    created_at, status
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, 'draft')
                """,
                (
                    category,
                    title,
                    photo,
                    composition,
                    description,
                    price,
                    datetime.now().isoformat(),
                ),
            )
            connection.commit()
        return True
    except sqlite3.Error:
        logger.exception("Не удалось сохранить товар %r", title)
        return False


def get_products(category: str | None = None) -> list[dict]:
    """Возвращает администратору товары всех статусов, включая историю продаж."""
    try:
        with closing(_connection()) as connection:
            if category:
                rows = connection.execute(
                    f"""SELECT {PRODUCT_COLUMNS} FROM assortment
                    WHERE category = ? ORDER BY id DESC""",
                    (category,),
                ).fetchall()
            else:
                rows = connection.execute(
                    f"SELECT {PRODUCT_COLUMNS} FROM assortment ORDER BY id DESC"
                ).fetchall()
            return [dict(row) for row in rows]
    except sqlite3.Error:
        logger.exception("Не удалось получить товары категории %r", category)
        return []


def get_published_products(category: str) -> list[dict]:
    """Возвращает клиенту только опубликованные и ещё не занятые позиции."""
    try:
        with closing(_connection()) as connection:
            rows = connection.execute(
                f"""SELECT {PRODUCT_COLUMNS} FROM assortment
                WHERE category = ? AND status = 'published'
                ORDER BY id DESC""",
                (category,),
            ).fetchall()
            return [dict(row) for row in rows]
    except sqlite3.Error:
        logger.exception("Не удалось получить опубликованные товары %r", category)
        return []


def get_product_by_id(product_id: int) -> dict | None:
    """Возвращает товар любого статуса по ID."""
    try:
        with closing(_connection()) as connection:
            row = connection.execute(
                f"SELECT {PRODUCT_COLUMNS} FROM assortment WHERE id = ?",
                (product_id,),
            ).fetchone()
            return dict(row) if row else None
    except sqlite3.Error:
        logger.exception("Не удалось получить товар #%s", product_id)
        return None


def publish_product(product_id: int) -> bool:
    """Публикует только черновик; проданную позицию случайно вернуть нельзя."""
    try:
        with closing(_connection()) as connection:
            cursor = connection.execute(
                """
                UPDATE assortment
                SET status = 'published', published_at = ?
                WHERE id = ? AND status = 'draft'
                """,
                (datetime.now().isoformat(), product_id),
            )
            connection.commit()
            return cursor.rowcount == 1
    except sqlite3.Error:
        logger.exception("Не удалось опубликовать товар #%s", product_id)
        return False


def mark_product_sold_offline(product_id: int) -> bool:
    """Скрывает проданный в магазине товар, сохраняя его в истории категории."""
    try:
        with closing(_connection()) as connection:
            cursor = connection.execute(
                """
                UPDATE assortment
                SET status = 'sold', sold_at = ?
                WHERE id = ? AND status = 'published'
                """,
                (datetime.now().isoformat(), product_id),
            )
            connection.commit()
            return cursor.rowcount == 1
    except sqlite3.Error:
        logger.exception(
            "Не удалось отметить товар #%s проданным в магазине", product_id
        )
        return False


def unpublish_product(product_id: int) -> bool:
    """Возвращает свободный опубликованный товар в черновики без потери данных."""
    try:
        with closing(_connection()) as connection:
            cursor = connection.execute(
                """
                UPDATE assortment
                SET status = 'draft', published_at = NULL
                WHERE id = ? AND status = 'published'
                """,
                (product_id,),
            )
            connection.commit()
            return cursor.rowcount == 1
    except sqlite3.Error:
        logger.exception("Не удалось снять товар #%s с публикации", product_id)
        return False


def delete_product(product_id: int) -> bool:
    """Физически удаляет только черновик; опубликованная история защищена."""
    try:
        with closing(_connection()) as connection:
            cursor = connection.execute(
                """DELETE FROM assortment
                WHERE id = ? AND status = 'draft'""",
                (product_id,),
            )
            connection.commit()
            return cursor.rowcount == 1
    except sqlite3.Error:
        logger.exception("Не удалось удалить товар #%s", product_id)
        return False


def update_product_field(product_id: int, field: str, value) -> bool:
    """Изменяет разрешённое поле только у черновика или свободного товара."""
    allowed_fields = {"title", "photo", "composition", "description", "price"}
    if field not in allowed_fields:
        logger.error("Запрещённое поле товара: %s", field)
        return False
    limits = {
        "title": PRODUCT_TITLE_MAX,
        "composition": PRODUCT_COMPOSITION_MAX,
        "description": PRODUCT_DESCRIPTION_MAX,
    }
    if field in limits:
        cleaned = str(value).strip()
        if field != "description" and not cleaned:
            return False
        if len(cleaned) > limits[field]:
            return False

    try:
        with closing(_connection()) as connection:
            cursor = connection.execute(
                f"""UPDATE assortment SET {field} = ?
                WHERE id = ? AND status IN ('draft', 'published')""",
                (value, product_id),
            )
            connection.commit()
            return cursor.rowcount == 1
    except sqlite3.Error:
        logger.exception("Не удалось изменить поле %s товара #%s", field, product_id)
        return False
