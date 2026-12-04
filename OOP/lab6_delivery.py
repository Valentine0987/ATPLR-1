import csv
import json
import pickle
import time
from collections import deque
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


# 6. Функтор: розрахунок кінцевої ціни зі збереженням стану
class PriceCalculator:
    def __init__(self, service_fee_rate: float = 0.05, history_size: int = 3):
        self.service_fee_rate = service_fee_rate
        self.calculations_made = 0
        self.total_revenue = 0.0
        self.history = deque(maxlen=history_size)

    def __call__(self, delivery: Delivery) -> float:
        final_price = delivery.total_cost() * (1 + self.service_fee_rate)
        self.calculations_made += 1
        self.total_revenue += final_price
        self.history.append((delivery.order.order_id, round(final_price, 2)))
        return final_price


# 7. Власний ітератор активних доставок
class ActiveDeliveriesIterator:
    ACTIVE_STATUSES = (OrderStatus.ACCEPTED, OrderStatus.IN_DELIVERY)

    def __init__(self, deliveries: List[Delivery]):
        self._deliveries = deliveries
        self._index = 0

    def __iter__(self):
        return self

    def __next__(self) -> Delivery:
        while self._index < len(self._deliveries):
            delivery = self._deliveries[self._index]
            self._index += 1
            if delivery.order.status in self.ACTIVE_STATUSES:
                return delivery
        raise StopIteration


# 8. Контекстний менеджер прийняття замовлення кур'єром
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


# 9. Клас-менеджер (композиція функтора, ітератор, генератор і персистентність)
DEFAULT_CONFIG = {
    "company_name": "Смачна доставка",
    "service_fee_rate": 0.05,
    "page_size": 3,
    "backup_file": "backup.pkl",
    "report_file": "report.csv",
}


class DeliveryManager:
    def __init__(self):
        self._deliveries: List[Delivery] = []
        self.price_calculator = PriceCalculator()
        self.config = dict(DEFAULT_CONFIG)

    def load_config(self, filepath: str = "config.json"):
        try:
            with open(filepath, "r", encoding="utf-8") as file:
                self.config.update(json.load(file))
        except FileNotFoundError:
            print(f"[Config] Файл {filepath} не знайдено, використано налаштування за замовчуванням.")
        self.price_calculator.service_fee_rate = self.config["service_fee_rate"]
        print(f"[Config] {self.config['company_name']}: сервісний збір {self.config['service_fee_rate']:.0%}, "
              f"сторінка {self.config['page_size']} шт.")

    def add_delivery(self, delivery: Delivery):
        if not isinstance(delivery, Delivery):
            raise TypeError("Менеджер приймає лише об'єкти типу Delivery!")
        self._deliveries.append(delivery)

    def get_active_deliveries(self) -> ActiveDeliveriesIterator:
        return ActiveDeliveriesIterator(self._deliveries)

    def generate_pages(self, page_size: int):
        if page_size <= 0:
            raise ValueError("Розмір сторінки повинен бути більшим за 0!")
        for start in range(0, len(self._deliveries), page_size):
            yield self._deliveries[start:start + page_size]

    def save_backup(self):
        with open(self.config["backup_file"], "wb") as file:
            pickle.dump(self._deliveries, file)
        print(f"[Backup] Збережено доставок: {len(self._deliveries)} -> {self.config['backup_file']}")

    def load_backup(self) -> bool:
        try:
            with open(self.config["backup_file"], "rb") as file:
                self._deliveries = pickle.load(file)
        except FileNotFoundError:
            print("[Backup] Резервну копію не знайдено.")
            return False
        print(f"[Backup] Відновлено доставок: {len(self._deliveries)}")
        return True

    def export_report(self):
        with open(self.config["report_file"], "w", newline="", encoding="utf-16") as file:
            writer = csv.writer(file, delimiter="\t")
            writer.writerow(["Замовлення", "Клієнт", "Тип доставки", "Відстань, км", "Час, хв", "Вартість, грн", "Статус"])
            for delivery in self._deliveries:
                writer.writerow([
                    delivery.order.order_id,
                    delivery.order.customer.name,
                    type(delivery).__name__,
                    delivery.distance_km,
                    delivery.calculate_time(),
                    round(delivery.total_cost(), 2),
                    delivery.order.status.value,
                ])
        print(f"[CSV] Звіт збережено -> {self.config['report_file']}")


def create_demo_deliveries() -> List[Delivery]:
    restaurant = Restaurant("R1", "Мак Дональдс", "вул. Хмельницьке шосе, 2", 4.8)
    customer = Customer("C1", "Костянтин", "+380645584258", "Одеська 3")
    return [
        StandardDelivery(Order("ORD-001", customer, restaurant, 1000, 5), 12, contactless=True),
        ExpressDelivery(Order("ORD-002", customer, restaurant, 650, 2), 3, priority_level=2),
        StandardDelivery(Order("ORD-003", customer, restaurant, 300, 1), 5),
        ExpressDelivery(Order("ORD-004", customer, restaurant, 900, 4), 8, priority_level=3),
    ]


# 10. Блок демонстрації
if __name__ == "__main__":
    manager = DeliveryManager()
    manager.load_config()

    if not manager.load_backup():
        deliveries = create_demo_deliveries()
        for delivery in deliveries:
            manager.add_delivery(delivery)
        with OrderAcceptanceContext(deliveries[1], Courier("CR1", "Іван", "+380501112233")):
            deliveries[1].order.status = OrderStatus.IN_DELIVERY
        print("[Дані] Створено нові доставки та прийнято ORD-002.")
        manager.save_backup()

    print("\n--- Стан системи ---")
    for page_number, page in enumerate(manager.generate_pages(manager.config["page_size"]), 1):
        print(f"Сторінка {page_number}:")
        for delivery in page:
            courier = delivery.courier.name if delivery.courier else "немає"
            print(f"  {delivery} | кур'єр: {courier}")

    manager.export_report()

    print("\n--- Нестандартний сценарій: відсутній файл налаштувань ---")
    DeliveryManager().load_config("missing_config.json")
