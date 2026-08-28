import logging
import sqlite3
from contextlib import closing
from datetime import datetime

from app.database.db import get_connection
from app.validator.content import REVIEW_TEXT_MAX


logger = logging.getLogger(__name__)


def save_review(
    user_id: int,
    request_id: int,
    rating: int,
    text: str,
    photo: str | None,
) -> bool:
    """Автоматически публикует обезличенный положительный отзыв 4–5 звёзд."""
    if (
        rating not in range(1, 6)
        or not text.strip()
        or len(text.strip()) > REVIEW_TEXT_MAX
    ):
        return False
    connection = None
    try:
        connection = get_connection()
        # INSERT ... SELECT дополнительно проверяет право на отзыв на уровне БД:
        # заказ принадлежит пользователю, куплен и действительно доставлен.
        cursor = connection.execute(
            """INSERT INTO reviews
            (user_id, request_id, rating, text, photo, created_at, is_published)
            SELECT ?, ?, ?, ?, ?, ?, ?
            WHERE EXISTS (
                SELECT 1 FROM florist_requests
                WHERE id = ? AND user_id = ? AND request_type = 'order'
                  AND resolution = 'purchased' AND delivered_at IS NOT NULL
            )""",
            (
                user_id,
                request_id,
                rating,
                text.strip(),
                photo,
                datetime.now().isoformat(),
                1 if rating >= 4 else 0,
                request_id,
                user_id,
            ),
        )
        connection.commit()
        return cursor.rowcount == 1
    except sqlite3.IntegrityError:
        if connection:
            connection.rollback()
        logger.info("Отзыв для заказа #%s уже существует", request_id)
        return False
    except sqlite3.Error:
        if connection:
            connection.rollback()
        logger.exception("Не удалось сохранить отзыв заказа #%s", request_id)
        return False
    finally:
        if connection:
            connection.close()


def set_review_publication(review_id: int, published: bool) -> bool:
    """Публикует положительный отзыв с фото или без него либо скрывает любой."""
    try:
        with closing(get_connection()) as connection:
            if published:
                cursor = connection.execute(
                    """UPDATE reviews SET is_published = 1
                    WHERE id = ? AND rating >= 4""",
                    (review_id,),
                )
            else:
                cursor = connection.execute(
                    "UPDATE reviews SET is_published = 0 WHERE id = ?",
                    (review_id,),
                )
            connection.commit()
            return cursor.rowcount == 1
    except sqlite3.Error:
        logger.exception("Не удалось изменить публикацию отзыва #%s", review_id)
        return False


def review_exists(request_id: int) -> bool:
    try:
        with closing(get_connection()) as connection:
            return connection.execute(
                "SELECT 1 FROM reviews WHERE request_id = ? LIMIT 1",
                (request_id,),
            ).fetchone() is not None
    except sqlite3.Error:
        logger.exception("Не удалось проверить отзыв заказа #%s", request_id)
        return False


def get_all_reviews() -> list[dict] | None:
    """Возвращает администраторам все отзывы, включая низкие оценки."""
    try:
        with closing(get_connection()) as connection:
            connection.row_factory = sqlite3.Row
            rows = connection.execute(
                """SELECT id, user_id, request_id, rating, text, photo,
                created_at, is_published FROM reviews ORDER BY id DESC"""
            ).fetchall()
            return [dict(row) for row in rows]
    except sqlite3.Error:
        logger.exception("Не удалось получить все отзывы")
        return None


def get_public_reviews() -> list[dict] | None:
    """Возвращает только хорошие обезличенные отзывы для клиентского меню."""
    try:
        with closing(get_connection()) as connection:
            connection.row_factory = sqlite3.Row
            rows = connection.execute(
                """SELECT id, rating, text, photo, created_at FROM reviews
                WHERE is_published = 1 AND rating >= 4
                ORDER BY id DESC"""
            ).fetchall()
            return [dict(row) for row in rows]
    except sqlite3.Error:
        logger.exception("Не удалось получить публичные отзывы")
        return None
