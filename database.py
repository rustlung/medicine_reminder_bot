"""
Модуль для работы с базой данных SQLite.
Управляет пользователями и лекарствами.
"""

import sqlite3
import json
from datetime import datetime, date
from typing import Optional, List, Dict, Any
import logging

logger = logging.getLogger(__name__)

DB_NAME = "medicine_bot.db"


def get_connection():
    """Создаёт подключение к базе данных."""
    return sqlite3.connect(DB_NAME)


def init_db():
    """Инициализирует базу данных, создаёт таблицы."""
    conn = get_connection()
    cursor = conn.cursor()
    
    # Таблица пользователей
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            timezone TEXT NOT NULL DEFAULT 'UTC'
        )
    """)
    
    # Таблица лекарств
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS medicines (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            dosage TEXT NOT NULL,
            days INTEGER NOT NULL,
            times TEXT NOT NULL,
            start_date DATE NOT NULL,
            taken_log TEXT DEFAULT '[]',
            FOREIGN KEY (user_id) REFERENCES users (user_id)
        )
    """)
    
    conn.commit()
    conn.close()
    logger.info("База данных инициализирована")


def add_user(user_id: int, timezone: str = "UTC") -> bool:
    """
    Добавляет нового пользователя или обновляет существующего.
    
    Args:
        user_id: Telegram user ID
        timezone: Часовой пояс пользователя
        
    Returns:
        True если успешно
    """
    try:
        conn = get_connection()
        cursor = conn.cursor()
        
        cursor.execute("""
            INSERT OR REPLACE INTO users (user_id, timezone)
            VALUES (?, ?)
        """, (user_id, timezone))
        
        conn.commit()
        conn.close()
        logger.info(f"Пользователь {user_id} добавлен с timezone {timezone}")
        return True
    except Exception as e:
        logger.error(f"Ошибка при добавлении пользователя: {e}")
        return False


def get_user_timezone(user_id: int) -> Optional[str]:
    """
    Получает timezone пользователя.
    
    Args:
        user_id: Telegram user ID
        
    Returns:
        Timezone строка или None
    """
    try:
        conn = get_connection()
        cursor = conn.cursor()
        
        cursor.execute("SELECT timezone FROM users WHERE user_id = ?", (user_id,))
        result = cursor.fetchone()
        
        conn.close()
        return result[0] if result else None
    except Exception as e:
        logger.error(f"Ошибка при получении timezone: {e}")
        return None


def update_timezone(user_id: int, timezone: str) -> bool:
    """
    Обновляет timezone пользователя.
    
    Args:
        user_id: Telegram user ID
        timezone: Новый часовой пояс
        
    Returns:
        True если успешно
    """
    try:
        conn = get_connection()
        cursor = conn.cursor()
        
        cursor.execute("""
            UPDATE users SET timezone = ? WHERE user_id = ?
        """, (timezone, user_id))
        
        conn.commit()
        conn.close()
        logger.info(f"Timezone пользователя {user_id} обновлён на {timezone}")
        return True
    except Exception as e:
        logger.error(f"Ошибка при обновлении timezone: {e}")
        return False


def add_medicine(
    user_id: int,
    name: str,
    dosage: str,
    days: int,
    times: List[str],
    start_date: date = None
) -> Optional[int]:
    """
    Добавляет новое лекарство.
    
    Args:
        user_id: ID пользователя
        name: Название лекарства
        dosage: Дозировка
        days: Количество дней приёма
        times: Список времён приёма (["09:00", "14:00"])
        start_date: Дата начала (по умолчанию сегодня)
        
    Returns:
        ID созданного лекарства или None
    """
    try:
        if start_date is None:
            start_date = date.today()
            
        conn = get_connection()
        cursor = conn.cursor()
        
        times_json = json.dumps(times)
        
        cursor.execute("""
            INSERT INTO medicines (user_id, name, dosage, days, times, start_date, taken_log)
            VALUES (?, ?, ?, ?, ?, ?, '[]')
        """, (user_id, name, dosage, days, times_json, start_date.isoformat()))
        
        medicine_id = cursor.lastrowid
        conn.commit()
        conn.close()
        
        logger.info(f"Лекарство '{name}' добавлено для пользователя {user_id}, ID: {medicine_id}")
        return medicine_id
    except Exception as e:
        logger.error(f"Ошибка при добавлении лекарства: {e}")
        return None


def get_user_medicines(user_id: int, active_only: bool = True) -> List[Dict[str, Any]]:
    """
    Получает список лекарств пользователя.
    
    Args:
        user_id: ID пользователя
        active_only: Показывать только активные лекарства
        
    Returns:
        Список словарей с данными о лекарствах
    """
    try:
        conn = get_connection()
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT id, user_id, name, dosage, days, times, start_date, taken_log
            FROM medicines
            WHERE user_id = ?
        """, (user_id,))
        
        rows = cursor.fetchall()
        conn.close()
        
        medicines = []
        today = date.today()
        
        for row in rows:
            medicine = {
                'id': row[0],
                'user_id': row[1],
                'name': row[2],
                'dosage': row[3],
                'days': row[4],
                'times': json.loads(row[5]),
                'start_date': datetime.strptime(row[6], '%Y-%m-%d').date(),
                'taken_log': json.loads(row[7])
            }
            
            # Проверяем, активно ли лекарство
            end_date = medicine['start_date']
            from datetime import timedelta
            end_date = end_date + timedelta(days=medicine['days'] - 1)
            
            if active_only:
                if today <= end_date:
                    medicines.append(medicine)
            else:
                medicines.append(medicine)
        
        return medicines
    except Exception as e:
        logger.error(f"Ошибка при получении лекарств: {e}")
        return []


def get_medicine_by_id(medicine_id: int) -> Optional[Dict[str, Any]]:
    """
    Получает лекарство по ID.
    
    Args:
        medicine_id: ID лекарства
        
    Returns:
        Словарь с данными о лекарстве или None
    """
    try:
        conn = get_connection()
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT id, user_id, name, dosage, days, times, start_date, taken_log
            FROM medicines
            WHERE id = ?
        """, (medicine_id,))
        
        row = cursor.fetchone()
        conn.close()
        
        if not row:
            return None
        
        medicine = {
            'id': row[0],
            'user_id': row[1],
            'name': row[2],
            'dosage': row[3],
            'days': row[4],
            'times': json.loads(row[5]),
            'start_date': datetime.strptime(row[6], '%Y-%m-%d').date(),
            'taken_log': json.loads(row[7])
        }
        
        return medicine
    except Exception as e:
        logger.error(f"Ошибка при получении лекарства: {e}")
        return None


def update_medicine(
    medicine_id: int,
    user_id: int,
    name: str = None,
    dosage: str = None,
    days: int = None,
    times: List[str] = None
) -> bool:
    """
    Обновляет данные лекарства.
    
    Args:
        medicine_id: ID лекарства
        user_id: ID пользователя (для проверки)
        name: Новое название (опционально)
        dosage: Новая дозировка (опционально)
        days: Новое количество дней (опционально)
        times: Новые времена приёма (опционально)
        
    Returns:
        True если успешно
    """
    try:
        conn = get_connection()
        cursor = conn.cursor()
        
        # Получаем текущие данные
        cursor.execute("SELECT * FROM medicines WHERE id = ? AND user_id = ?", 
                      (medicine_id, user_id))
        if not cursor.fetchone():
            conn.close()
            return False
        
        updates = []
        params = []
        
        if name is not None:
            updates.append("name = ?")
            params.append(name)
        if dosage is not None:
            updates.append("dosage = ?")
            params.append(dosage)
        if days is not None:
            updates.append("days = ?")
            params.append(days)
        if times is not None:
            updates.append("times = ?")
            params.append(json.dumps(times))
        
        if not updates:
            conn.close()
            return True
        
        params.extend([medicine_id, user_id])
        query = f"UPDATE medicines SET {', '.join(updates)} WHERE id = ? AND user_id = ?"
        
        cursor.execute(query, params)
        conn.commit()
        conn.close()
        
        logger.info(f"Лекарство {medicine_id} обновлено")
        return True
    except Exception as e:
        logger.error(f"Ошибка при обновлении лекарства: {e}")
        return False


def delete_medicine(medicine_id: int, user_id: int) -> bool:
    """
    Удаляет лекарство.
    
    Args:
        medicine_id: ID лекарства
        user_id: ID пользователя (для проверки)
        
    Returns:
        True если успешно
    """
    try:
        conn = get_connection()
        cursor = conn.cursor()
        
        cursor.execute("""
            DELETE FROM medicines WHERE id = ? AND user_id = ?
        """, (medicine_id, user_id))
        
        deleted = cursor.rowcount > 0
        conn.commit()
        conn.close()
        
        if deleted:
            logger.info(f"Лекарство {medicine_id} удалено")
        return deleted
    except Exception as e:
        logger.error(f"Ошибка при удалении лекарства: {e}")
        return False


def log_taken(medicine_id: int, taken_datetime: datetime) -> bool:
    """
    Записывает факт приёма лекарства.
    
    Args:
        medicine_id: ID лекарства
        taken_datetime: Дата и время приёма
        
    Returns:
        True если успешно
    """
    try:
        conn = get_connection()
        cursor = conn.cursor()
        
        # Получаем текущий лог
        cursor.execute("SELECT taken_log FROM medicines WHERE id = ?", (medicine_id,))
        row = cursor.fetchone()
        
        if not row:
            conn.close()
            return False
        
        taken_log = json.loads(row[0])
        taken_log.append(taken_datetime.isoformat())
        
        # Обновляем лог
        cursor.execute("""
            UPDATE medicines SET taken_log = ? WHERE id = ?
        """, (json.dumps(taken_log), medicine_id))
        
        conn.commit()
        conn.close()
        
        logger.info(f"Записан приём лекарства {medicine_id} в {taken_datetime}")
        return True
    except Exception as e:
        logger.error(f"Ошибка при записи приёма: {e}")
        return False


def get_all_active_medicines() -> List[Dict[str, Any]]:
    """
    Получает все активные лекарства всех пользователей.
    Используется для восстановления задач при перезапуске бота.
    
    Returns:
        Список всех активных лекарств
    """
    try:
        conn = get_connection()
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT id, user_id, name, dosage, days, times, start_date, taken_log
            FROM medicines
        """)
        
        rows = cursor.fetchall()
        conn.close()
        
        medicines = []
        today = date.today()
        
        for row in rows:
            medicine = {
                'id': row[0],
                'user_id': row[1],
                'name': row[2],
                'dosage': row[3],
                'days': row[4],
                'times': json.loads(row[5]),
                'start_date': datetime.strptime(row[6], '%Y-%m-%d').date(),
                'taken_log': json.loads(row[7])
            }
            
            # Проверяем, активно ли лекарство
            from datetime import timedelta
            end_date = medicine['start_date'] + timedelta(days=medicine['days'] - 1)
            
            if today <= end_date:
                medicines.append(medicine)
        
        return medicines
    except Exception as e:
        logger.error(f"Ошибка при получении всех лекарств: {e}")
        return []

