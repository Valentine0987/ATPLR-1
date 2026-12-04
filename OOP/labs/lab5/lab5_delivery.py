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


# 9. Клас-менеджер (композиція функтора, ітератор і генератор)
class DeliveryManager:
    def __init__(self, service_fee_rate: float = 0.05):
        self._deliveries: List[Delivery] = []
        self.price_calculator = PriceCalculator(service_fee_rate)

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


# 10. Блок демонстрації
if __name__ == "__main__":
    restaurant = Restaurant("R1", "Мак Дональдс", "вул. Хмельницьке шосе, 2", 4.8)
    customer = Customer("C1", "Костянтин", "+380645584258", "Одеська 3")
    manager = DeliveryManager()

    def make_order(number: int, items_cost: float, weight_kg: float) -> Order:
        return Order(f"ORD-{number:03d}", customer, restaurant, items_cost, weight_kg)

    deliveries = [
        StandardDelivery(make_order(1, 1000, 5), 12, contactless=True),
        ExpressDelivery(make_order(2, 650, 2), 3, priority_level=2),
        StandardDelivery(make_order(3, 300, 1), 5),
        ExpressDelivery(make_order(4, 900, 4), 8, priority_level=3),
        StandardDelivery(make_order(5, 450, 3), 20),
        StandardDelivery(make_order(6, 200, 1), 2),
        ExpressDelivery(make_order(7, 1500, 6), 15, priority_level=1),
    ]
    for delivery in deliveries:
        manager.add_delivery(delivery)

    print("--- Функтор PriceCalculator ---")
    for delivery in deliveries[:3]:
        print(f"{delivery.order.order_id}: {manager.price_calculator(delivery):.2f} грн")
    print(f"Розрахунків виконано: {manager.price_calculator.calculations_made}")
    print(f"Накопичена виручка: {manager.price_calculator.total_revenue:.2f} грн")
    for delivery in deliveries[3:]:
        manager.price_calculator(delivery)
    print(f"Після ще {len(deliveries) - 3} викликів: {manager.price_calculator.calculations_made} розрахунків")
    print(f"Остання історія: {list(manager.price_calculator.history)}")

    courier_names = ("Іван", "Олена", "Петро")
    couriers = [Courier(f"CR{number}", name, "+380500000000") for number, name in enumerate(courier_names, 1)]
    for delivery, courier in zip((deliveries[1], deliveries[3], deliveries[6]), couriers):
        with OrderAcceptanceContext(delivery, courier):
            if delivery is not deliveries[3]:
                delivery.order.status = OrderStatus.IN_DELIVERY

    print("\n--- Ітератор активних доставок ---")
    for delivery in manager.get_active_deliveries():
        print(f"{delivery.order.order_id} | {delivery.order.status.value}")

    print("\n--- Генератор сторінок ---")
    pages = manager.generate_pages(3)
    print(f"Тип об'єкта: {type(pages).__name__}")
    for page_number, page in enumerate(pages, 1):
        print(f"Сторінка {page_number}: {[d.order.order_id for d in page]}")

    print("\n--- Нестандартні сценарії ---")
    empty_manager = DeliveryManager()
    print(f"Активних доставок у порожньому менеджері: {len(list(empty_manager.get_active_deliveries()))}")
    try:
        next(empty_manager.generate_pages(0))
    except ValueError as error:
        print(f"Помилка генератора: {error}")
