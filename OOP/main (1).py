import csv
from dataclasses import dataclass
from enum import Enum
from typing import List, Optional



# 1. ENUM: Стан замовлення

class OrderStatus(Enum):
    CREATED = "Створено"
    ACCEPTED = "Прийнято"
    IN_DELIVERY = "В дорозі"
    DELIVERED = "Доставлено"
    CANCELLED = "Скасовано"


# 2. DATACLASSES: Допоміжні сутності даних
    
@dataclass
class Customer:
    """Сутність клієнта (структура даних)."""
    customer_id: str
    name: str
    phone: str
    address: str


@dataclass
class Restaurant:
    """Сутність ресторану (структура даних)."""
    restaurant_id: str
    name: str
    address: str
    rating: float


@dataclass
class Courier:
    """Сутність кур'єра (структура даних)."""
    courier_id: str
    name: str
    phone: str
    is_busy: bool = False


# 3. КЛАСИ З ІНКАПСУЛЯЦІЄЮ ТА ВАЛІДАЦІЄЮ
    
class Order:
    """Клас замовлення з інкапсуляцією та валідацією вартістi й маси."""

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
        self.items_cost = items_cost  # Викликає сетер
        self.weight_kg = weight_kg    # Викликає сетер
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


# 4. ІЄРАРХІЯ ДОСТАВОК (ПОЛІМОРФІЗМ & ПОРІВНЯННЯ)
        
class Delivery:
    """Базовий клас доставки."""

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

    def __lt__(self, other: "Delivery") -> bool:
        return self.calculate_time() < other.calculate_time()


class StandardDelivery(Delivery):
    """Стандартна доставка."""

    def calculate_cost(self) -> float:
        return 40.0 + (self.distance_km * 15.0)

    def calculate_time(self) -> int:
        return int(20 + (self.distance_km * 5))


class ExpressDelivery(Delivery):
    """Експрес-доставка."""

    def calculate_cost(self) -> float:
        return 80.0 + (self.distance_km * 25.0)

    def calculate_time(self) -> int:
        return int(10 + (self.distance_km * 3))



# 5. КОНТЕКСТНИЙ МЕНЕДЖЕР
    
class OrderAcceptanceContext:
    """Контекстний менеджер для безпечного прийняття замовлення кур'єром."""

    def __init__(self, delivery: Delivery, courier: Courier):
        self.delivery = delivery
        self.courier = courier

    def __enter__(self):
        if self.courier.is_busy:
            raise ValueError(f"Кур'єр {self.courier.name} наразі зайнятий!")
        if self.delivery.order.status != OrderStatus.CREATED:
            raise ValueError("Замовлення вже обробляється або скасоване!")

        self.courier.is_busy = True
        self.delivery.courier = self.courier
        self.delivery.order.status = OrderStatus.ACCEPTED
        print(f"\n[Context] Кур'єр {self.courier.name} успішно прийняв замовлення №{self.delivery.order.order_id}")
        return self.delivery

    def __exit__(self, exc_type, exc_val, exc_tb):
        if exc_type is not None:
            self.courier.is_busy = False
            self.delivery.courier = None
            self.delivery.order.status = OrderStatus.CANCELLED
            print(f"\n[Context Error] Помилка прийняття! Замовлення скасовано: {exc_val}")
            return False
        return True



# 6. ІТЕРАТОР ТА МЕНЕДЖЕР ДОСТАВОК

class ActiveDeliveriesIterator:
    """Ітератор активних доставок."""

    def __init__(self, deliveries: List[Delivery]):
        self._active_deliveries = [
            d for d in deliveries if d.order.status in (OrderStatus.ACCEPTED, OrderStatus.IN_DELIVERY)
        ]
        self._index = 0

    def __iter__(self):
        return self

    def __next__(self) -> Delivery:
        if self._index < len(self._active_deliveries):
            delivery = self._active_deliveries[self._index]
            self._index += 1
            return delivery
        raise StopIteration


class DeliveryManager:
    """Головний менеджер системи доставок."""

    def __init__(self):
        self.deliveries: List[Delivery] = []

    def add_delivery(self, delivery: Delivery):
        self.deliveries.append(delivery)

    def get_active_deliveries(self) -> ActiveDeliveriesIterator:
        return ActiveDeliveriesIterator(self.deliveries)

    def get_courier_orders(self, courier_id: str):
        for delivery in self.deliveries:
            if delivery.courier and delivery.courier.courier_id == courier_id:
                yield delivery

    def export_delivery_stats_to_csv(self, filename: str = "delivery_stats.csv"):
        with open(filename, mode="w", newline="", encoding="utf-8") as file:
            writer = csv.writer(file)
            writer.writerow(["OrderID", "Customer", "Type", "Distance_KM", "Estimated_Time_Min", "Total_Cost_UAH", "Status"])
            for d in self.deliveries:
                writer.writerow([
                    d.order.order_id,
                    d.order.customer.name,
                    d.__class__.__name__,
                    d.distance_km,
                    d.calculate_time(),
                    d.calculate_cost() + d.order.items_cost,
                    d.order.status.value
                ])
        print(f"\n[CSV] Статистику збережено у файл '{filename}'!")



# 7. ІНТЕРАКТИВНИЙ ВВІД (MAIN)
        
if __name__ == "__main__":
    print("=" * 60)
    print("   СИС-МА КЕРУВАННЯ ЗАМОВЛЕННЯМИ СЕРВІСУ ДОСТАВКИ ЇЖІ")
    print("=" * 60)

    manager = DeliveryManager()

    # Дефолтні дані про ресторан та кур'єра для спрощення вводу
    restaurant = Restaurant("R1", "Мак Дональдс", "вул. Хмельницьке шосе, 2", 4.8)
    courier = Courier("CR1", "Іван Сушильний", "+380501112233")

    try:
        print("\n--- ВВЕДЕННЯ ДАНИХ ЗАМОВЛЕННЯ ---")
        cust_name = input("Введіть ім'я клієнта: ")
        cust_phone = input("Введіть номер телефону клієнта: ")
        cust_address = input("Введіть адресу доставки: ")

        customer = Customer("C1", cust_name, cust_phone, cust_address)

        items_cost = float(input("Введіть вартість замовлення (грн): "))
        weight_kg = float(input("Введіть вагу замовлення (кг): "))
        distance_km = float(input("Введіть відстань доставки (км): "))

        print("\nОберіть тип доставки:")
        print("1 — Стандартна доставка")
        print("2 — Експрес-доставка")
        delivery_type = input("Ваш вибір (1 або 2): ").strip()

        # Створення замовлення
        order = Order("ORD-001", customer, restaurant, items_cost, weight_kg)

        # Створення відповідного об'єкта доставки
        if delivery_type == "2":
            delivery = ExpressDelivery(order, distance_km)
        else:
            delivery = StandardDelivery(order, distance_km)

        manager.add_delivery(delivery)

        # Прийняття замовлення кур'єром через контекстний менеджер
        with OrderAcceptanceContext(delivery, courier):
            delivery.order.status = OrderStatus.IN_DELIVERY

        # Виведення результатів
        print("\n=== ІНФОРМАЦІЯ ПРО СТВОРЕНЕ ЗАМОВЛЕННЯ ===")
        print(f"ID замовлення:     {order.order_id}")
        print(f"Клієнт:            {customer.name} ({customer.phone})")
        print(f"Адреса:            {customer.address}")
        print(f"Тип доставки:      {delivery.__class__.__name__}")
        print(f"Вартість доставки: {delivery.calculate_cost():.2f} грн")
        print(f"Загальна вартість: {delivery.calculate_cost() + order.items_cost:.2f} грн")
        print(f"Орієнтовний час:   {delivery.calculate_time()} хв")
        print(f"Статус:            {order.status.value}")

        # Експорт у CSV
        manager.export_delivery_stats_to_csv()

        # Інспекція внутрішнього стану (__dict__)
        print("\n--- Інспекція стану об'єкта Order (__dict__) ---")
        print(order.__dict__)

    except ValueError as e:
        print(f"\n[ПОМИЛКА ВАЛІДАЦІЇ]: {e}")
    except Exception as e:
        print(f"\n[НЕПЕРЕДБАЧЕНА ПОМИЛКА]: {e}")