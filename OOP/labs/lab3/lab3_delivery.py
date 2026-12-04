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
    def __init__(self, delivery: Delivery, courier: Courier):
        self.delivery = delivery
        self.courier = courier

    def __enter__(self) -> Delivery:
        if self.courier.is_busy:
            raise ValueError(f"Кур'єр {self.courier.name} наразі зайнятий!")
        if self.delivery.order.status != OrderStatus.CREATED:
            raise ValueError("Замовлення вже обробляється або скасоване!")

        self.courier.is_busy = True
        self.delivery.courier = self.courier
        self.delivery.order.status = OrderStatus.ACCEPTED
        print(f"[Context] Кур'єр {self.courier.name} прийняв замовлення №{self.delivery.order.order_id}")
        return self.delivery

    def __exit__(self, exc_type, exc_val, exc_tb):
        if exc_type is not None:
            self.courier.is_busy = False
            self.delivery.courier = None
            self.delivery.order.status = OrderStatus.CANCELLED
            print(f"[Context Error] Замовлення скасовано: {exc_val}")
        return False


# 7. Клас-менеджер (композиція)
class DeliveryManager:
    def __init__(self):
        self._deliveries: List[Delivery] = []

    def add_delivery(self, delivery: Delivery):
        if not isinstance(delivery, Delivery):
            raise TypeError("Менеджер приймає лише об'єкти типу Delivery!")
        self._deliveries.append(delivery)
        print(f"Додано: {delivery.get_info()}")

    def show_all(self, sort_by_time: bool = False):
        title = "за часом доставки" if sort_by_time else "у порядку додавання"
        print(f"\n--- Усі доставки ({title}) ---")
        deliveries = sorted(self._deliveries) if sort_by_time else self._deliveries
        for delivery in deliveries:
            print(delivery.get_info())


# 8. Блок демонстрації
if __name__ == "__main__":
    restaurant = Restaurant("R1", "Мак Дональдс", "вул. Хмельницьке шосе, 2", 4.8)
    customer = Customer("C1", "Костянтин", "+380645584258", "Одеська 3")
    courier = Courier("CR1", "Іван Сушильний", "+380501112233")
    manager = DeliveryManager()

    print("--- Створення доставок ---")
    standard = StandardDelivery(Order("ORD-001", customer, restaurant, 1000, 5), 12, contactless=True)
    express = ExpressDelivery(Order("ORD-002", customer, restaurant, 650, 2), 3, priority_level=2)
    manager.add_delivery(standard)
    manager.add_delivery(express)

    with OrderAcceptanceContext(express, courier):
        express.order.status = OrderStatus.IN_DELIVERY

    manager.show_all()
    manager.show_all(sort_by_time=True)

    print("\n--- Запуск краш-тестів ---")
    valid_order = Order("ORD-003", customer, restaurant, 500, 2)
    crash_tests = {
        "Вага 31 кг": lambda: Order("ORD-X", customer, restaurant, 500, 31),
        "Від'ємна вартість": lambda: Order("ORD-X", customer, restaurant, -100, 2),
        "Відстань 70 км": lambda: StandardDelivery(valid_order, 70),
        "Пріоритет 5": lambda: ExpressDelivery(valid_order, 5, 5),
        "Сторонній об'єкт у менеджері": lambda: manager.add_delivery("не доставка"),
    }
    for test_name, create_invalid in crash_tests.items():
        try:
            create_invalid()
        except (ValueError, TypeError) as error:
            print(f"{test_name}: {error}")
