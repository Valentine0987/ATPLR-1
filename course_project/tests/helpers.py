"""Спільні допоміжні функції для тестів."""
from datetime import datetime

from delivery_system.manager import DeliveryManager


def make_manager() -> DeliveryManager:
    """Менеджер із рестораном і двома кур'єрами."""
    manager = DeliveryManager(0.1)
    manager.add_restaurant("Тест-ресторан", "вул. Тестова, 1", 4.5)
    manager.add_courier("Іван", "+380501112233")
    manager.add_courier("Олена", "+380502223344")
    return manager


def add_order(manager: DeliveryManager, **overrides):
    """Додає доставку зі стандартними даними, які можна перевизначити."""
    data = dict(name="Клієнт", phone="+380671234567", address="вул. Клієнтська, 5",
                restaurant_id="R-01", items_cost=500, weight_kg=2, distance_km=5)
    data.update(overrides)
    return manager.place_order(**data)


NOW = datetime(2026, 12, 1, 12, 0)
