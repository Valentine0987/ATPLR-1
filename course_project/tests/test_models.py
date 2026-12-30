import unittest
from datetime import datetime, timedelta

from delivery_system.enums import DeliveryType, OrderStatus
from delivery_system.exceptions import InvalidStatusTransitionError, ValidationError
from delivery_system.models import (Courier, Customer, Delivery, ExpressDelivery, Order, Restaurant,
                                    StandardDelivery, create_delivery)


def make_order(cost=500, weight=2, created_at=None) -> Order:
    customer = Customer("C-001", "Анна", "+380671234567", "вул. Соборна, 1")
    restaurant = Restaurant("R-01", "Ресторан", "вул. Центральна, 2", 4.5)
    return Order("ORD-0001", customer, restaurant, cost, weight, created_at)


class ValidationTests(unittest.TestCase):
    def test_customer_requires_name_address_and_phone(self):
        with self.assertRaises(ValidationError):
            Customer("C", " ", "+380671234567", "адреса")
        with self.assertRaises(ValidationError):
            Customer("C", "Анна", "+380671234567", "")
        with self.assertRaises(ValidationError):
            Customer("C", "Анна", "12345", "адреса")

    def test_restaurant_rating_range(self):
        with self.assertRaises(ValidationError):
            Restaurant("R", "Назва", "адреса", 5.5)

    def test_courier_validation(self):
        with self.assertRaises(ValidationError):
            Courier("CR", "", "+380671234567")

    def test_order_cost_and_weight_setters(self):
        order = make_order()
        for bad_cost in (0, -10, "abc", True):
            with self.assertRaises(ValidationError):
                order.items_cost = bad_cost
        for bad_weight in (0, -1, 30.5):
            with self.assertRaises(ValidationError):
                order.weight_kg = bad_weight
        order.items_cost, order.weight_kg = 750, 30
        self.assertEqual((order.items_cost, order.weight_kg), (750.0, 30.0))

    def test_order_id_cannot_be_empty(self):
        customer = Customer("C", "Анна", "+380671234567", "адреса")
        with self.assertRaises(ValidationError):
            Order(" ", customer, Restaurant("R", "Н", "А"), 100, 1)

    def test_distance_limits(self):
        for bad in (0, -5, 51, "10"):
            with self.assertRaises(ValidationError):
                StandardDelivery(make_order(), bad)

    def test_priority_level_range(self):
        for bad in (0, 4, 1.5, True):
            with self.assertRaises(ValidationError):
                ExpressDelivery(make_order(), 5, bad)

    def test_validation_error_is_value_error(self):
        self.assertTrue(issubclass(ValidationError, ValueError))


class StatusTests(unittest.TestCase):
    def test_enum_transitions(self):
        self.assertTrue(OrderStatus.CREATED.can_move_to(OrderStatus.ACCEPTED))
        self.assertFalse(OrderStatus.CREATED.can_move_to(OrderStatus.DELIVERED))
        self.assertEqual(OrderStatus.DELIVERED.allowed_next(), ())
        self.assertTrue(OrderStatus.IN_DELIVERY.is_active)
        self.assertTrue(OrderStatus.CANCELLED.is_final)

    def test_change_status_records_history(self):
        order = make_order()
        order.change_status(OrderStatus.ACCEPTED, "прийнято")
        self.assertEqual(order.status, OrderStatus.ACCEPTED)
        self.assertEqual(len(order.history), 2)
        self.assertEqual(order.history[-1].old_status, OrderStatus.CREATED)

    def test_invalid_transition_rejected(self):
        order = make_order()
        with self.assertRaises(InvalidStatusTransitionError):
            order.change_status(OrderStatus.DELIVERED)
        self.assertEqual(order.status, OrderStatus.CREATED)

    def test_status_is_read_only(self):
        with self.assertRaises(AttributeError):
            make_order().status = OrderStatus.DELIVERED


class PolymorphismTests(unittest.TestCase):
    def test_cost_and_time_differ_by_type(self):
        standard = StandardDelivery(make_order(), 10)
        express = ExpressDelivery(make_order(), 10, 2)
        self.assertEqual(standard.calculate_cost(), 190.0)
        self.assertEqual(standard.calculate_time(), 70)
        self.assertEqual(express.calculate_cost(), 350.0)
        self.assertEqual(express.calculate_time(), 40)
        self.assertGreater(express.priority, standard.priority)

    def test_common_interface_for_list_of_deliveries(self):
        deliveries = [StandardDelivery(make_order(), 4), ExpressDelivery(make_order(), 4)]
        self.assertTrue(all(isinstance(d, Delivery) for d in deliveries))
        self.assertEqual([d.delivery_type for d in deliveries], [DeliveryType.STANDARD, DeliveryType.EXPRESS])
        self.assertEqual(len({d.calculate_cost() for d in deliveries}), 2)

    def test_base_class_is_abstract(self):
        with self.assertRaises(TypeError):
            Delivery(make_order(), 5)

    def test_factory_creates_right_class(self):
        self.assertIsInstance(create_delivery(DeliveryType.STANDARD, make_order(), 5), StandardDelivery)
        self.assertIsInstance(create_delivery(DeliveryType.EXPRESS, make_order(), 5, priority_level=3), ExpressDelivery)

    def test_total_cost_includes_items(self):
        self.assertEqual(StandardDelivery(make_order(cost=1000), 12).total_cost(), 1220.0)


class MagicMethodTests(unittest.TestCase):
    def test_str_and_repr(self):
        delivery = ExpressDelivery(make_order(), 3, 2)
        self.assertIn("ORD-0001", str(delivery))
        self.assertIn("Експрес", str(delivery))
        self.assertEqual(repr(delivery), "ExpressDelivery(order_id='ORD-0001', distance_km=3.0, status=CREATED)")
        self.assertIn("ORD-0001", repr(make_order()))

    def test_comparison_by_time_then_priority(self):
        fast = ExpressDelivery(make_order(), 3)
        slow = StandardDelivery(make_order(), 3)
        self.assertTrue(fast < slow)
        self.assertFalse(slow < fast)
        self.assertEqual([d.calculate_time() for d in sorted([slow, fast])], [19, 35])

    def test_comparison_with_other_type(self):
        with self.assertRaises(TypeError):
            StandardDelivery(make_order(), 3) < 5

    def test_overdue_logic(self):
        created = datetime(2026, 12, 1, 10, 0)
        delivery = StandardDelivery(make_order(created_at=created), 2)
        self.assertFalse(delivery.is_overdue(created + timedelta(minutes=29)))
        self.assertTrue(delivery.is_overdue(created + timedelta(minutes=31)))
        delivery.order.change_status(OrderStatus.CANCELLED)
        self.assertFalse(delivery.is_overdue(created + timedelta(hours=5)))


if __name__ == "__main__":
    unittest.main()
