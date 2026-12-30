"""Персистентність: налаштування (JSON), повний стан (pickle) та звіт (CSV)."""
import csv
import json
import pickle
from dataclasses import asdict, dataclass, fields
from pathlib import Path

from .exceptions import StorageError, ValidationError
from .manager import DeliveryManager

REPORT_HEADER = ["Замовлення", "Клієнт", "Ресторан", "Тип доставки", "Відстань, км", "Час, хв",
                 "Доставка, грн", "Разом, грн", "Статус", "Кур'єр", "Створено", "Прострочено"]


@dataclass
class AppConfig:
    """Налаштування програми, що зберігаються у файлі JSON."""

    company_name: str = "Смачна доставка"
    service_fee_rate: float = 0.05
    page_size: int = 3
    data_file: str = "data/delivery.pkl"
    report_file: str = "reports/deliveries.csv"
    date_format: str = "%d.%m.%Y %H:%M"

    def __post_init__(self):
        if not self.company_name.strip():
            raise ValidationError("Назва компанії в налаштуваннях не може бути порожньою!")
        if not 0 <= self.service_fee_rate <= 1:
            raise ValidationError("service_fee_rate має бути в межах від 0 до 1!")
        if not isinstance(self.page_size, int) or self.page_size < 1:
            raise ValidationError("page_size має бути цілим числом, не меншим за 1!")

    @classmethod
    def load(cls, path: str = "config.json") -> tuple["AppConfig", bool]:
        """Зчитує налаштування; якщо файлу немає, повертає значення за замовчуванням."""
        file = Path(path)
        if not file.exists():
            return cls(), False
        try:
            raw = json.loads(file.read_text(encoding="utf-8"))
        except json.JSONDecodeError as error:
            raise StorageError(f"Файл налаштувань {path} пошкоджено: {error}") from None
        known = {f.name for f in fields(cls)}
        return cls(**{key: value for key, value in raw.items() if key in known}), True

    def save(self, path: str = "config.json") -> None:
        Path(path).write_text(json.dumps(asdict(self), ensure_ascii=False, indent=4), encoding="utf-8")


class Storage:
    """Зберігає та відновлює стан менеджера, формує CSV-звіт."""

    def __init__(self, config: AppConfig):
        self.config = config

    def save_state(self, manager: DeliveryManager) -> Path:
        path = Path(self.config.data_file)
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "wb") as file:
            pickle.dump(manager.get_state(), file)
        return path

    def load_state(self, manager: DeliveryManager) -> bool:
        """Відновлює стан із файлу; повертає False, якщо файлу ще немає."""
        path = Path(self.config.data_file)
        try:
            with open(path, "rb") as file:
                state = pickle.load(file)
        except FileNotFoundError:
            return False
        except (pickle.UnpicklingError, EOFError, AttributeError) as error:
            raise StorageError(f"Файл даних {path} пошкоджено: {error}") from None
        manager.load_state(state)
        return True

    def export_report(self, manager: DeliveryManager) -> Path:
        """Експортує плоску таблицю доставок у CSV (UTF-8 з BOM, роздільник «;» для Excel)."""
        path = Path(self.config.report_file)
        path.parent.mkdir(parents=True, exist_ok=True)
        now_format = self.config.date_format
        with open(path, "w", newline="", encoding="utf-8-sig") as file:
            writer = csv.writer(file, delimiter=";")
            writer.writerow(REPORT_HEADER)
            for index in range(len(manager)):
                delivery = manager[index]
                writer.writerow([
                    delivery.order.order_id,
                    delivery.order.customer.name,
                    delivery.order.restaurant.name,
                    delivery.delivery_type.value,
                    delivery.distance_km,
                    delivery.calculate_time(),
                    round(delivery.calculate_cost(), 2),
                    round(delivery.total_cost(), 2),
                    delivery.order.status.value,
                    delivery.courier.name if delivery.courier else "",
                    delivery.order.created_at.strftime(now_format),
                    "так" if delivery.is_overdue() else "ні",
                ])
        return path
