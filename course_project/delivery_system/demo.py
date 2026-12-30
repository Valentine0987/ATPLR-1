"""Демонстраційні дані для швидкого знайомства з системою."""
from datetime import datetime, timedelta

from .enums import DeliveryType, OrderStatus
from .manager import DeliveryManager


def load_demo_data(manager: DeliveryManager) -> int:
    """Додає ресторани, кур'єрів і кілька доставок у різних станах; повертає кількість доставок."""
    now = datetime.now()
    mcdonalds = manager.add_restaurant("Мак Дональдс", "вул. Хмельницьке шосе, 2", 4.8)
    sushi = manager.add_restaurant("Суші Майстер", "вул. Соборна, 15", 4.6)
    pizza = manager.add_restaurant("Піца Рома", "вул. Келецька, 7", 4.4)
    ivan = manager.add_courier("Іван Сушильний", "+380501112233")
    olena = manager.add_courier("Олена Швидка", "+380502223344")
    manager.add_courier("Петро Повільний", "+380503334455")

    manager.place_order("Костянтин Іваненко", "+380645584258", "вул. Одеська, 3", mcdonalds.restaurant_id,
                        1000, 5, 12, contactless=True, created_at=now - timedelta(minutes=30))
    manager.place_order("Анна Бакус", "+380671112233", "вул. Соборна, 31", sushi.restaurant_id,
                        650, 2, 3, DeliveryType.EXPRESS, priority_level=2, created_at=now - timedelta(minutes=5))
    manager.place_order("Максим Горейко", "+380931234567", "вул. Політехнічна, 5", pizza.restaurant_id,
                        300, 1, 5, created_at=now - timedelta(minutes=10))
    manager.place_order("Валентин Кравчук", "+380964587536", "вул. Академіка Янгеля, 12", sushi.restaurant_id,
                        900, 4, 8, DeliveryType.EXPRESS, priority_level=3, created_at=now - timedelta(minutes=50))
    manager.place_order("Андрій Мельник", "+380991234000", "вул. Пирогова, 8", mcdonalds.restaurant_id,
                        450, 3, 20, created_at=now - timedelta(minutes=15))
    manager.place_order("Ірина Шевчук", "+380681234000", "вул. Хмельницьке шосе, 40", pizza.restaurant_id,
                        200, 1, 2, created_at=now - timedelta(hours=2))

    manager.assign_courier("ORD-0001", ivan.courier_id)
    manager.change_status("ORD-0001", OrderStatus.IN_DELIVERY, "Кур'єр забрав замовлення")
    manager.assign_courier("ORD-0002", olena.courier_id)
    manager.assign_courier("ORD-0006", manager.couriers[2].courier_id)
    manager.change_status("ORD-0006", OrderStatus.IN_DELIVERY, "Кур'єр забрав замовлення")
    manager.change_status("ORD-0006", OrderStatus.DELIVERED, "Доставлено клієнту")
    manager.change_status("ORD-0005", OrderStatus.CANCELLED, "Клієнт відмовився")
    return len(manager)
