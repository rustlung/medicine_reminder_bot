"""
Клавиатуры для Telegram-бота.
Содержит Reply и Inline клавиатуры.
"""

from telegram import ReplyKeyboardMarkup, InlineKeyboardMarkup, InlineKeyboardButton


def get_main_keyboard() -> ReplyKeyboardMarkup:
    """Главная Reply клавиатура."""
    keyboard = [
        ["➕ Добавить лекарство", "📋 Список лекарств"],
        ["✏️ Редактировать", "🕒 Часовой пояс"],
        ["❓ Помощь"]
    ]
    return ReplyKeyboardMarkup(keyboard, resize_keyboard=True)


def get_cancel_keyboard() -> ReplyKeyboardMarkup:
    """Клавиатура с кнопкой отмены."""
    keyboard = [["❌ Отменить"]]
    return ReplyKeyboardMarkup(keyboard, resize_keyboard=True)


def get_timezone_keyboard() -> InlineKeyboardMarkup:
    """Inline клавиатура для выбора часового пояса."""
    timezones = [
        ("🇷🇺 Калининград (UTC+2)", "Europe/Kaliningrad"),
        ("🇷🇺 Москва (UTC+3)", "Europe/Moscow"),
        ("🇷🇺 Самара (UTC+4)", "Europe/Samara"),
        ("🇷🇺 Екатеринбург (UTC+5)", "Asia/Yekaterinburg"),
        ("🇷🇺 Уфа (UTC+6)", "Asia/Ufa"),
        ("🇷🇺 Новосибирск (UTC+7)", "Asia/Novosibirsk"),
        ("🇷🇺 Хабаровск (UTC+8)", "Asia/Khabarovsk"),
        ("🇷🇺 Якутск (UTC+9)", "Asia/Yakutsk"),
        ("🇷🇺 Владивосток (UTC+10)", "Asia/Vladivostok"),
        ("🇷🇺 Сахалин (UTC+11)", "Asia/Sakhalin"),
        ("🇷🇺 Камчатка (UTC+12)", "Asia/Kamchatka"),
        ("🌍 UTC", "UTC")
    ]
    
    keyboard = []
    for name, tz in timezones:
        keyboard.append([InlineKeyboardButton(name, callback_data=f"tz_{tz}")])
    
    return InlineKeyboardMarkup(keyboard)


def get_medicine_list_keyboard(medicines: list) -> InlineKeyboardMarkup:
    """
    Inline клавиатура со списком лекарств.
    
    Args:
        medicines: Список лекарств из БД
    """
    keyboard = []
    for med in medicines:
        button_text = f"💊 {med['name']} ({med['dosage']})"
        keyboard.append([InlineKeyboardButton(button_text, callback_data=f"med_{med['id']}")])
    
    return InlineKeyboardMarkup(keyboard)


def get_edit_medicine_keyboard(medicine_id: int) -> InlineKeyboardMarkup:
    """
    Inline клавиатура для редактирования лекарства.
    
    Args:
        medicine_id: ID лекарства
    """
    keyboard = [
        [InlineKeyboardButton("✏️ Название", callback_data=f"edit_name_{medicine_id}")],
        [InlineKeyboardButton("💉 Дозировка", callback_data=f"edit_dosage_{medicine_id}")],
        [InlineKeyboardButton("🕒 Время приёма", callback_data=f"edit_times_{medicine_id}")],
        [InlineKeyboardButton("📅 Количество дней", callback_data=f"edit_days_{medicine_id}")],
        [InlineKeyboardButton("🗑 Удалить", callback_data=f"delete_{medicine_id}")],
        [InlineKeyboardButton("◀️ Назад", callback_data="back_to_list")]
    ]
    return InlineKeyboardMarkup(keyboard)


def get_reminder_keyboard(medicine_id: int, reminder_time: str) -> InlineKeyboardMarkup:
    """
    Inline клавиатура для напоминания о приёме лекарства.
    
    Args:
        medicine_id: ID лекарства
        reminder_time: Время напоминания (для идентификации)
    """
    keyboard = [
        [InlineKeyboardButton("✅ Принял", callback_data=f"taken_{medicine_id}_{reminder_time}")],
        [InlineKeyboardButton("⏰ Напомнить позже (10 мин)", callback_data=f"snooze_{medicine_id}_{reminder_time}")]
    ]
    return InlineKeyboardMarkup(keyboard)


def get_confirm_keyboard() -> InlineKeyboardMarkup:
    """Клавиатура для подтверждения действия."""
    keyboard = [
        [InlineKeyboardButton("✅ Подтвердить", callback_data="confirm_yes")],
        [InlineKeyboardButton("❌ Отменить", callback_data="confirm_no")]
    ]
    return InlineKeyboardMarkup(keyboard)

