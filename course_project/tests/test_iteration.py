import unittest
from datetime import datetime, timedelta

from delivery_system.enums import DeliveryType, OrderStatus
from delivery_system.exceptions import ValidationError
from delivery_system.iterators import ActiveDeliveryIterator

from .helpers import add_order, make_manager


class IteratorTests(unittest.TestCase):
    def setUp(self):
        self.manager = make_manager()
        add_order(self.manager)                                                    # ORD-0001 стандартна
        add_order(self.manager, kind=DeliveryType.EXPRESS, priority_level=3)       # ORD-0002 експрес
        add_order(self.manager)                                                    # ORD-0003 не активна
        add_order(self.manager, kind=DeliveryType.EXPRESS, priority_level=1)       # ORD-0004 експрес

    def test_only_active_in_priority_order(self):
        self.manager.assign_courier("ORD-0001", "CR-01")
        self.manager.assign_courier("ORD-0002", "CR-02")
        ids = [d.order.order_id for d in self.manager.active_deliveries()]
        self.assertEqual(ids, ["ORD-0002", "ORD-0001"])

    def test_empty_when_no_active(self):
        self.assertEqual(list(self.manager.active_deliveries()), [])

    def test_iterator_protocol(self):
        iterator = self.manager.active_deliveries()
        self.assertIsInstance(iterator, ActiveDeliveryIterator)
        self.assertIs(iter(iterator), iterator)
        with self.assertRaises(StopIteration):
            next(iterator)

    def test_used_in_for_loop(self):
        self.manager.assign_courier("ORD-0004", "CR-01")
        found = [delivery.order.order_id for delivery in self.manager.active_deliveries()]
        self.assertEqual(found, ["ORD-0004"])


class GeneratorTests(unittest.TestCase):
    def setUp(self):
        self.manager = make_manager()
        past = datetime.now() - timedelta(hours=3)
        add_order(self.manager, created_at=past)                  # ORD-0001 прострочена
        add_order(self.manager)                                   # ORD-0002 нова
        add_order(self.manager, created_at=past)                  # ORD-0003 прострочена, але скасована
        self.manager.change_status("ORD-0003", OrderStatus.CANCELLED)

    def test_courier_orders_is_lazy_generator(self):
        self.manager.assign_courier("ORD-0001", "CR-01")
        generator = self.manager.courier_orders("CR-01")
        self.assertTrue(hasattr(generator, "__next__"))
        self.assertEqual(next(generator).order.order_id, "ORD-0001")
        with self.assertRaises(StopIteration):
            next(generator)

    def test_courier_orders_includes_finished(self):
        self.manager.assign_courier("ORD-0001", "CR-01")
        self.manager.change_status("ORD-0001", OrderStatus.IN_DELIVERY)
        self.manager.change_status("ORD-0001", OrderStatus.DELIVERED)
        self.assertEqual([d.order.order_id for d in self.manager.courier_orders("CR-01")], ["ORD-0001"])
        self.assertEqual(list(self.manager.courier_orders("CR-02")), [])

    def test_overdue_generator(self):
        self.assertEqual([d.order.order_id for d in self.manager.overdue_deliveries()], ["ORD-0001"])
        later = datetime.now() + timedelta(days=1)
        self.assertEqual(len(list(self.manager.overdue_deliveries(later))), 2)

    def test_pages_generator(self):
        pages = list(self.manager.pages(2))
        self.assertEqual([len(p) for p in pages], [2, 1])
        self.assertEqual(list(self.manager.pages(10))[0][0].order.order_id, "ORD-0001")

    def test_pages_invalid_size(self):
        with self.assertRaises(ValidationError):
            list(self.manager.pages(0))

    def test_pages_empty_manager(self):
        self.assertEqual(list(make_manager().pages(3)), [])


if __name__ == "__main__":
    unittest.main()
