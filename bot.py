"""
Telegram-бот для напоминания о приёме лекарств.
Асинхронный бот с поддержкой часовых поясов и расписания.
"""

import os
import logging
import re
from datetime import datetime, time, timedelta
from typing import Dict, Any

import pytz
from dotenv import load_dotenv
from telegram import Update, ReplyKeyboardRemove
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ConversationHandler,
    ContextTypes,
    filters
)

import database as db
from keyboards import (
    get_main_keyboard,
    get_cancel_keyboard,
    get_timezone_keyboard,
    get_medicine_list_keyboard,
    get_edit_medicine_keyboard,
    get_reminder_keyboard,
    get_confirm_keyboard
)
from states import AddMedicineStates, EditMedicineStates, TimezoneStates

# Настройка логирования
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# Загрузка переменных окружения
load_dotenv()
BOT_TOKEN = os.getenv('BOT_TOKEN')

if not BOT_TOKEN:
    raise ValueError("Не найден BOT_TOKEN в переменных окружения!")

# Глобальное хранилище для временных данных пользователей
user_data_storage: Dict[int, Dict[str, Any]] = {}


# ==================== КОМАНДА /start ====================

async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик команды /start."""
    user_id = update.effective_user.id
    
    # Проверяем, существует ли пользователь
    user_tz = db.get_user_timezone(user_id)
    
    if user_tz:
        # Пользователь уже существует
        await update.message.reply_text(
            f"С возвращением! 👋\n\n"
            f"Ваш часовой пояс: {user_tz}\n\n"
            f"Используйте меню для управления лекарствами.",
            reply_markup=get_main_keyboard()
        )
    else:
        # Новый пользователь - запрашиваем timezone
        await update.message.reply_text(
            "Добро пожаловать в бот для напоминания о лекарствах! 💊\n\n"
            "Для начала выберите ваш часовой пояс:",
            reply_markup=get_timezone_keyboard()
        )
    
    return TimezoneStates.SELECT_TIMEZONE


async def set_timezone_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик выбора часового пояса."""
    query = update.callback_query
    await query.answer()
    
    user_id = update.effective_user.id
    timezone = query.data.replace("tz_", "")
    
    # Сохраняем пользователя с выбранным timezone
    db.add_user(user_id, timezone)
    
    await query.edit_message_text(
        f"✅ Часовой пояс установлен: {timezone}\n\n"
        f"Теперь вы можете добавлять лекарства!",
    )
    
    await context.bot.send_message(
        chat_id=user_id,
        text="Используйте меню для управления:",
        reply_markup=get_main_keyboard()
    )
    
    return ConversationHandler.END


# ==================== КОМАНДА /add (Добавление лекарства) ====================

async def add_medicine_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Начало добавления лекарства."""
    user_id = update.effective_user.id
    
    # Инициализируем временное хранилище для этого пользователя
    if user_id not in user_data_storage:
        user_data_storage[user_id] = {}
    
    user_data_storage[user_id]['add_medicine'] = {}
    
    await update.message.reply_text(
        "📝 Введите название лекарства:",
        reply_markup=get_cancel_keyboard()
    )
    
    return AddMedicineStates.NAME


async def add_medicine_name(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Получение названия лекарства."""
    user_id = update.effective_user.id
    name = update.message.text.strip()
    
    if name == "❌ Отменить":
        await update.message.reply_text(
            "Отменено.",
            reply_markup=get_main_keyboard()
        )
        return ConversationHandler.END
    
    if not name or len(name) < 2:
        await update.message.reply_text(
            "⚠️ Название должно содержать минимум 2 символа. Попробуйте снова:"
        )
        return AddMedicineStates.NAME
    
    user_data_storage[user_id]['add_medicine']['name'] = name
    
    await update.message.reply_text(
        f"✅ Название: {name}\n\n"
        f"💉 Введите дозировку (например: 1 таблетка, 5 мл, 2 капсулы):"
    )
    
    return AddMedicineStates.DOSAGE


async def add_medicine_dosage(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Получение дозировки."""
    user_id = update.effective_user.id
    dosage = update.message.text.strip()
    
    if dosage == "❌ Отменить":
        await update.message.reply_text(
            "Отменено.",
            reply_markup=get_main_keyboard()
        )
        return ConversationHandler.END
    
    if not dosage or len(dosage) < 2:
        await update.message.reply_text(
            "⚠️ Дозировка должна содержать минимум 2 символа. Попробуйте снова:"
        )
        return AddMedicineStates.DOSAGE
    
    user_data_storage[user_id]['add_medicine']['dosage'] = dosage
    
    await update.message.reply_text(
        f"✅ Дозировка: {dosage}\n\n"
        f"📅 Введите количество дней приёма (число):"
    )
    
    return AddMedicineStates.DAYS


async def add_medicine_days(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Получение количества дней."""
    user_id = update.effective_user.id
    days_text = update.message.text.strip()
    
    if days_text == "❌ Отменить":
        await update.message.reply_text(
            "Отменено.",
            reply_markup=get_main_keyboard()
        )
        return ConversationHandler.END
    
    try:
        days = int(days_text)
        if days < 1 or days > 365:
            raise ValueError
    except ValueError:
        await update.message.reply_text(
            "⚠️ Введите корректное число от 1 до 365:"
        )
        return AddMedicineStates.DAYS
    
    user_data_storage[user_id]['add_medicine']['days'] = days
    
    await update.message.reply_text(
        f"✅ Количество дней: {days}\n\n"
        f"🕒 Введите время приёма в формате HH:MM через запятую.\n"
        f"Например: 09:00, 14:00, 21:00"
    )
    
    return AddMedicineStates.TIMES


async def add_medicine_times(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Получение времени приёма."""
    user_id = update.effective_user.id
    times_text = update.message.text.strip()
    
    if times_text == "❌ Отменить":
        await update.message.reply_text(
            "Отменено.",
            reply_markup=get_main_keyboard()
        )
        return ConversationHandler.END
    
    # Парсим время
    times = []
    time_pattern = re.compile(r'^([0-1]?[0-9]|2[0-3]):([0-5][0-9])$')
    
    for time_str in times_text.split(','):
        time_str = time_str.strip()
        if not time_pattern.match(time_str):
            await update.message.reply_text(
                f"⚠️ Неверный формат времени: {time_str}\n"
                f"Используйте формат HH:MM (например: 09:00, 14:00)"
            )
            return AddMedicineStates.TIMES
        times.append(time_str)
    
    if not times:
        await update.message.reply_text(
            "⚠️ Необходимо указать хотя бы одно время приёма."
        )
        return AddMedicineStates.TIMES
    
    user_data_storage[user_id]['add_medicine']['times'] = times
    
    # Показываем сводку и просим подтверждения
    med_data = user_data_storage[user_id]['add_medicine']
    
    summary = (
        f"📋 Проверьте данные:\n\n"
        f"💊 Название: {med_data['name']}\n"
        f"💉 Дозировка: {med_data['dosage']}\n"
        f"📅 Дней: {med_data['days']}\n"
        f"🕒 Время приёма: {', '.join(med_data['times'])}\n\n"
        f"Всё верно?"
    )
    
    await update.message.reply_text(
        summary,
        reply_markup=get_confirm_keyboard()
    )
    
    return AddMedicineStates.CONFIRM


async def add_medicine_confirm(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Подтверждение и сохранение лекарства."""
    query = update.callback_query
    await query.answer()
    
    user_id = update.effective_user.id
    
    if query.data == "confirm_no":
        await query.edit_message_text("❌ Добавление отменено.")
        await context.bot.send_message(
            chat_id=user_id,
            text="Используйте меню:",
            reply_markup=get_main_keyboard()
        )
        user_data_storage[user_id].pop('add_medicine', None)
        return ConversationHandler.END
    
    # Сохраняем в БД
    med_data = user_data_storage[user_id]['add_medicine']
    
    medicine_id = db.add_medicine(
        user_id=user_id,
        name=med_data['name'],
        dosage=med_data['dosage'],
        days=med_data['days'],
        times=med_data['times']
    )
    
    if medicine_id:
        # Планируем напоминания
        await schedule_medicine_reminders(context, user_id, medicine_id)
        
        await query.edit_message_text(
            f"✅ Лекарство '{med_data['name']}' успешно добавлено!\n"
            f"Напоминания запланированы."
        )
    else:
        await query.edit_message_text(
            "❌ Ошибка при сохранении. Попробуйте снова."
        )
    
    await context.bot.send_message(
        chat_id=user_id,
        text="Используйте меню:",
        reply_markup=get_main_keyboard()
    )
    
    user_data_storage[user_id].pop('add_medicine', None)
    return ConversationHandler.END


# ==================== КОМАНДА /list (Список лекарств) ====================

async def list_medicines_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Показывает список активных лекарств."""
    user_id = update.effective_user.id
    medicines = db.get_user_medicines(user_id, active_only=True)
    
    if not medicines:
        await update.message.reply_text(
            "📋 У вас пока нет активных лекарств.\n"
            "Добавьте лекарство с помощью кнопки '➕ Добавить лекарство'."
        )
        return
    
    text = "📋 Ваши активные лекарства:\n\n"
    
    for med in medicines:
        end_date = med['start_date'] + timedelta(days=med['days'] - 1)
        days_left = (end_date - datetime.now().date()).days + 1
        
        text += (
            f"💊 {med['name']}\n"
            f"   Дозировка: {med['dosage']}\n"
            f"   Время: {', '.join(med['times'])}\n"
            f"   Осталось дней: {days_left}\n\n"
        )
    
    await update.message.reply_text(text)


# ==================== КОМАНДА /edit (Редактирование) ====================

async def edit_medicine_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Начало редактирования - выбор лекарства."""
    user_id = update.effective_user.id
    medicines = db.get_user_medicines(user_id, active_only=True)
    
    if not medicines:
        await update.message.reply_text(
            "📋 У вас нет активных лекарств для редактирования."
        )
        return ConversationHandler.END
    
    await update.message.reply_text(
        "Выберите лекарство для редактирования:",
        reply_markup=get_medicine_list_keyboard(medicines)
    )
    
    return EditMedicineStates.SELECT_MEDICINE


async def edit_medicine_select(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Выбор лекарства для редактирования."""
    query = update.callback_query
    await query.answer()
    
    medicine_id = int(query.data.replace("med_", ""))
    medicine = db.get_medicine_by_id(medicine_id)
    
    if not medicine:
        await query.edit_message_text("❌ Лекарство не найдено.")
        return ConversationHandler.END
    
    # Сохраняем ID выбранного лекарства
    user_id = update.effective_user.id
    if user_id not in user_data_storage:
        user_data_storage[user_id] = {}
    user_data_storage[user_id]['edit_medicine_id'] = medicine_id
    
    text = (
        f"💊 {medicine['name']}\n"
        f"💉 Дозировка: {medicine['dosage']}\n"
        f"🕒 Время: {', '.join(medicine['times'])}\n"
        f"📅 Дней: {medicine['days']}\n\n"
        f"Что хотите изменить?"
    )
    
    await query.edit_message_text(
        text,
        reply_markup=get_edit_medicine_keyboard(medicine_id)
    )
    
    return EditMedicineStates.SELECT_FIELD


async def edit_medicine_field(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка выбора поля для редактирования."""
    query = update.callback_query
    await query.answer()
    
    user_id = update.effective_user.id
    data = query.data
    
    if data == "back_to_list":
        medicines = db.get_user_medicines(user_id, active_only=True)
        await query.edit_message_text(
            "Выберите лекарство:",
            reply_markup=get_medicine_list_keyboard(medicines)
        )
        return EditMedicineStates.SELECT_MEDICINE
    
    if data.startswith("delete_"):
        medicine_id = int(data.replace("delete_", ""))
        medicine = db.get_medicine_by_id(medicine_id)
        
        if medicine:
            # Отменяем все задачи
            await cancel_medicine_reminders(context, medicine_id)
            db.delete_medicine(medicine_id, user_id)
            
            await query.edit_message_text(
                f"✅ Лекарство '{medicine['name']}' удалено."
            )
        else:
            await query.edit_message_text("❌ Ошибка при удалении.")
        
        await context.bot.send_message(
            chat_id=user_id,
            text="Используйте меню:",
            reply_markup=get_main_keyboard()
        )
        
        return ConversationHandler.END
    
    if data.startswith("edit_name_"):
        await query.edit_message_text(
            "✏️ Введите новое название лекарства:",
            reply_markup=None
        )
        await context.bot.send_message(
            chat_id=user_id,
            text="Или нажмите '❌ Отменить'",
            reply_markup=get_cancel_keyboard()
        )
        return EditMedicineStates.EDIT_NAME
    
    if data.startswith("edit_dosage_"):
        await query.edit_message_text(
            "💉 Введите новую дозировку:",
            reply_markup=None
        )
        await context.bot.send_message(
            chat_id=user_id,
            text="Или нажмите '❌ Отменить'",
            reply_markup=get_cancel_keyboard()
        )
        return EditMedicineStates.EDIT_DOSAGE
    
    if data.startswith("edit_times_"):
        await query.edit_message_text(
            "🕒 Введите новое время приёма (например: 09:00, 14:00):",
            reply_markup=None
        )
        await context.bot.send_message(
            chat_id=user_id,
            text="Или нажмите '❌ Отменить'",
            reply_markup=get_cancel_keyboard()
        )
        return EditMedicineStates.EDIT_TIMES
    
    if data.startswith("edit_days_"):
        await query.edit_message_text(
            "📅 Введите новое количество дней:",
            reply_markup=None
        )
        await context.bot.send_message(
            chat_id=user_id,
            text="Или нажмите '❌ Отменить'",
            reply_markup=get_cancel_keyboard()
        )
        return EditMedicineStates.EDIT_DAYS
    
    return EditMedicineStates.SELECT_FIELD


async def edit_medicine_name_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обновление названия."""
    user_id = update.effective_user.id
    new_name = update.message.text.strip()
    
    if new_name == "❌ Отменить":
        await update.message.reply_text(
            "Отменено.",
            reply_markup=get_main_keyboard()
        )
        return ConversationHandler.END
    
    medicine_id = user_data_storage[user_id].get('edit_medicine_id')
    
    if db.update_medicine(medicine_id, user_id, name=new_name):
        await update.message.reply_text(
            f"✅ Название обновлено на: {new_name}",
            reply_markup=get_main_keyboard()
        )
    else:
        await update.message.reply_text(
            "❌ Ошибка при обновлении.",
            reply_markup=get_main_keyboard()
        )
    
    return ConversationHandler.END


async def edit_medicine_dosage_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обновление дозировки."""
    user_id = update.effective_user.id
    new_dosage = update.message.text.strip()
    
    if new_dosage == "❌ Отменить":
        await update.message.reply_text(
            "Отменено.",
            reply_markup=get_main_keyboard()
        )
        return ConversationHandler.END
    
    medicine_id = user_data_storage[user_id].get('edit_medicine_id')
    
    if db.update_medicine(medicine_id, user_id, dosage=new_dosage):
        await update.message.reply_text(
            f"✅ Дозировка обновлена на: {new_dosage}",
            reply_markup=get_main_keyboard()
        )
    else:
        await update.message.reply_text(
            "❌ Ошибка при обновлении.",
            reply_markup=get_main_keyboard()
        )
    
    return ConversationHandler.END


async def edit_medicine_times_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обновление времени приёма."""
    user_id = update.effective_user.id
    times_text = update.message.text.strip()
    
    if times_text == "❌ Отменить":
        await update.message.reply_text(
            "Отменено.",
            reply_markup=get_main_keyboard()
        )
        return ConversationHandler.END
    
    # Парсим время
    times = []
    time_pattern = re.compile(r'^([0-1]?[0-9]|2[0-3]):([0-5][0-9])$')
    
    for time_str in times_text.split(','):
        time_str = time_str.strip()
        if not time_pattern.match(time_str):
            await update.message.reply_text(
                f"⚠️ Неверный формат времени: {time_str}\n"
                f"Попробуйте снова (например: 09:00, 14:00)"
            )
            return EditMedicineStates.EDIT_TIMES
        times.append(time_str)
    
    medicine_id = user_data_storage[user_id].get('edit_medicine_id')
    
    # Отменяем старые задачи и создаём новые
    await cancel_medicine_reminders(context, medicine_id)
    
    if db.update_medicine(medicine_id, user_id, times=times):
        await schedule_medicine_reminders(context, user_id, medicine_id)
        await update.message.reply_text(
            f"✅ Время обновлено на: {', '.join(times)}",
            reply_markup=get_main_keyboard()
        )
    else:
        await update.message.reply_text(
            "❌ Ошибка при обновлении.",
            reply_markup=get_main_keyboard()
        )
    
    return ConversationHandler.END


async def edit_medicine_days_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обновление количества дней."""
    user_id = update.effective_user.id
    days_text = update.message.text.strip()
    
    if days_text == "❌ Отменить":
        await update.message.reply_text(
            "Отменено.",
            reply_markup=get_main_keyboard()
        )
        return ConversationHandler.END
    
    try:
        days = int(days_text)
        if days < 1 or days > 365:
            raise ValueError
    except ValueError:
        await update.message.reply_text(
            "⚠️ Введите корректное число от 1 до 365:"
        )
        return EditMedicineStates.EDIT_DAYS
    
    medicine_id = user_data_storage[user_id].get('edit_medicine_id')
    
    if db.update_medicine(medicine_id, user_id, days=days):
        # Перепланируем напоминания
        await cancel_medicine_reminders(context, medicine_id)
        await schedule_medicine_reminders(context, user_id, medicine_id)
        
        await update.message.reply_text(
            f"✅ Количество дней обновлено на: {days}",
            reply_markup=get_main_keyboard()
        )
    else:
        await update.message.reply_text(
            "❌ Ошибка при обновлении.",
            reply_markup=get_main_keyboard()
        )
    
    return ConversationHandler.END


# ==================== КОМАНДА /timezone ====================

async def timezone_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Изменение часового пояса."""
    await update.message.reply_text(
        "🕒 Выберите новый часовой пояс:",
        reply_markup=get_timezone_keyboard()
    )
    
    return TimezoneStates.SELECT_TIMEZONE


async def timezone_change_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик изменения timezone."""
    query = update.callback_query
    await query.answer()
    
    user_id = update.effective_user.id
    timezone = query.data.replace("tz_", "")
    
    # Обновляем timezone
    if db.update_timezone(user_id, timezone):
        # Перепланируем все напоминания
        medicines = db.get_user_medicines(user_id, active_only=True)
        for med in medicines:
            await cancel_medicine_reminders(context, med['id'])
            await schedule_medicine_reminders(context, user_id, med['id'])
        
        await query.edit_message_text(
            f"✅ Часовой пояс обновлён на: {timezone}\n"
            f"Все напоминания перепланированы."
        )
    else:
        await query.edit_message_text("❌ Ошибка при обновлении.")
    
    await context.bot.send_message(
        chat_id=user_id,
        text="Используйте меню:",
        reply_markup=get_main_keyboard()
    )
    
    return ConversationHandler.END


# ==================== КОМАНДА /help ====================

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Показывает справку."""
    help_text = (
        "📖 *Справка по командам*\n\n"
        "➕ *Добавить лекарство* - добавить новое лекарство с расписанием\n"
        "📋 *Список лекарств* - показать все активные лекарства\n"
        "✏️ *Редактировать* - изменить данные лекарства\n"
        "🕒 *Часовой пояс* - изменить часовой пояс\n"
        "❓ *Помощь* - эта справка\n\n"
        "*Команды:*\n"
        "/start - начало работы\n"
        "/add - добавить лекарство\n"
        "/list - список лекарств\n"
        "/edit - редактировать\n"
        "/timezone - изменить часовой пояс\n"
        "/help - справка\n\n"
        "💡 *Как это работает:*\n"
        "1. Добавьте лекарство и укажите время приёма\n"
        "2. Бот будет напоминать вам вовремя\n"
        "3. Нажимайте '✅ Принял' после приёма\n"
        "4. Или '⏰ Напомнить позже' для отсрочки\n"
    )
    
    await update.message.reply_text(help_text, parse_mode='Markdown')


# ==================== НАПОМИНАНИЯ ====================

async def send_reminder(context: ContextTypes.DEFAULT_TYPE):
    """Отправляет напоминание о приёме лекарства."""
    job = context.job
    user_id = job.data['user_id']
    medicine_id = job.data['medicine_id']
    reminder_time = job.data['time']
    
    medicine = db.get_medicine_by_id(medicine_id)
    
    if not medicine:
        # Лекарство удалено
        return
    
    # Проверяем, не закончился ли курс
    end_date = medicine['start_date'] + timedelta(days=medicine['days'] - 1)
    if datetime.now().date() > end_date:
        # Курс закончился, отменяем все задачи
        await cancel_medicine_reminders(context, medicine_id)
        logger.info(f"Курс лекарства {medicine_id} завершён")
        return
    
    message = (
        f"💊 *Пора принять лекарство*\n\n"
        f"Название: {medicine['name']}\n"
        f"Дозировка: {medicine['dosage']}"
    )
    
    await context.bot.send_message(
        chat_id=user_id,
        text=message,
        parse_mode='Markdown',
        reply_markup=get_reminder_keyboard(medicine_id, reminder_time)
    )


async def reminder_taken_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик нажатия кнопки 'Принял'."""
    query = update.callback_query
    await query.answer("✅ Отлично! Приём зафиксирован.")
    
    # Парсим данные
    parts = query.data.replace("taken_", "").split("_")
    medicine_id = int(parts[0])
    
    # Записываем в лог
    db.log_taken(medicine_id, datetime.now())
    
    medicine = db.get_medicine_by_id(medicine_id)
    
    await query.edit_message_text(
        f"✅ Вы приняли лекарство '{medicine['name']}'\n"
        f"Время: {datetime.now().strftime('%H:%M')}"
    )


async def reminder_snooze_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик нажатия кнопки 'Напомнить позже'."""
    query = update.callback_query
    await query.answer("⏰ Хорошо, напомню через 10 минут")
    
    # Парсим данные
    parts = query.data.replace("snooze_", "").split("_")
    medicine_id = int(parts[0])
    reminder_time = parts[1]
    
    medicine = db.get_medicine_by_id(medicine_id)
    user_id = medicine['user_id']
    
    # Планируем напоминание через 10 минут
    context.job_queue.run_once(
        send_reminder,
        when=600,  # 10 минут = 600 секунд
        data={
            'user_id': user_id,
            'medicine_id': medicine_id,
            'time': reminder_time
        },
        name=f"snooze_{medicine_id}_{reminder_time}_{datetime.now().timestamp()}"
    )
    
    await query.edit_message_text(
        f"⏰ Напомню через 10 минут о лекарстве '{medicine['name']}'"
    )


# ==================== ПЛАНИРОВАНИЕ ЗАДАЧ ====================

async def schedule_medicine_reminders(
    context: ContextTypes.DEFAULT_TYPE,
    user_id: int,
    medicine_id: int
):
    """
    Планирует напоминания для лекарства.
    
    Args:
        context: Контекст бота
        user_id: ID пользователя
        medicine_id: ID лекарства
    """
    medicine = db.get_medicine_by_id(medicine_id)
    if not medicine:
        return
    
    user_tz = db.get_user_timezone(user_id)
    tz = pytz.timezone(user_tz)
    
    # Для каждого времени создаём повторяющуюся задачу
    for time_str in medicine['times']:
        hour, minute = map(int, time_str.split(':'))
        
        # Создаём time объект
        reminder_time = time(hour=hour, minute=minute, tzinfo=tz)
        
        # Планируем ежедневное напоминание
        job_name = f"medicine_{medicine_id}_{time_str.replace(':', '')}"
        
        # Удаляем старую задачу, если есть
        current_jobs = context.job_queue.get_jobs_by_name(job_name)
        for job in current_jobs:
            job.schedule_removal()
        
        # Создаём новую задачу
        context.job_queue.run_daily(
            send_reminder,
            time=reminder_time,
            days=(0, 1, 2, 3, 4, 5, 6),  # Каждый день
            data={
                'user_id': user_id,
                'medicine_id': medicine_id,
                'time': time_str
            },
            name=job_name
        )
        
        logger.info(f"Запланировано напоминание: {job_name}")


async def cancel_medicine_reminders(context: ContextTypes.DEFAULT_TYPE, medicine_id: int):
    """
    Отменяет все напоминания для лекарства.
    
    Args:
        context: Контекст бота
        medicine_id: ID лекарства
    """
    # Получаем все задачи, начинающиеся с medicine_{id}_
    all_jobs = context.job_queue.jobs()
    
    for job in all_jobs:
        if job.name and job.name.startswith(f"medicine_{medicine_id}_"):
            job.schedule_removal()
            logger.info(f"Отменена задача: {job.name}")


async def restore_all_reminders(application: Application):
    """
    Восстанавливает все напоминания при запуске бота.
    Вызывается после инициализации приложения.
    """
    medicines = db.get_all_active_medicines()
    
    for medicine in medicines:
        await schedule_medicine_reminders(
            application,
            medicine['user_id'],
            medicine['id']
        )
    
    logger.info(f"Восстановлено напоминаний для {len(medicines)} лекарств")


# ==================== ОБРАБОТЧИКИ КНОПОК МЕНЮ ====================

async def handle_reply_keyboard(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик нажатий Reply клавиатуры."""
    text = update.message.text
    
    if text == "➕ Добавить лекарство":
        return await add_medicine_start(update, context)
    elif text == "📋 Список лекарств":
        return await list_medicines_command(update, context)
    elif text == "✏️ Редактировать":
        return await edit_medicine_start(update, context)
    elif text == "🕒 Часовой пояс":
        return await timezone_command(update, context)
    elif text == "❓ Помощь":
        return await help_command(update, context)


# ==================== ОТМЕНА ДИАЛОГОВ ====================

async def cancel_conversation(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Отмена текущего диалога."""
    await update.message.reply_text(
        "❌ Действие отменено.",
        reply_markup=get_main_keyboard()
    )
    return ConversationHandler.END


# ==================== MAIN ====================

def main():
    """Основная функция запуска бота."""
    # Инициализируем базу данных
    db.init_db()
    
    # Создаём приложение
    application = Application.builder().token(BOT_TOKEN).build()
    
    # ConversationHandler для /start и выбора timezone
    start_conv_handler = ConversationHandler(
        entry_points=[CommandHandler('start', start_command)],
        states={
            TimezoneStates.SELECT_TIMEZONE: [
                CallbackQueryHandler(set_timezone_callback, pattern=r'^tz_')
            ]
        },
        fallbacks=[CommandHandler('cancel', cancel_conversation)],
        per_message=False
    )
    
    # ConversationHandler для добавления лекарства
    add_conv_handler = ConversationHandler(
        entry_points=[
            CommandHandler('add', add_medicine_start),
            MessageHandler(filters.Regex('^➕ Добавить лекарство$'), add_medicine_start)
        ],
        states={
            AddMedicineStates.NAME: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, add_medicine_name)
            ],
            AddMedicineStates.DOSAGE: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, add_medicine_dosage)
            ],
            AddMedicineStates.DAYS: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, add_medicine_days)
            ],
            AddMedicineStates.TIMES: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, add_medicine_times)
            ],
            AddMedicineStates.CONFIRM: [
                CallbackQueryHandler(add_medicine_confirm, pattern=r'^confirm_')
            ]
        },
        fallbacks=[
            CommandHandler('cancel', cancel_conversation),
            MessageHandler(filters.Regex('^❌ Отменить$'), cancel_conversation)
        ],
        per_message=False
    )
    
    # ConversationHandler для редактирования
    edit_conv_handler = ConversationHandler(
        entry_points=[
            CommandHandler('edit', edit_medicine_start),
            MessageHandler(filters.Regex('^✏️ Редактировать$'), edit_medicine_start)
        ],
        states={
            EditMedicineStates.SELECT_MEDICINE: [
                CallbackQueryHandler(edit_medicine_select, pattern=r'^med_')
            ],
            EditMedicineStates.SELECT_FIELD: [
                CallbackQueryHandler(edit_medicine_field)
            ],
            EditMedicineStates.EDIT_NAME: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, edit_medicine_name_handler)
            ],
            EditMedicineStates.EDIT_DOSAGE: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, edit_medicine_dosage_handler)
            ],
            EditMedicineStates.EDIT_TIMES: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, edit_medicine_times_handler)
            ],
            EditMedicineStates.EDIT_DAYS: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, edit_medicine_days_handler)
            ]
        },
        fallbacks=[
            CommandHandler('cancel', cancel_conversation),
            MessageHandler(filters.Regex('^❌ Отменить$'), cancel_conversation)
        ],
        per_message=False
    )
    
    # ConversationHandler для timezone
    timezone_conv_handler = ConversationHandler(
        entry_points=[
            CommandHandler('timezone', timezone_command),
            MessageHandler(filters.Regex('^🕒 Часовой пояс$'), timezone_command)
        ],
        states={
            TimezoneStates.SELECT_TIMEZONE: [
                CallbackQueryHandler(timezone_change_callback, pattern=r'^tz_')
            ]
        },
        fallbacks=[CommandHandler('cancel', cancel_conversation)],
        per_message=False
    )
    
    # Регистрация обработчиков
    application.add_handler(start_conv_handler)
    application.add_handler(add_conv_handler)
    application.add_handler(edit_conv_handler)
    application.add_handler(timezone_conv_handler)
    
    # Простые команды
    application.add_handler(CommandHandler('help', help_command))
    application.add_handler(CommandHandler('list', list_medicines_command))
    application.add_handler(MessageHandler(
        filters.Regex('^📋 Список лекарств$'),
        list_medicines_command
    ))
    application.add_handler(MessageHandler(
        filters.Regex('^❓ Помощь$'),
        help_command
    ))
    
    # Callback для напоминаний
    application.add_handler(CallbackQueryHandler(
        reminder_taken_callback,
        pattern=r'^taken_'
    ))
    application.add_handler(CallbackQueryHandler(
        reminder_snooze_callback,
        pattern=r'^snooze_'
    ))
    
    # Обработчик Reply клавиатуры (fallback)
    application.add_handler(MessageHandler(
        filters.TEXT & ~filters.COMMAND,
        handle_reply_keyboard
    ))
    
    # Восстанавливаем напоминания при запуске
    if application.job_queue is not None:
        async def restore_wrapper(context):
            await restore_all_reminders(application)
        
        application.job_queue.run_once(restore_wrapper, when=1)
        logger.info("🚀 Бот запущен с JobQueue!")
    else:
        logger.warning("⚠️ JobQueue не доступен. Напоминания не будут работать!")
        logger.warning("Установите: pip install python-telegram-bot[job-queue]")
    
    logger.info("🚀 Бот запущен!")
    
    # Запуск polling
    application.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == '__main__':
    main()

