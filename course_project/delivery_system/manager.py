"""Менеджер предметної області: колекції, бізнес-операції, пошук, статистика."""
from collections import deque
from datetime import datetime
from typing import Iterator, List, Optional

from .enums import DeliveryType, OrderStatus, SortKey
from .exceptions import EntityNotFoundError, ValidationError
from .iterators import ActiveDeliveryIterator
from .models import (Courier, Customer, Delivery, ExpressDelivery, Order, Restaurant,
                     StandardDelivery, Statistics, create_delivery)
from .transactions import CourierAcceptance, EditTransaction


class FeeCalculator:
    """Функтор: рахує ціну для клієнта із сервісним збором і накопичує історію розрахунків."""

    def __init__(self, service_fee_rate: float = 0.05, history_size: int = 5):
        if not 0 <= service_fee_rate <= 1:
            raise ValidationError("Ставка сервісного збору має бути в межах від 0 до 1!")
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


class DeliveryManager:
    """Керує доставками, кур'єрами та ресторанами; уся бізнес-логіка системи зосереджена тут."""

    def __init__(self, service_fee_rate: float = 0.05):
        self._deliveries: dict = {}
        self._couriers: dict = {}
        self._restaurants: dict = {}
        self._counters = {"ORD": 0, "C": 0, "CR": 0, "R": 0}
        self.fee_calculator = FeeCalculator(service_fee_rate)

    # --- довідники -------------------------------------------------------
    def _next_id(self, prefix: str, width: int) -> str:
        self._counters[prefix] += 1
        return f"{prefix}-{self._counters[prefix]:0{width}d}"

    def add_restaurant(self, name: str, address: str, rating: float = 5.0) -> Restaurant:
        restaurant = Restaurant(f"R-{self._counters['R'] + 1:02d}", name, address, rating)
        self._counters["R"] += 1
        self._restaurants[restaurant.restaurant_id] = restaurant
        return restaurant

    def add_courier(self, name: str, phone: str) -> Courier:
        courier = Courier(f"CR-{self._counters['CR'] + 1:02d}", name, phone)
        self._counters["CR"] += 1
        self._couriers[courier.courier_id] = courier
        return courier
    
    def remove_restaurant(self, restaurant_id: str) -> None:
        """Видаляє ресторан, якщо в нього немає незавершених замовлень."""
        self.get_restaurant(restaurant_id)
        if any(d.order.restaurant.restaurant_id == restaurant_id and not d.order.status.is_final
               for d in self._deliveries.values()):
            raise ValidationError("Неможливо видалити ресторан із незавершеними замовленнями!")
        del self._restaurants[restaurant_id]

    def remove_courier(self, courier_id: str) -> None:
        """Видаляє кур'єра, якщо він вільний і не закріплений за незавершеним замовленням."""
        courier = self.get_courier(courier_id)
        if courier.is_busy or any(d.courier is courier and not d.order.status.is_final
                                  for d in self._deliveries.values()):
            raise ValidationError("Неможливо видалити кур'єра із незавершеним замовленням!")
        del self._couriers[courier_id]

    @property
    def restaurants(self) -> List[Restaurant]:
        return list(self._restaurants.values())

    @property
    def couriers(self) -> List[Courier]:
        return list(self._couriers.values())

    def get_restaurant(self, restaurant_id: str) -> Restaurant:
        try:
            return self._restaurants[restaurant_id]
        except KeyError:
            raise EntityNotFoundError(f"Ресторан {restaurant_id} не знайдено!") from None

    def get_courier(self, courier_id: str) -> Courier:
        try:
            return self._couriers[courier_id]
        except KeyError:
            raise EntityNotFoundError(f"Кур'єра {courier_id} не знайдено!") from None

    # --- колекція доставок ------------------------------------------------
    def __len__(self) -> int:
        return len(self._deliveries)

    def __contains__(self, order_id: str) -> bool:
        return order_id in self._deliveries

    def __getitem__(self, key):
        """Повертає доставку за номером замовлення (str) або за індексом (int)."""
        if isinstance(key, int) and not isinstance(key, bool):
            return list(self._deliveries.values())[key]
        if isinstance(key, str):
            try:
                return self._deliveries[key]
            except KeyError:
                raise EntityNotFoundError(f"Доставку {key} не знайдено!") from None
        raise TypeError("Ключ має бути номером замовлення (str) або індексом (int)")

    def add_delivery(self, delivery: Delivery) -> Delivery:
        if not isinstance(delivery, Delivery):
            raise TypeError("Менеджер приймає лише об'єкти типу Delivery!")
        if delivery.order.order_id in self._deliveries:
            raise ValidationError(f"Доставка {delivery.order.order_id} уже існує!")
        self._deliveries[delivery.order.order_id] = delivery
        return delivery

    def place_order(self, name: str, phone: str, address: str, restaurant_id: str,
                    items_cost: float, weight_kg: float, distance_km: float,
                    kind: DeliveryType = DeliveryType.STANDARD, contactless: bool = False,
                    priority_level: int = 1, created_at: Optional[datetime] = None) -> Delivery:
        """Створює клієнта, замовлення та доставку відповідного типу й додає її до колекції."""
        restaurant = self.get_restaurant(restaurant_id)
        customer = Customer(f"C-{self._counters['C'] + 1:03d}", name.strip(), phone.strip(), address.strip())
        order = Order(f"ORD-{self._counters['ORD'] + 1:04d}", customer, restaurant,
                      items_cost, weight_kg, created_at)
        delivery = self.add_delivery(create_delivery(kind, order, distance_km, contactless, priority_level))
        self._counters["ORD"] += 1
        self._counters["C"] += 1
        return delivery

    def remove_delivery(self, order_id: str) -> Delivery:
        delivery = self[order_id]
        if delivery.order.status.is_active:
            raise ValidationError("Активну доставку видалити не можна — спочатку скасуйте її!")
        if delivery.courier is not None and not delivery.order.status.is_final:
            delivery.courier.is_busy = False
        return self._deliveries.pop(order_id)

    # --- предметні операції -----------------------------------------------
    def assign_courier(self, order_id: str, courier_id: str) -> Delivery:
        """Кур'єр приймає нове замовлення (з відкатом у разі помилки)."""
        delivery, courier = self[order_id], self.get_courier(courier_id)
        with CourierAcceptance(delivery, courier):
            pass
        return delivery

    def change_status(self, order_id: str, new_status: OrderStatus, note: str = "") -> Delivery:
        delivery = self[order_id]
        if new_status == OrderStatus.ACCEPTED:
            raise ValidationError("Статус «Прийнято» встановлюється призначенням кур'єра!")
        delivery.order.change_status(new_status, note)
        if new_status.is_final and delivery.courier is not None:
            delivery.courier.is_busy = False
            if new_status == OrderStatus.DELIVERED:
                delivery.courier.completed_orders += 1
                delivery.delivered_at = datetime.now()
        return delivery

    def update_delivery(self, order_id: str, **changes) -> Delivery:
        """Редагує поля доставки в транзакції: за помилки всі зміни скасовуються."""
        delivery = self[order_id]
        if delivery.order.status.is_final:
            raise ValidationError("Завершену доставку редагувати не можна!")
        if not changes:
            raise ValidationError("Не вказано жодного поля для редагування!")
        with EditTransaction(delivery, shared=("courier",)):
            for field_name, value in changes.items():
                self._apply_change(delivery, field_name, value)
        return delivery

    @staticmethod
    def _apply_change(delivery: Delivery, field_name: str, value) -> None:
        customer = delivery.order.customer
        match field_name:
            case "distance_km":
                delivery.distance_km = value
            case "items_cost":
                delivery.order.items_cost = value
            case "weight_kg":
                delivery.order.weight_kg = value
            case "name" | "phone" | "address":
                data = {"name": customer.name, "phone": customer.phone, "address": customer.address}
                data[field_name] = value
                delivery.order.customer = Customer(customer.customer_id, **data)
            case "priority_level" if isinstance(delivery, ExpressDelivery):
                delivery.priority_level = value
            case "contactless" if isinstance(delivery, StandardDelivery):
                delivery.contactless = bool(value)
            case _:
                raise ValidationError(f"Поле «{field_name}» для цієї доставки редагувати не можна!")

    # --- пошук, фільтрація, сортування --------------------------------------
    def search(self, query: str) -> List[Delivery]:
        """Пошук за номером замовлення, частиною імені клієнта або телефону."""
        text = query.strip().lower()
        if not text:
            raise ValidationError("Запит для пошуку не може бути порожнім!")
        return [d for d in self._deliveries.values()
                if text == d.order.order_id.lower()
                or text in d.order.customer.name.lower()
                or text in d.order.customer.phone]

    def filter_by(self, status: Optional[OrderStatus] = None,
                  kind: Optional[DeliveryType] = None) -> List[Delivery]:
        return [d for d in self._deliveries.values()
                if (status is None or d.order.status == status)
                and (kind is None or d.delivery_type == kind)]

    def sorted_by(self, key: SortKey, reverse: bool = False) -> List[Delivery]:
        match key:
            case SortKey.COST:
                key_func = lambda d: d.total_cost()
            case SortKey.TIME:
                key_func = lambda d: d.calculate_time()
            case SortKey.PRIORITY:
                key_func = lambda d: d.priority
            case SortKey.DISTANCE:
                key_func = lambda d: d.distance_km
        return sorted(self._deliveries.values(), key=key_func, reverse=reverse)

    # --- ітератор та генератори ---------------------------------------------
    def active_deliveries(self) -> ActiveDeliveryIterator:
        """Власний ітератор: активні доставки за пріоритетом."""
        return ActiveDeliveryIterator(list(self._deliveries.values()))

    def courier_orders(self, courier_id: str) -> Iterator[Delivery]:
        """Генератор: ліниво видає доставки конкретного кур'єра."""
        for delivery in list(self._deliveries.values()):
            if delivery.courier is not None and delivery.courier.courier_id == courier_id:
                yield delivery

    def overdue_deliveries(self, now: Optional[datetime] = None) -> Iterator[Delivery]:
        """Генератор: ліниво видає прострочені доставки."""
        for delivery in list(self._deliveries.values()):
            if delivery.is_overdue(now):
                yield delivery

    def pages(self, page_size: int) -> Iterator[List[Delivery]]:
        """Генератор: посторінкова видача колекції."""
        if page_size <= 0:
            raise ValidationError("Розмір сторінки повинен бути більшим за 0!")
        items = list(self._deliveries.values())
        for start in range(0, len(items), page_size):
            yield items[start:start + page_size]

    
    # --- статистика та стан --------------------------------------------------
    def statistics(self, now: Optional[datetime] = None) -> Statistics:
        items = list(self._deliveries.values())
        by_status = {s: sum(1 for d in items if d.order.status == s) for s in OrderStatus}
        by_type = {t: sum(1 for d in items if d.delivery_type == t) for t in DeliveryType}
        count = len(items)
        delivered = [d for d in items if d.order.status == OrderStatus.DELIVERED]
        rate = self.fee_calculator.service_fee_rate
        return Statistics(
            total=count,
            by_status=by_status,
            by_type=by_type,
            average_cost=sum(d.total_cost() for d in items) / count if count else 0.0,
            average_time=sum(d.calculate_time() for d in items) / count if count else 0.0,
            revenue=sum(d.total_cost() * (1 + rate) for d in delivered),
            overdue=sum(1 for d in items if d.is_overdue(now)),
            busy_couriers=sum(1 for c in self._couriers.values() if c.is_busy),
        )

    def get_state(self) -> dict:
        """Повний стан системи для серіалізації."""
        return {"deliveries": list(self._deliveries.values()),
                "couriers": list(self._couriers.values()),
                "restaurants": list(self._restaurants.values()),
                "counters": dict(self._counters)}

    def load_state(self, state: dict) -> None:
        """Відновлює стан системи з раніше збереженого словника."""
        try:
            deliveries, couriers = state["deliveries"], state["couriers"]
            restaurants, counters = state["restaurants"], state["counters"]
        except (KeyError, TypeError):
            raise ValidationError("Файл даних має некоректну структуру!") from None
        self._deliveries = {d.order.order_id: d for d in deliveries}
        self._couriers = {c.courier_id: c for c in couriers}
        self._restaurants = {r.restaurant_id: r for r in restaurants}
        self._counters = dict(counters)
    
            