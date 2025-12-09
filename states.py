"""
Состояния для ConversationHandler.
Используются для управления диалогами с пользователем.
"""

from enum import IntEnum


class AddMedicineStates(IntEnum):
    """Состояния для добавления лекарства."""
    NAME = 1
    DOSAGE = 2
    DAYS = 3
    TIMES = 4
    CONFIRM = 5


class EditMedicineStates(IntEnum):
    """Состояния для редактирования лекарства."""
    SELECT_MEDICINE = 1
    SELECT_FIELD = 2
    EDIT_NAME = 3
    EDIT_DOSAGE = 4
    EDIT_TIMES = 5
    EDIT_DAYS = 6


class TimezoneStates(IntEnum):
    """Состояния для установки часового пояса."""
    SELECT_TIMEZONE = 1

