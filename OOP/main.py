import sys

from delivery_system import Customer, DeliveryManager, ExpressDelivery, Order, Restaurant, StandardDelivery

RESTAURANT = Restaurant("R1", "Мак Дональдс", "вул. Хмельницьке шосе, 2", 4.8)


def show_menu():
    print("\n" + "=" * 34)
    print("   ГОЛОВНЕ МЕНЮ СИСТЕМИ ДОСТАВКИ")
    print("=" * 34)
    print("1. Показати всі доставки")
    print("2. Додати нову доставку")
    print("3. Зберегти стан системи")
    print("4. Експортувати звіт у CSV")
    print("0. Вихід із програми")
    print("=" * 34)


def read_number(prompt: str, convert=float):
    text = input(prompt).strip()
    try:
        return convert(text)
    except ValueError:
        raise ValueError(f"очікувалось число, а введено «{text}»!") from None


def read_new_delivery(order_number: int):
    name = input("Ім'я клієнта: ").strip()
    if not name:
        raise ValueError("ім'я клієнта не може бути порожнім!")
    phone = input("Телефон клієнта: ").strip()
    address = input("Адреса доставки: ").strip()
    items_cost = read_number("Вартість страв (грн): ")
    weight_kg = read_number("Вага замовлення (кг): ")
    distance_km = read_number("Відстань доставки (км): ")
    delivery_type = input("Тип доставки (1 — стандартна, 2 — експрес): ").strip()

    customer = Customer(f"C{order_number}", name, phone, address)
    order = Order(f"ORD-{order_number:03d}", customer, RESTAURANT, items_cost, weight_kg)
    match delivery_type:
        case "1":
            return StandardDelivery(order, distance_km)
        case "2":
            return ExpressDelivery(order, distance_km, read_number("Рівень пріоритету (1-3): ", int))
        case _:
            raise ValueError("тип доставки має бути 1 або 2!")


def main():
    manager = DeliveryManager()
    manager.load_config()
    manager.load_backup()
    print(f"Ласкаво просимо до системи «{manager.config['company_name']}»!")

    while True:
        show_menu()
        try:
            choice = input("Оберіть дію: ").strip()
            match choice:
                case "1":
                    manager.show_all()
                case "2":
                    manager.add_delivery(read_new_delivery(len(manager) + 1))
                    print("[Success] Доставку успішно додано!")
                case "3":
                    manager.save_backup()
                case "4":
                    manager.export_report()
                case "0":
                    print("\nЗавершення роботи. Дякуємо, що користувалися нашою системою!")
                    manager.save_backup()
                    sys.exit(0)
                case _:
                    print("[Warning] Невідома команда! Оберіть пункт від 0 до 4.")
        except ValueError as error:
            print(f"\n[Помилка введення даних]: {error}")
            print("Повертаємося до головного меню. Спробуйте ще раз.")
        except Exception as error:
            print(f"\n[Критична помилка інтерфейсу]: {error}")


if __name__ == "__main__":
    main()
