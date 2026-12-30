"""Моделі предметної області: сутності, замовлення та ієрархія доставок."""
import re
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Optional

from .enums import DeliveryType, OrderStatus
from .exceptions import InvalidStatusTransitionError, ValidationError

PHONE_PATTERN = re.compile(r"\+?\d{10,13}")


@dataclass
class Customer:
    """Клієнт сервісу доставки."""

    customer_id: str
    name: str
    phone: str
    address: str

    def __post_init__(self):
        if not self.name.strip():
            raise ValidationError("Ім'я клієнта не може бути порожнім!")
        if not self.address.strip():
            raise ValidationError("Адреса доставки не може бути порожньою!")
        if not PHONE_PATTERN.fullmatch(self.phone.strip()):
            raise ValidationError("Телефон має містити від 10 до 13 цифр (допускається знак +)!")


@dataclass
class Restaurant:
    """Заклад харчування, з якого виконується замовлення."""

    restaurant_id: str
    name: str
    address: str
    rating: float = 5.0

    def __post_init__(self):
        if not self.name.strip():
            raise ValidationError("Назва ресторану не може бути порожньою!")
        if not 0 <= self.rating <= 5:
            raise ValidationError("Рейтинг ресторану має бути в межах від 0 до 5!")

    def __str__(self) -> str:
        return f"{self.restaurant_id}: {self.name} ({self.address}), рейтинг {self.rating}"


@dataclass
class Courier:
    """Кур'єр, який виконує доставки."""

    courier_id: str
    name: str
    phone: str
    is_busy: bool = False
    completed_orders: int = 0

    def __post_init__(self):
        if not self.name.strip():
            raise ValidationError("Ім'я кур'єра не може бути порожнім!")
        if not PHONE_PATTERN.fullmatch(self.phone.strip()):
            raise ValidationError("Телефон має містити від 10 до 13 цифр (допускається знак +)!")

    def __str__(self) -> str:
        state = "зайнятий" if self.is_busy else "вільний"
        return f"{self.courier_id}: {self.name}, {self.phone}, {state}"


@dataclass(frozen=True)
class StatusRecord:
    """Запис в історії змін статусу замовлення."""

    changed_at: datetime
    old_status: Optional[OrderStatus]
    new_status: OrderStatus
    note: str = ""


@dataclass(frozen=True)
class Statistics:
    """Підсумкова статистика роботи системи."""

    total: int
    by_status: dict
    by_type: dict
    average_cost: float
    average_time: float
    revenue: float
    overdue: int
    busy_couriers: int


class Order:
    """Замовлення клієнта із захищеним станом та історією статусів."""

    MAX_WEIGHT_KG = 30.0

    def __init__(self, order_id: str, customer: Customer, restaurant: Restaurant,
                 items_cost: float, weight_kg: float, created_at: Optional[datetime] = None):
        if not order_id or not order_id.strip():
            raise ValidationError("Ідентифікатор замовлення не може бути порожнім!")
        self._order_id = order_id.strip()
        self.customer = customer
        self.restaurant = restaurant
        self.items_cost = items_cost
        self.weight_kg = weight_kg
        self.created_at = created_at or datetime.now()
        self._status = OrderStatus.CREATED
        self.history = [StatusRecord(self.created_at, None, OrderStatus.CREATED, "Замовлення створено")]

    @staticmethod
    def _number(value, name: str) -> float:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValidationError(f"{name} має бути числом!")
        return float(value)

    @property
    def order_id(self) -> str:
        return self._order_id

    @property
    def items_cost(self) -> float:
        return self._items_cost

    @items_cost.setter
    def items_cost(self, value: float):
        value = self._number(value, "Вартість страв")
        if value <= 0:
            raise ValidationError("Вартість страв повинна бути більшою за 0 грн!")
        self._items_cost = value

    @property
    def weight_kg(self) -> float:
        return self._weight_kg

    @weight_kg.setter
    def weight_kg(self, value: float):
        value = self._number(value, "Вага замовлення")
        if not 0 < value <= self.MAX_WEIGHT_KG:
            raise ValidationError(f"Вага замовлення повинна бути в межах від 0.1 до {self.MAX_WEIGHT_KG:g} кг!")
        self._weight_kg = value

    @property
    def status(self) -> OrderStatus:
        return self._status

    def change_status(self, new_status: OrderStatus, note: str = "", when: Optional[datetime] = None):
        """Змінює статус за правилами переходів і записує подію в історію."""
        if not self._status.can_move_to(new_status):
            raise InvalidStatusTransitionError(
                f"Перехід «{self._status.value}» → «{new_status.value}» неможливий!")
        self.history.append(StatusRecord(when or datetime.now(), self._status, new_status, note))
        self._status = new_status

    def __str__(self) -> str:
        return (f"Замовлення {self._order_id}: {self.customer.name}, {self.restaurant.name}, "
                f"страви {self._items_cost:.2f} грн, {self._status.value}")

    def __repr__(self) -> str:
        return (f"Order(order_id={self._order_id!r}, customer={self.customer.name!r}, "
                f"items_cost={self._items_cost}, status={self._status.name})")


class Delivery(ABC):
    """Базовий клас доставки: спільні дані та інтерфейс для нащадків."""

    MAX_DISTANCE_KM = 50.0
    delivery_type: DeliveryType

    def __init__(self, order: Order, distance_km: float):
        self.order = order
        self.distance_km = distance_km
        self.courier: Optional[Courier] = None
        self.accepted_at: Optional[datetime] = None
        self.delivered_at: Optional[datetime] = None

    @property
    def distance_km(self) -> float:
        return self._distance_km

    @distance_km.setter
    def distance_km(self, value: float):
        value = Order._number(value, "Відстань")
        if not 0 < value <= self.MAX_DISTANCE_KM:
            raise ValidationError(f"Відстань доставки повинна бути від 0.1 до {self.MAX_DISTANCE_KM:g} км!")
        self._distance_km = value

    @abstractmethod
    def calculate_cost(self) -> float:
        """Вартість самої доставки, грн."""

    @abstractmethod
    def calculate_time(self) -> int:
        """Орієнтовний час доставки, хвилин."""

    @property
    @abstractmethod
    def priority(self) -> int:
        """Пріоритет обробки: більше значення означає вищий пріоритет."""

    @abstractmethod
    def extra_info(self) -> str:
        """Додаткова інформація, специфічна для типу доставки."""

    def total_cost(self) -> float:
        """Повна сума замовлення: страви плюс доставка."""
        return self.order.items_cost + self.calculate_cost()

    @property
    def deadline(self) -> datetime:
        """Момент, до якого замовлення має бути доставлене."""
        return self.order.created_at + timedelta(minutes=self.calculate_time())

    def is_overdue(self, now: Optional[datetime] = None) -> bool:
        """Замовлення не завершене, а орієнтовний час уже минув."""
        return not self.order.status.is_final and (now or datetime.now()) > self.deadline

    def describe(self, date_format: str = "%d.%m.%Y %H:%M") -> str:
        """Детальний опис доставки для перегляду в консолі."""
        courier = self.courier.name if self.courier else "не призначено"
        lines = [
            f"Замовлення:       {self.order.order_id}",
            f"Клієнт:           {self.order.customer.name}, {self.order.customer.phone}",
            f"Адреса:           {self.order.customer.address}",
            f"Ресторан:         {self.order.restaurant.name}",
            f"Тип доставки:     {self.delivery_type.value} ({self.extra_info()})",
            f"Вага / відстань:  {self.order.weight_kg:g} кг / {self.distance_km:g} км",
            f"Страви:           {self.order.items_cost:.2f} грн",
            f"Доставка:         {self.calculate_cost():.2f} грн",
            f"Разом:            {self.total_cost():.2f} грн",
            f"Орієнтовний час:  {self.calculate_time()} хв (до {self.deadline.strftime(date_format)})",
            f"Статус:           {self.order.status.value}",
            f"Кур'єр:           {courier}",
            "Історія статусів:",
        ]
        for record in self.order.history:
            old = record.old_status.value if record.old_status else "—"
            lines.append(f"  {record.changed_at.strftime(date_format)}  {old} → {record.new_status.value}  {record.note}")
        return "\n".join(lines)

    def __str__(self) -> str:
        return (f"[{self.order.order_id}] {self.order.customer.name} | {self.delivery_type.value} | "
                f"{self.distance_km:g} км | {self.calculate_time()} хв | {self.total_cost():.2f} грн | "
                f"{self.order.status.value} | {self.extra_info()}")

    def __repr__(self) -> str:
        return (f"{type(self).__name__}(order_id={self.order.order_id!r}, "
                f"distance_km={self.distance_km}, status={self.order.status.name})")

    def __lt__(self, other: "Delivery") -> bool:
        if not isinstance(other, Delivery):
            return NotImplemented
        return (self.calculate_time(), -self.priority) < (other.calculate_time(), -other.priority)


class StandardDelivery(Delivery):
    """Стандартна доставка: нижча вартість, більший час."""

    delivery_type = DeliveryType.STANDARD

    def __init__(self, order: Order, distance_km: float, contactless: bool = False):
        super().__init__(order, distance_km)
        self.contactless = contactless

    def calculate_cost(self) -> float:
        return 40.0 + 15.0 * self.distance_km

    def calculate_time(self) -> int:
        return int(20 + 5 * self.distance_km)

    @property
    def priority(self) -> int:
        return 1

    def extra_info(self) -> str:
        return "безконтактна" if self.contactless else "з передачею в руки"


class ExpressDelivery(Delivery):
    """Експрес-доставка: вища вартість, менший час, рівень пріоритету."""

    delivery_type = DeliveryType.EXPRESS

    def __init__(self, order: Order, distance_km: float, priority_level: int = 1):
        super().__init__(order, distance_km)
        self.priority_level = priority_level

    @property
    def priority_level(self) -> int:
        return self._priority_level

    @priority_level.setter
    def priority_level(self, value: int):
        if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= 3:
            raise ValidationError("Рівень пріоритету має бути цілим числом від 1 до 3!")
        self._priority_level = value

    def calculate_cost(self) -> float:
        return 80.0 + 25.0 * self.distance_km + 10.0 * self.priority_level

    def calculate_time(self) -> int:
        return int(10 + 3 * self.distance_km)

    @property
    def priority(self) -> int:
        return 1 + self.priority_level

    def extra_info(self) -> str:
        return f"пріоритет {self.priority_level}"


def create_delivery(kind: DeliveryType, order: Order, distance_km: float,
                    contactless: bool = False, priority_level: int = 1) -> Delivery:
    """Фабрика: створює доставку потрібного типу за значенням Enum."""
    match kind:
        case DeliveryType.STANDARD:
            return StandardDelivery(order, distance_km, contactless)
        case DeliveryType.EXPRESS:
            return ExpressDelivery(order, distance_km, priority_level)
    raise ValidationError("Невідомий тип доставки!")
