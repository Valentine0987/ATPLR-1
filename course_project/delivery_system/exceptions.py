"""Власні винятки предметної області."""


class DeliveryError(Exception):
    """Базовий виняток системи доставки."""


class ValidationError(DeliveryError, ValueError):
    """Порушення бізнес-правила або некоректне значення атрибута."""


class InvalidStatusTransitionError(ValidationError):
    """Недопустимий перехід між статусами замовлення."""


class CourierBusyError(ValidationError):
    """Кур'єр уже виконує інше замовлення."""


class StorageError(DeliveryError):
    """Помилка читання або запису файлів даних."""


class EntityNotFoundError(DeliveryError, KeyError):
    """Об'єкт із заданим ідентифікатором не знайдено."""

    def __str__(self) -> str:
        return str(self.args[0]) if self.args else "Об'єкт не знайдено"
