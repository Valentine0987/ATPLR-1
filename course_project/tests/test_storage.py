import json
import tempfile
import unittest
from pathlib import Path

from delivery_system.demo import load_demo_data
from delivery_system.enums import OrderStatus
from delivery_system.exceptions import StorageError, ValidationError
from delivery_system.manager import DeliveryManager
from delivery_system.models import ExpressDelivery, StandardDelivery
from delivery_system.storage import AppConfig, Storage

from .helpers import make_manager


class ConfigTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.path = Path(self.directory.name) / "config.json"

    def tearDown(self):
        self.directory.cleanup()

    def test_defaults_when_file_missing(self):
        config, found = AppConfig.load(str(self.path))
        self.assertFalse(found)
        self.assertEqual(config.page_size, 3)

    def test_load_values_and_ignore_unknown_keys(self):
        self.path.write_text(json.dumps({"company_name": "Піца", "page_size": 5, "невідомий": 1}), encoding="utf-8")
        config, found = AppConfig.load(str(self.path))
        self.assertTrue(found)
        self.assertEqual((config.company_name, config.page_size), ("Піца", 5))

    def test_save_and_load_round_trip(self):
        original = AppConfig(company_name="Тест", service_fee_rate=0.12, page_size=7)
        original.save(str(self.path))
        self.assertEqual(AppConfig.load(str(self.path))[0], original)

    def test_invalid_values_rejected(self):
        for bad in ({"service_fee_rate": 1.5}, {"page_size": 0}, {"company_name": " "}):
            self.path.write_text(json.dumps(bad), encoding="utf-8")
            with self.assertRaises(ValidationError):
                AppConfig.load(str(self.path))

    def test_broken_json(self):
        self.path.write_text("{ це не json", encoding="utf-8")
        with self.assertRaises(StorageError):
            AppConfig.load(str(self.path))


class PickleAndCsvTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        root = Path(self.directory.name)
        self.config = AppConfig(data_file=str(root / "d" / "state.pkl"), report_file=str(root / "r" / "report.csv"))
        self.storage = Storage(self.config)

    def tearDown(self):
        self.directory.cleanup()

    def test_state_round_trip_keeps_types_and_state(self):
        original = DeliveryManager()
        load_demo_data(original)
        self.storage.save_state(original)
        restored = DeliveryManager()
        self.assertTrue(self.storage.load_state(restored))
        self.assertEqual(len(restored), len(original))
        self.assertIsInstance(restored["ORD-0001"], StandardDelivery)
        self.assertIsInstance(restored["ORD-0002"], ExpressDelivery)
        self.assertEqual(restored["ORD-0001"].order.status, OrderStatus.IN_DELIVERY)
        self.assertEqual(restored["ORD-0001"].courier.name, "Іван Сушильний")
        self.assertEqual(restored["ORD-0001"].calculate_time(), original["ORD-0001"].calculate_time())
        self.assertEqual(len(restored["ORD-0001"].order.history), 3)
        self.assertEqual([c.is_busy for c in restored.couriers], [c.is_busy for c in original.couriers])

    def test_counters_survive_restart(self):
        original = DeliveryManager()
        load_demo_data(original)
        self.storage.save_state(original)
        restored = DeliveryManager()
        self.storage.load_state(restored)
        delivery = restored.place_order("Новий", "+380671234567", "адреса", "R-01", 100, 1, 1)
        self.assertEqual(delivery.order.order_id, "ORD-0007")

    def test_missing_file_returns_false(self):
        self.assertFalse(self.storage.load_state(DeliveryManager()))

    def test_corrupted_file(self):
        Path(self.config.data_file).parent.mkdir(parents=True)
        Path(self.config.data_file).write_bytes(b"not a pickle")
        with self.assertRaises(StorageError):
            self.storage.load_state(DeliveryManager())

    def test_wrong_structure(self):
        with self.assertRaises(ValidationError):
            DeliveryManager().load_state({"deliveries": []})

    def test_csv_report_structure(self):
        manager = DeliveryManager()
        load_demo_data(manager)
        path = self.storage.export_report(manager)
        lines = path.read_text(encoding="utf-8-sig").strip().splitlines()
        self.assertEqual(len(lines), len(manager) + 1)
        header = lines[0].split(";")
        self.assertEqual(len(header), 12)
        self.assertEqual(header[0], "Замовлення")
        self.assertTrue(all(len(line.split(";")) == 12 for line in lines))
        self.assertEqual(lines[1].split(";")[0], "ORD-0001")

    def test_csv_empty_manager(self):
        path = self.storage.export_report(make_manager())
        self.assertEqual(len(path.read_text(encoding="utf-8-sig").strip().splitlines()), 1)


if __name__ == "__main__":
    unittest.main()
