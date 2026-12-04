import time
from dataclasses import dataclass
from enum import Enum
from typing import List, Optional


# 1. Перелічуваний тип
class OrderStatus(Enum):
    CREATED = "Створено"
    ACCEPTED = "Прийнято"
    IN_DELIVERY = "В дорозі"
    DELIVERED = "Доставлено"
    CANCELLED = "Скасовано"
    EXPIRED = "Expired"


# 2. Структури даних
@dataclass
class Customer:
    customer_id: str
    name: str
    phone: str
    address: str


@dataclass
class Restaurant:
    restaurant_id: str
    name: str
    address: str
    rating: float


@dataclass
class Courier:
    courier_id: str
    name: str
    phone: str
    is_busy: bool = False


# 3. Замовлення із захищеними атрибутами
class Order:
    def __init__(
        self,
        order_id: str,
        customer: Customer,
        restaurant: Restaurant,
        items_cost: float,
        weight_kg: float,
    ):
        self.order_id = order_id
        self.customer = customer
        self.restaurant = restaurant
        self.items_cost = items_cost
        self.weight_kg = weight_kg
        self.status: OrderStatus = OrderStatus.CREATED

    @property
    def items_cost(self) -> float:
        return self._items_cost

    @items_cost.setter
    def items_cost(self, value: float):
        if value <= 0:
            raise ValueError("Вартість страв повинна бути більшою за 0 грн!")
        self._items_cost = value

    @property
    def weight_kg(self) -> float:
        return self._weight_kg

    @weight_kg.setter
    def weight_kg(self, value: float):
        if value <= 0 or value > 30:
            raise ValueError("Вага замовлення повинна бути в межах від 0.1 до 30 кг!")
        self._weight_kg = value


# 4. Базовий клас доставки
class Delivery:
    def __init__(self, order: Order, distance_km: float):
        self.order = order
        self.distance_km = distance_km
        self.courier: Optional[Courier] = None

    @property
    def distance_km(self) -> float:
        return self._distance_km

    @distance_km.setter
    def distance_km(self, value: float):
        if value <= 0 or value > 50:
            raise ValueError("Відстань доставки повинна бути від 0.1 до 50 км!")
        self._distance_km = value

    def calculate_cost(self) -> float:
        raise NotImplementedError

    def calculate_time(self) -> int:
        raise NotImplementedError

    def total_cost(self) -> float:
        return self.calculate_cost() + self.order.items_cost

    def get_info(self) -> str:
        return (
            f"[{self.order.order_id}] {self.order.customer.name} | "
            f"{type(self).__name__} | {self.calculate_time()} хв | "
            f"{self.total_cost():.2f} грн | {self.order.status.value}"
        )

    def __str__(self) -> str:
        return self.get_info()

    def __repr__(self) -> str:
        return f"{type(self).__name__}(order_id={self.order.order_id!r}, distance_km={self.distance_km})"

    def __add__(self, other):
        if isinstance(other, Delivery):
            return self.total_cost() + other.total_cost()
        if isinstance(other, (int, float)):
            return self.total_cost() + other
        return NotImplemented

    def __radd__(self, other):
        return self.__add__(other)

    def __lt__(self, other: "Delivery") -> bool:
        return self.calculate_time() < other.calculate_time()


# 5. Класи-нащадки (наслідування та поліморфізм)
class StandardDelivery(Delivery):
    def __init__(self, order: Order, distance_km: float, contactless: bool = False):
        super().__init__(order, distance_km)
        self.contactless = contactless

    def calculate_cost(self) -> float:
        return 40.0 + self.distance_km * 15.0

    def calculate_time(self) -> int:
        return int(20 + self.distance_km * 5)

    def get_info(self) -> str:
        contactless = "так" if self.contactless else "ні"
        return f"{super().get_info()} | Безконтактна: {contactless}"


class ExpressDelivery(Delivery):
    def __init__(self, order: Order, distance_km: float, priority_level: int):
        super().__init__(order, distance_km)
        self.priority_level = priority_level

    @property
    def priority_level(self) -> int:
        return self._priority_level

    @priority_level.setter
    def priority_level(self, value: int):
        if not 1 <= value <= 3:
            raise ValueError("Рівень пріоритету має бути від 1 до 3!")
        self._priority_level = value

    def calculate_cost(self) -> float:
        return 80.0 + self.distance_km * 25.0 + self.priority_level * 10.0

    def calculate_time(self) -> int:
        return int(10 + self.distance_km * 3)

    def get_info(self) -> str:
        return f"{super().get_info()} | Пріоритет: {self.priority_level}"


# 6. Контекстний менеджер прийняття замовлення кур'єром
class OrderAcceptanceContext:
    def __init__(self, delivery: Delivery, courier: Courier, timeout_seconds: float = 2.0):
        self.delivery = delivery
        self.courier = courier
        self.timeout_seconds = timeout_seconds
        self._started_at = 0.0

    def __enter__(self) -> Delivery:
        if self.courier.is_busy:
            raise ValueError(f"Кур'єр {self.courier.name} наразі зайнятий!")
        if self.delivery.order.status != OrderStatus.CREATED:
            raise ValueError("Замовлення вже обробляється або скасоване!")

        self.courier.is_busy = True
        self.delivery.courier = self.courier
        self.delivery.order.status = OrderStatus.ACCEPTED
        self._started_at = time.monotonic()
        print(f"[ENTER] Кур'єр {self.courier.name} прийняв замовлення №{self.delivery.order.order_id}")
        return self.delivery

    def __exit__(self, exc_type, exc_val, exc_tb):
        elapsed = time.monotonic() - self._started_at
        if exc_type is not None:
            self._release(OrderStatus.CANCELLED)
            print(f"[EXIT] Помилка: {exc_val}. Замовлення скасовано, кур'єра звільнено.")
        elif elapsed > self.timeout_seconds:
            self._release(OrderStatus.EXPIRED)
            print(f"[EXIT] Час {elapsed:.1f} с перевищив ліміт {self.timeout_seconds} с. Статус: Expired.")
        else:
            print(f"[EXIT] Замовлення передано вчасно ({elapsed:.1f} с).")
        return False

    def _release(self, status: OrderStatus):
        self.courier.is_busy = False
        self.delivery.courier = None
        self.delivery.order.status = status


# 7. Клас-менеджер (композиція та протокол ітерації)
class DeliveryManager:
    def __init__(self):
        self._deliveries: List[Delivery] = []

    def add_delivery(self, delivery: Delivery):
        if not isinstance(delivery, Delivery):
            raise TypeError("Менеджер приймає лише об'єкти типу Delivery!")
        self._deliveries.append(delivery)

    def __iter__(self):
        return iter(sorted(self._deliveries, key=Delivery.total_cost))

    def show_all(self):
        print("\n--- Усі доставки (від найдешевших до найдорожчих) ---")
        for delivery in self:
            print(delivery)


# 8. Блок демонстрації
if __name__ == "__main__":
    restaurant = Restaurant("R1", "Мак Дональдс", "вул. Хмельницьке шосе, 2", 4.8)
    customer = Customer("C1", "Костянтин", "+380645584258", "Одеська 3")
    manager = DeliveryManager()

    standard = StandardDelivery(Order("ORD-001", customer, restaurant, 1000, 5), 12, contactless=True)
    express = ExpressDelivery(Order("ORD-002", customer, restaurant, 650, 2), 3, priority_level=2)
    budget = StandardDelivery(Order("ORD-003", customer, restaurant, 300, 1), 5)
    for delivery in (standard, express, budget):
        manager.add_delivery(delivery)

    print("--- __str__ та __repr__ ---")
    print(standard)
    print([standard, express])

    print("\n--- Перевантажені оператори ---")
    print(f"ORD-001 + ORD-002 = {standard + express:.2f} грн")
    print(f"ORD-001 + 50 (сервісний збір) = {standard + 50:.2f} грн")
    print(f"Вартість ORD-001 після додавання: {standard.total_cost():.2f} грн")
    print(f"ORD-002 швидша за ORD-001: {express < standard}")
    try:
        standard + "текст"
    except TypeError as error:
        print(f"Помилка додавання: {error}")

    manager.show_all()

    couriers = [
        Courier("CR1", "Іван Сушильний", "+380501112233"),
        Courier("CR2", "Олена Швидка", "+380502223344"),
        Courier("CR3", "Петро Повільний", "+380503334455"),
    ]

    print("\n--- Контекстний менеджер: успішне прийняття ---")
    with OrderAcceptanceContext(express, couriers[0]):
        express.order.status = OrderStatus.IN_DELIVERY
    print(f"Статус: {express.order.status.value}")

    print("\n--- Контекстний менеджер: помилка всередині блоку ---")
    try:
        with OrderAcceptanceContext(standard, couriers[1]):
            raise RuntimeError("Збій під час передачі замовлення")
    except RuntimeError as error:
        print(f"Помилку перехоплено: {error}")
    print(f"Статус: {standard.order.status.value}, кур'єр зайнятий: {couriers[1].is_busy}")

    print("\n--- Контекстний менеджер: Time-Out ---")
    with OrderAcceptanceContext(budget, couriers[2], timeout_seconds=1):
        time.sleep(1.5)
    print(f"Статус: {budget.order.status.value}, кур'єр зайнятий: {couriers[2].is_busy}")
