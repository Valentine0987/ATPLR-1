"""Перелічувані типи предметної області."""
from enum import Enum


class OrderStatus(Enum):
    """Стан замовлення з правилами допустимих переходів."""

    CREATED = "Створено"
    ACCEPTED = "Прийнято"
    IN_DELIVERY = "В дорозі"
    DELIVERED = "Доставлено"
    CANCELLED = "Скасовано"

    @property
    def is_active(self) -> bool:
        """Замовлення прийнято кур'єром і ще не завершено."""
        return self in (OrderStatus.ACCEPTED, OrderStatus.IN_DELIVERY)

    @property
    def is_final(self) -> bool:
        """Замовлення завершено, подальші зміни неможливі."""
        return self in (OrderStatus.DELIVERED, OrderStatus.CANCELLED)

    def can_move_to(self, new_status: "OrderStatus") -> bool:
        """Перевіряє, чи дозволений перехід у новий статус."""
        return new_status in _TRANSITIONS[self]

    def allowed_next(self) -> tuple["OrderStatus", ...]:
        """Повертає перелік статусів, у які можна перейти."""
        return _TRANSITIONS[self]


_TRANSITIONS = {
    OrderStatus.CREATED: (OrderStatus.ACCEPTED, OrderStatus.CANCELLED),
    OrderStatus.ACCEPTED: (OrderStatus.IN_DELIVERY, OrderStatus.CANCELLED),
    OrderStatus.IN_DELIVERY: (OrderStatus.DELIVERED, OrderStatus.CANCELLED),
    OrderStatus.DELIVERED: (),
    OrderStatus.CANCELLED: (),
}


class DeliveryType(Enum):
    """Тип доставки."""

    STANDARD = "Стандартна"
    EXPRESS = "Експрес"


class SortKey(Enum):
    """Критерій сортування доставок."""

    COST = "Вартість"
    TIME = "Час доставки"
    PRIORITY = "Пріоритет"
    DISTANCE = "Відстань"
