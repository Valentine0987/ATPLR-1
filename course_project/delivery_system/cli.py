"""Консольний інтерфейс: взаємодія з користувачем, уся бізнес-логіка — у DeliveryManager."""
from enum import Enum
from typing import List, Optional, Type

from .demo import load_demo_data
from .enums import DeliveryType, OrderStatus, SortKey
from .exceptions import DeliveryError, ValidationError
from .manager import DeliveryManager
from .storage import AppConfig, Storage

MENU = """
==================================================
  ГОЛОВНЕ МЕНЮ: {company}
==================================================
  1. Показати всі доставки (посторінково)
  2. Деталі доставки за номером
  3. Створити нову доставку
  4. Редагувати доставку
  5. Змінити статус доставки
  6. Призначити кур'єра (прийняття замовлення)
  7. Видалити доставку
  8. Пошук (номер, ім'я, телефон)
  9. Фільтрація за статусом і типом
 10. Сортування
 11. Активні доставки (за пріоритетом)
 12. Замовлення кур'єра
 13. Прострочені доставки
 14. Статистика
 15. Кур'єри та ресторани
 16. Додати кур'єра
 17. Завантажити демонстраційні дані
 18. Зберегти стан системи
 19. Завантажити стан системи
 20. Експортувати звіт у CSV
 21. Додати ресторан
 22. Видалити ресторан
 23. Видалити кур'єра
  0. Вихід (з автозбереженням)
=================================================="""


class ConsoleApp:
    """Інтерактивний консольний застосунок."""

    def __init__(self, config: AppConfig, manager: Optional[DeliveryManager] = None):
        self.config = config
        self.manager = manager or DeliveryManager(config.service_fee_rate)
        self.storage = Storage(config)

    # --- життєвий цикл --------------------------------------------------------
    def run(self) -> None:
        self.start()
        while True:
            print(MENU.format(company=self.config.company_name))
            try:
                if self.dispatch(input("Оберіть дію: ").strip()):
                    return
            except (EOFError, KeyboardInterrupt):
                print("\nВвід перервано. Виконую автозбереження...")
                self.save_state()
                return
            except (DeliveryError, ValueError, KeyError, IndexError) as error:
                print(f"\n[Помилка]: {error}")
                print("Повертаємося до головного меню.")
            except Exception as error:
                print(f"\n[Критична помилка інтерфейсу]: {error!r}")

    def start(self) -> None:
        print(f"Ласкаво просимо до системи «{self.config.company_name}»!")
        try:
            restored = self.storage.load_state(self.manager)
        except DeliveryError as error:
            print(f"[Увага] {error}")
            restored = False
        if restored:
            print(f"[Дані] Стан відновлено з файлу {self.config.data_file}: доставок — {len(self.manager)}.")
        else:
            print("[Дані] Збережених даних немає. Створіть доставку або виберіть пункт 17 (демо-дані).")

    def dispatch(self, choice: str) -> bool:
        """Виконує команду меню; повертає True, якщо потрібно завершити програму."""
        match choice:
            case "1":
                self.show_all()
            case "2":
                self.show_details()
            case "3":
                self.create_delivery()
            case "4":
                self.edit_delivery()
            case "5":
                self.change_status()
            case "6":
                self.assign_courier()
            case "7":
                self.remove_delivery()
            case "8":
                self.search()
            case "9":
                self.filter()
            case "10":
                self.sort()
            case "11":
                self.print_list(self.manager.active_deliveries(), "Активні доставки за пріоритетом")
            case "12":
                self.show_courier_orders()
            case "13":
                self.print_list(self.manager.overdue_deliveries(), "Прострочені доставки")
            case "14":
                self.show_statistics()
            case "15":
                self.show_directories()
            case "16":
                self.add_courier()
            case "17":
                print(f"[Дані] Завантажено демонстраційні дані. Доставок у системі: {load_demo_data(self.manager)}.")
            case "18":
                self.save_state()
            case "19":
                self.load_state()
            case "20":
                print(f"[CSV] Звіт збережено: {self.storage.export_report(self.manager)}")
            case "21":
                self.add_restaurant()
            case "22":
                self.remove_restaurant()
            case "23":
                self.remove_courier()
            case "0":
                print("\nЗавершення роботи. Дякуємо, що користувалися нашою системою!")
                self.save_state()
                return True
            case _:
                print("[Увага] Невідома команда! Оберіть пункт від 0 до 23.")
        return False

    # --- допоміжні функції введення -------------------------------------------
    @staticmethod
    def ask(prompt: str) -> str:
        return input(prompt).strip()

    @staticmethod
    def parse_number(text: str, convert=float):
        try:
            return convert(text.replace(",", "."))
        except ValueError:
            raise ValidationError(f"очікувалось число, а введено «{text}»!") from None

    @classmethod
    def ask_number(cls, prompt: str, convert=float):
        return cls.parse_number(cls.ask(prompt), convert)

    @classmethod
    def ask_enum(cls, enum_type: Type[Enum], title: str, optional: bool = False) -> Optional[Enum]:
        """Вибір члена Enum за номером; для необов'язкового вибору порожній ввід повертає None."""
        members = list(enum_type)
        options = ", ".join(f"{i} — {m.value}" for i, m in enumerate(members, 1))
        hint = "Enter — будь-який; " if optional else ""
        text = cls.ask(f"{title} ({hint}{options}): ")
        if optional and not text:
            return None
        index = cls.parse_number(text, int)
        if not 1 <= index <= len(members):
            raise ValidationError(f"оберіть число від 1 до {len(members)}!")
        return members[index - 1]

    def print_list(self, deliveries, title: str) -> None:
        print(f"\n--- {title} ---")
        count = 0
        for delivery in deliveries:
            count += 1
            print(f"  {delivery}")
        if count == 0:
            print("  Записів немає.")

    # --- команди ---------------------------------------------------------------
    def show_all(self) -> None:
        if len(self.manager) == 0:
            print("[Інфо] База доставок порожня.")
            return
        pages = self.manager.pages(self.config.page_size)
        for number, page in enumerate(pages, 1):
            self.print_list(page, f"Сторінка {number}")
            if number * self.config.page_size < len(self.manager):
                if self.ask("Enter — наступна сторінка, q — зупинити: ").lower() == "q":
                    return

    def show_details(self) -> None:
        delivery = self.manager[self.ask("Номер замовлення (наприклад, ORD-0001): ")]
        print("\n" + delivery.describe(self.config.date_format))

    def create_delivery(self) -> None:
        for restaurant in self.manager.restaurants:
            print(f"  {restaurant.restaurant_id}: {restaurant.name} ({restaurant.address}), рейтинг {restaurant.rating}")
        restaurant_id = self.ask("Номер ресторану (наприклад, R-01): ")
        name = self.ask("Ім'я клієнта: ")
        phone = self.ask("Телефон клієнта: ")
        address = self.ask("Адреса доставки: ")
        items_cost = self.ask_number("Вартість страв (грн): ")
        weight_kg = self.ask_number("Вага замовлення (кг): ")
        distance_km = self.ask_number("Відстань доставки (км): ")
        kind = self.ask_enum(DeliveryType, "Тип доставки")
        contactless = priority_level = None
        if kind == DeliveryType.STANDARD:
            contactless = self.ask("Безконтактна доставка? (так/ні): ").lower() in ("так", "т", "y", "yes")
        else:
            priority_level = self.ask_number("Рівень пріоритету (1-3): ", int)
        delivery = self.manager.place_order(
            name, phone, address, restaurant_id, items_cost, weight_kg, distance_km, kind,
            contactless=bool(contactless), priority_level=priority_level or 1)
        print(f"[Успіх] Доставку створено: {delivery}")

    def edit_delivery(self) -> None:
        order_id = self.ask("Номер замовлення: ")
        delivery = self.manager[order_id]
        print(f"Поточні дані: {delivery}")
        fields = {"1": ("distance_km", "Нова відстань (км): ", float),
                  "2": ("items_cost", "Нова вартість страв (грн): ", float),
                  "3": ("weight_kg", "Нова вага (кг): ", float),
                  "4": ("address", "Нова адреса: ", str),
                  "5": ("phone", "Новий телефон: ", str)}
        print("Що змінити? 1 — відстань, 2 — вартість страв, 3 — вага, 4 — адреса, 5 — телефон")
        field = fields.get(self.ask("Поле: "))
        if field is None:
            raise ValidationError("оберіть число від 1 до 5!")
        name, prompt, convert = field
        value = self.ask_number(prompt, convert) if convert is not str else self.ask(prompt)
        updated = self.manager.update_delivery(order_id, **{name: value})
        print(f"[Успіх] Дані змінено: {updated}")

    def change_status(self) -> None:
        delivery = self.manager[self.ask("Номер замовлення: ")]
        allowed = delivery.order.status.allowed_next()
        if not allowed:
            raise ValidationError("замовлення завершено, статус змінити не можна!")
        print("Доступні переходи: " + ", ".join(f"{i} — {s.value}" for i, s in enumerate(allowed, 1)))
        index = self.ask_number("Новий статус: ", int)
        if not 1 <= index <= len(allowed):
            raise ValidationError(f"оберіть число від 1 до {len(allowed)}!")
        updated = self.manager.change_status(delivery.order.order_id, allowed[index - 1])
        print(f"[Успіх] Статус змінено: {updated}")

    def assign_courier(self) -> None:
        order_id = self.ask("Номер замовлення: ")
        self.show_directories(restaurants=False)
        delivery = self.manager.assign_courier(order_id, self.ask("Номер кур'єра (наприклад, CR-01): "))
        print(f"[Успіх] Кур'єр {delivery.courier.name} прийняв замовлення {order_id}.")

    def remove_delivery(self) -> None:
        removed = self.manager.remove_delivery(self.ask("Номер замовлення: "))
        print(f"[Успіх] Видалено: {removed.order.order_id}")

    def search(self) -> None:
        self.print_list(self.manager.search(self.ask("Запит: ")), "Результати пошуку")

    def filter(self) -> None:
        status = self.ask_enum(OrderStatus, "Статус", optional=True)
        kind = self.ask_enum(DeliveryType, "Тип", optional=True)
        self.print_list(self.manager.filter_by(status, kind), "Результати фільтрації")

    def sort(self) -> None:
        key = self.ask_enum(SortKey, "Критерій")
        reverse = self.ask("За спаданням? (так/ні): ").lower() in ("так", "т", "y", "yes")
        self.print_list(self.manager.sorted_by(key, reverse), f"Сортування: {key.value}")

    def show_courier_orders(self) -> None:
        self.show_directories(restaurants=False)
        courier = self.manager.get_courier(self.ask("Номер кур'єра: "))
        self.print_list(self.manager.courier_orders(courier.courier_id), f"Замовлення кур'єра {courier.name}")

    def show_statistics(self) -> None:
        stats = self.manager.statistics()
        print("\n--- Статистика ---")
        print(f"Усього доставок: {stats.total}")
        for status, count in stats.by_status.items():
            print(f"  {status.value}: {count}")
        for kind, count in stats.by_type.items():
            print(f"  Доставок типу «{kind.value}»: {count}")
        print(f"Середня сума замовлення: {stats.average_cost:.2f} грн")
        print(f"Середній орієнтовний час: {stats.average_time:.1f} хв")
        print(f"Виручка за доставлені (зі збором {self.config.service_fee_rate:.0%}): {stats.revenue:.2f} грн")
        print(f"Прострочених: {stats.overdue}; зайнятих кур'єрів: {stats.busy_couriers}")

    def show_directories(self, restaurants: bool = True) -> None:
        print("\n--- Кур'єри ---")
        for courier in self.manager.couriers:
            state = "зайнятий" if courier.is_busy else "вільний"
            print(f"  {courier.courier_id}: {courier.name}, {courier.phone}, {state}, виконано: {courier.completed_orders}")
        if restaurants:
            print("--- Ресторани ---")
            for restaurant in self.manager.restaurants:
                print(f"  {restaurant.restaurant_id}: {restaurant.name}, {restaurant.address}, рейтинг {restaurant.rating}")

    def add_courier(self) -> None:
        courier = self.manager.add_courier(self.ask("Ім'я кур'єра: "), self.ask("Телефон кур'єра: "))
        print(f"[Успіх] Кур'єра додано: {courier.courier_id}, {courier.name}")

    def save_state(self) -> None:
        print(f"[Збереження] Стан системи збережено: {self.storage.save_state(self.manager)}")

    def load_state(self) -> None:
        if self.storage.load_state(self.manager):
            print(f"[Відновлення] Стан відновлено. Доставок: {len(self.manager)}.")
        else:
            print("[Увага] Файл даних не знайдено.")

    def add_restaurant(self) -> None:
        name = self.ask("Назва ресторану: ")
        address = self.ask("Адреса ресторану: ")
        rating = self.ask_number("Рейтинг (0.0 - 5.0): ", float)
        restaurant = self.manager.add_restaurant(name, address, rating)
        print(f"[Успіх] Ресторан додано: {restaurant}")
    
    def remove_courier(self) -> None:
        courier_id = self.ask("ID кур'єра (наприклад, CR-01): ").strip()
        self.manager.remove_courier(courier_id)
        print(f"[Успіх] Кур'єра {courier_id} видалено.")


    def remove_restaurant(self) -> None:
        restaurant_id = self.ask("ID ресторану (наприклад, R-01): ").strip()
        self.manager.remove_restaurant(restaurant_id)
        print(f"[Успіх] Ресторан {restaurant_id} видалено.")

def main(config_path: str = "config.json") -> None:
    """Точка входу: зчитує налаштування й запускає меню."""
    try:
        config, found = AppConfig.load(config_path)
    except DeliveryError as error:
        print(f"[Увага] {error}. Використано налаштування за замовчуванням.")
        config, found = AppConfig(), False
    if not found:
        print(f"[Увага] Файл налаштувань {config_path} не знайдено, використано значення за замовчуванням.")
    ConsoleApp(config).run()
