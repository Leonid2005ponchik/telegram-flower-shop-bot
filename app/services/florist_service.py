import logging
import sqlite3
import json
from contextlib import closing
from datetime import datetime

from app.database.db import DATABASE


logger = logging.getLogger(__name__)
REQUEST_COLUMNS = """
    id, user_id, admin_id, status, created_at, request_type, product_id,
    notified_at, resolution, closed_at, extras, delivered_at, client_message,
    source_chat_id, source_message_id, delivery_details, related_request_id
"""


def _get_connection() -> sqlite3.Connection:
    connection = sqlite3.connect(DATABASE, timeout=10)
    connection.row_factory = sqlite3.Row
    return connection


def _request(connection: sqlite3.Connection, request_id: int) -> dict | None:
    row = connection.execute(
        f"SELECT {REQUEST_COLUMNS} FROM florist_requests WHERE id = ?",
        (request_id,),
    ).fetchone()
    return dict(row) if row else None


def get_request_by_user(user_id: int) -> dict | None:
    """Возвращает последнюю незакрытую заявку пользователя."""
    try:
        with closing(_get_connection()) as connection:
            row = connection.execute(
                f"""SELECT {REQUEST_COLUMNS} FROM florist_requests
                WHERE user_id = ? AND status IN ('new', 'in_progress')
                ORDER BY id DESC LIMIT 1""",
                (user_id,),
            ).fetchone()
            return dict(row) if row else None
    except sqlite3.Error:
        logger.exception("Не удалось получить заявку пользователя %s", user_id)
        return None


def get_request_by_id(request_id: int) -> dict | None:
    try:
        with closing(_get_connection()) as connection:
            return _request(connection, request_id)
    except sqlite3.Error:
        logger.exception("Не удалось получить заявку #%s", request_id)
        return None


def get_active_request(user_id: int) -> dict | None:
    try:
        with closing(_get_connection()) as connection:
            row = connection.execute(
                f"""SELECT {REQUEST_COLUMNS} FROM florist_requests
                WHERE user_id = ? AND status = 'in_progress'
                ORDER BY id DESC LIMIT 1""",
                (user_id,),
            ).fetchone()
            return dict(row) if row else None
    except sqlite3.Error:
        logger.exception("Не удалось получить активную заявку пользователя %s", user_id)
        return None


def create_request(
    user_id: int,
    client_message: str | None = None,
    source_chat_id: int | None = None,
    source_message_id: int | None = None,
) -> int | None:
    """Атомарно создаёт консультацию и сохраняет текст для повторной доставки."""
    connection = None
    try:
        connection = _get_connection()
        connection.execute("BEGIN IMMEDIATE")
        existing = connection.execute(
            """SELECT id FROM florist_requests
            WHERE user_id = ? AND status IN ('new', 'in_progress') LIMIT 1""",
            (user_id,),
        ).fetchone()
        if existing:
            connection.rollback()
            return None
        cursor = connection.execute(
            """INSERT INTO florist_requests
            (user_id, status, created_at, request_type, client_message,
             source_chat_id, source_message_id)
            VALUES (?, 'new', ?, 'consultation', ?, ?, ?)""",
            (
                user_id,
                datetime.now().isoformat(),
                client_message,
                source_chat_id,
                source_message_id,
            ),
        )
        connection.commit()
        return cursor.lastrowid
    except sqlite3.Error:
        if connection:
            connection.rollback()
        logger.exception("Не удалось создать заявку пользователя %s", user_id)
        return None
    finally:
        if connection:
            connection.close()


def create_order_request(
    user_id: int,
    product_id: int,
    extras: dict | None = None,
) -> dict | None:
    """Одной транзакцией создаёт заказ и резервирует ровно один свободный товар."""
    connection = None
    try:
        connection = _get_connection()
        connection.execute("BEGIN IMMEDIATE")
        existing = connection.execute(
            f"""SELECT {REQUEST_COLUMNS} FROM florist_requests
            WHERE user_id = ? AND status IN ('new', 'in_progress') LIMIT 1""",
            (user_id,),
        ).fetchone()
        # Повторно заказать второй товар при активном заказе нельзя. Обычную
        # консультацию ниже переиспользуем как заказ, сохраняя текущий диалог.
        if existing and existing["request_type"] == "order":
            connection.rollback()
            return None

        now = datetime.now().isoformat()
        reserved = connection.execute(
            """UPDATE assortment
            SET status = 'reserved', reserved_by = ?, reserved_at = ?
            WHERE id = ? AND status = 'published'""",
            (user_id, now, product_id),
        )
        if reserved.rowcount != 1:
            connection.rollback()
            return None

        encoded_extras = json.dumps(extras or {}, ensure_ascii=False)
        if existing:
            # Заказ продолжает уже созданное обращение: не появляется второй
            # параллельный чат, а назначенный флорист остаётся тем же.
            request_id = existing["id"]
            # В старых данных клиент мог назначить заявку самому себе, когда
            # его ID временно был административным. Такое назначение нельзя
            # переносить в покупку: возвращаем заказ в очередь флористов.
            self_assigned = existing["admin_id"] == user_id
            next_status = "new" if self_assigned else existing["status"]
            next_admin_id = None if self_assigned else existing["admin_id"]
            converted = connection.execute(
                """UPDATE florist_requests
                SET request_type = 'order', product_id = ?, extras = ?,
                    notified_at = NULL, status = ?, admin_id = ?
                WHERE id = ? AND request_type = 'consultation'
                  AND status IN ('new', 'in_progress')""",
                (
                    product_id,
                    encoded_extras,
                    next_status,
                    next_admin_id,
                    request_id,
                ),
            )
            if converted.rowcount != 1:
                connection.rollback()
                return None
        else:
            cursor = connection.execute(
                """INSERT INTO florist_requests
                (user_id, status, created_at, request_type, product_id, extras)
                VALUES (?, 'new', ?, 'order', ?, ?)""",
                (user_id, now, product_id, encoded_extras),
            )
            request_id = cursor.lastrowid
        connection.execute(
            """UPDATE assortment SET reserved_request_id = ?
            WHERE id = ? AND status = 'reserved' AND reserved_by = ?""",
            (request_id, product_id, user_id),
        )
        connection.commit()
        return _request(connection, request_id)
    except sqlite3.Error:
        if connection:
            connection.rollback()
        logger.exception("Не удалось создать заказ товара #%s", product_id)
        return None
    finally:
        if connection:
            connection.close()


def assign_request(request_id: int, admin_id: int) -> dict | None:
    """Закрепляет новую заявку только за одним флористом."""
    connection = None
    try:
        connection = _get_connection()
        connection.execute("BEGIN IMMEDIATE")
        cursor = connection.execute(
            """UPDATE florist_requests SET admin_id = ?, status = 'in_progress'
            WHERE id = ? AND status = 'new' AND user_id <> ?""",
            (admin_id, request_id, admin_id),
        )
        if cursor.rowcount != 1:
            connection.rollback()
            return None
        request = _request(connection, request_id)
        connection.commit()
        return request
    except sqlite3.Error:
        if connection:
            connection.rollback()
        logger.exception("Не удалось назначить заявку #%s", request_id)
        return None
    finally:
        if connection:
            connection.close()


def _release_product(connection: sqlite3.Connection, request: dict) -> None:
    if request["request_type"] == "order" and request["product_id"]:
        connection.execute(
            """UPDATE assortment
            SET status = 'published', reserved_by = NULL,
                reserved_request_id = NULL, reserved_at = NULL
            WHERE id = ? AND status = 'reserved' AND reserved_request_id = ?""",
            (request["product_id"], request["id"]),
        )


def close_request(request_id: int, admin_id: int) -> dict | None:
    """Закрывает диалог флористом и возвращает непроданный товар в каталог."""
    connection = None
    try:
        connection = _get_connection()
        connection.execute("BEGIN IMMEDIATE")
        request = _request(connection, request_id)
        if (
            not request
            or request["admin_id"] != admin_id
            or request["status"] != "in_progress"
            or request.get("resolution") == "purchased"
        ):
            connection.rollback()
            return None
        _release_product(connection, request)
        connection.execute(
            """UPDATE florist_requests
            SET status = 'closed', resolution = 'closed_by_florist', closed_at = ?
            WHERE id = ?""",
            (datetime.now().isoformat(), request_id),
        )
        connection.commit()
        request.update(status="closed", resolution="closed_by_florist")
        return request
    except sqlite3.Error:
        if connection:
            connection.rollback()
        logger.exception("Не удалось закрыть заявку #%s", request_id)
        return None
    finally:
        if connection:
            connection.close()


def cancel_order_by_user(user_id: int) -> dict | None:
    """Закрывает активный заказ клиента и атомарно возвращает товар в каталог."""
    connection = None
    try:
        connection = _get_connection()
        connection.execute("BEGIN IMMEDIATE")
        row = connection.execute(
            f"""SELECT {REQUEST_COLUMNS} FROM florist_requests
            WHERE user_id = ? AND request_type = 'order'
              AND status IN ('new', 'in_progress')
              AND resolution IS NULL
            ORDER BY id DESC LIMIT 1""",
            (user_id,),
        ).fetchone()
        if not row:
            connection.rollback()
            return None
        request = dict(row)
        _release_product(connection, request)
        connection.execute(
            """UPDATE florist_requests
            SET status = 'closed', resolution = 'cancelled_by_client', closed_at = ?
            WHERE id = ?""",
            (datetime.now().isoformat(), request["id"]),
        )
        connection.commit()
        request.update(status="closed", resolution="cancelled_by_client")
        return request
    except sqlite3.Error:
        if connection:
            connection.rollback()
        logger.exception("Не удалось отменить заказ пользователя %s", user_id)
        return None
    finally:
        if connection:
            connection.close()


def close_dialog_by_user(user_id: int, cancelled: bool = False) -> dict | None:
    """Закрывает клиентом консультацию или обращение по проблеме.

    Заказы обрабатываются отдельной отменой, чтобы зарезервированный товар
    возвращался в ассортимент только до подтверждения покупки.
    """
    connection = None
    try:
        connection = _get_connection()
        connection.execute("BEGIN IMMEDIATE")
        row = connection.execute(
            f"""SELECT {REQUEST_COLUMNS} FROM florist_requests
            WHERE user_id = ? AND request_type IN ('consultation', 'support')
              AND status IN ('new', 'in_progress')
            ORDER BY id DESC LIMIT 1""",
            (user_id,),
        ).fetchone()
        if not row:
            connection.rollback()
            return None
        request = dict(row)
        resolution = "cancelled_by_client" if cancelled else "closed_by_client"
        connection.execute(
            """UPDATE florist_requests
            SET status = 'closed', resolution = ?, closed_at = ?
            WHERE id = ? AND status IN ('new', 'in_progress')""",
            (resolution, datetime.now().isoformat(), request["id"]),
        )
        connection.commit()
        request.update(status="closed", resolution=resolution)
        return request
    except sqlite3.Error:
        if connection:
            connection.rollback()
        logger.exception("Не удалось закрыть диалог пользователя %s", user_id)
        return None
    finally:
        if connection:
            connection.close()


def save_order_delivery_details(
    user_id: int,
    request_id: int,
    details: str,
) -> bool:
    """Сохраняет адрес или договорённость перед подтверждением покупки."""
    if not details.strip():
        return False
    try:
        with closing(_get_connection()) as connection:
            cursor = connection.execute(
                """UPDATE florist_requests SET delivery_details = ?
                WHERE id = ? AND user_id = ? AND request_type = 'order'
                  AND status = 'in_progress' AND resolution IS NULL""",
                (details.strip(), request_id, user_id),
            )
            connection.commit()
            return cursor.rowcount == 1
    except sqlite3.Error:
        logger.exception("Не удалось сохранить адрес заказа #%s", request_id)
        return False


def create_support_request(
    user_id: int,
    order_id: int,
    client_message: str,
    source_chat_id: int | None = None,
    source_message_id: int | None = None,
) -> dict | None:
    """Создаёт отдельную заявку по доставленному заказу без изменения покупки."""
    connection = None
    try:
        connection = _get_connection()
        connection.execute("BEGIN IMMEDIATE")
        active = connection.execute(
            """SELECT 1 FROM florist_requests
            WHERE user_id = ? AND status IN ('new', 'in_progress') LIMIT 1""",
            (user_id,),
        ).fetchone()
        if active:
            connection.rollback()
            return None
        order = connection.execute(
            """SELECT product_id FROM florist_requests
            WHERE id = ? AND user_id = ? AND request_type = 'order'
              AND resolution = 'purchased' AND delivered_at IS NOT NULL""",
            (order_id, user_id),
        ).fetchone()
        if not order:
            connection.rollback()
            return None
        cursor = connection.execute(
            """INSERT INTO florist_requests
            (user_id, status, created_at, request_type, product_id,
             client_message, source_chat_id, source_message_id,
             related_request_id)
            VALUES (?, 'new', ?, 'support', ?, ?, ?, ?, ?)""",
            (
                user_id,
                datetime.now().isoformat(),
                order["product_id"],
                client_message,
                source_chat_id,
                source_message_id,
                order_id,
            ),
        )
        request_id = cursor.lastrowid
        connection.commit()
        return _request(connection, request_id)
    except sqlite3.Error:
        if connection:
            connection.rollback()
        logger.exception("Не удалось создать обращение по заказу #%s", order_id)
        return None
    finally:
        if connection:
            connection.close()


def confirm_order_by_user(user_id: int) -> dict | None:
    """Фиксирует покупку, но оставляет чат открытым до отметки доставки."""
    connection = None
    try:
        connection = _get_connection()
        connection.execute("BEGIN IMMEDIATE")
        row = connection.execute(
            f"""SELECT {REQUEST_COLUMNS} FROM florist_requests
            WHERE user_id = ? AND request_type = 'order' AND status = 'in_progress'
              AND resolution IS NULL
            ORDER BY id DESC LIMIT 1""",
            (user_id,),
        ).fetchone()
        if not row:
            connection.rollback()
            return None
        request = dict(row)
        sold = connection.execute(
            """UPDATE assortment
            SET status = 'sold', sold_at = ?, reserved_by = NULL,
                reserved_request_id = NULL, reserved_at = NULL
            WHERE id = ? AND status = 'reserved' AND reserved_request_id = ?""",
            (datetime.now().isoformat(), request["product_id"], request["id"]),
        )
        if sold.rowcount != 1:
            connection.rollback()
            return None
        connection.execute(
            """UPDATE florist_requests
            SET resolution = 'purchased'
            WHERE id = ?""",
            (request["id"],),
        )
        connection.commit()
        request.update(status="in_progress", resolution="purchased")
        return request
    except sqlite3.Error:
        if connection:
            connection.rollback()
        logger.exception("Не удалось подтвердить заказ пользователя %s", user_id)
        return None
    finally:
        if connection:
            connection.close()


def mark_order_delivered(request_id: int, admin_id: int) -> dict | None:
    """Фиксирует доставку только для купленного заказа назначенного флориста."""
    connection = None
    try:
        connection = _get_connection()
        connection.execute("BEGIN IMMEDIATE")
        cursor = connection.execute(
            """UPDATE florist_requests
            SET delivered_at = ?, status = 'closed', closed_at = ?
            WHERE id = ? AND admin_id = ? AND request_type = 'order'
              AND status = 'in_progress' AND resolution = 'purchased'
              AND delivered_at IS NULL""",
            (
                datetime.now().isoformat(),
                datetime.now().isoformat(),
                request_id,
                admin_id,
            ),
        )
        if cursor.rowcount != 1:
            connection.rollback()
            return None
        request = _request(connection, request_id)
        connection.commit()
        return request
    except sqlite3.Error:
        if connection:
            connection.rollback()
        logger.exception("Не удалось отметить доставку заказа #%s", request_id)
        return None
    finally:
        if connection:
            connection.close()


def get_delivered_order_for_user(request_id: int, user_id: int) -> dict | None:
    """Проверяет право клиента оставить отзыв о конкретной доставке."""
    try:
        with closing(_get_connection()) as connection:
            row = connection.execute(
                f"""SELECT {REQUEST_COLUMNS} FROM florist_requests
                WHERE id = ? AND user_id = ? AND request_type = 'order'
                  AND resolution = 'purchased' AND delivered_at IS NOT NULL""",
                (request_id, user_id),
            ).fetchone()
            return dict(row) if row else None
    except sqlite3.Error:
        logger.exception("Не удалось проверить доставленный заказ #%s", request_id)
        return None


def get_order_history(user_id: int) -> list[dict] | None:
    """Возвращает завершённые покупки клиента вместе с сохранёнными товарами."""
    try:
        with closing(_get_connection()) as connection:
            rows = connection.execute(
                """SELECT
                    request.id AS request_id,
                    request.closed_at AS purchased_at,
                    request.delivered_at,
                    request.extras,
                    product.id AS product_id,
                    product.title,
                    product.photo,
                    product.composition,
                    product.description,
                    product.price
                FROM florist_requests AS request
                JOIN assortment AS product ON product.id = request.product_id
                WHERE request.user_id = ?
                  AND request.request_type = 'order'
                  AND request.resolution = 'purchased'
                ORDER BY request.id DESC""",
                (user_id,),
            ).fetchall()
            return [dict(row) for row in rows]
    except sqlite3.Error:
        logger.exception("Не удалось получить историю заказов пользователя %s", user_id)
        return None


def cancel_new_request(request_id: int) -> bool:
    """Закрывает невзятую заявку; для заказа также снимает резерв."""
    connection = None
    try:
        connection = _get_connection()
        connection.execute("BEGIN IMMEDIATE")
        request = _request(connection, request_id)
        if not request or request["status"] != "new":
            connection.rollback()
            return False
        _release_product(connection, request)
        cursor = connection.execute(
            """UPDATE florist_requests
            SET status = 'closed', resolution = 'delivery_failed', closed_at = ?
            WHERE id = ? AND status = 'new'""",
            (datetime.now().isoformat(), request_id),
        )
        connection.commit()
        return cursor.rowcount == 1
    except sqlite3.Error:
        if connection:
            connection.rollback()
        logger.exception("Не удалось отменить новую заявку #%s", request_id)
        return False
    finally:
        if connection:
            connection.close()


def get_unnotified_order_requests() -> list[dict]:
    """Возвращает ночные заказы, которые ещё не были показаны флористам."""
    try:
        with closing(_get_connection()) as connection:
            rows = connection.execute(
                f"""SELECT {REQUEST_COLUMNS} FROM florist_requests
                WHERE request_type = 'order' AND status = 'new' AND notified_at IS NULL
                ORDER BY id"""
            ).fetchall()
            return [dict(row) for row in rows]
    except sqlite3.Error:
        logger.exception("Не удалось получить неотправленные заказы")
        return []


def get_unnotified_requests() -> list[dict]:
    """Возвращает все новые заявки, уведомление о которых ещё не доставлено."""
    try:
        with closing(_get_connection()) as connection:
            rows = connection.execute(
                f"""SELECT {REQUEST_COLUMNS} FROM florist_requests
                WHERE status = 'new' AND notified_at IS NULL
                ORDER BY id"""
            ).fetchall()
            return [dict(row) for row in rows]
    except sqlite3.Error:
        logger.exception("Не удалось получить очередь уведомлений флористам")
        return []


def mark_request_notified(request_id: int) -> bool:
    """Фиксирует доставку уведомления хотя бы одному флористу."""
    try:
        with closing(_get_connection()) as connection:
            cursor = connection.execute(
                """UPDATE florist_requests SET notified_at = ?
                WHERE id = ? AND notified_at IS NULL AND status = 'new'""",
                (datetime.now().isoformat(), request_id),
            )
            connection.commit()
            return cursor.rowcount == 1
    except sqlite3.Error:
        logger.exception("Не удалось отметить уведомление заявки #%s", request_id)
        return False
