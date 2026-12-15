import unittest

from delivery_system.enums import OrderStatus
from delivery_system.exceptions import CourierBusyError, InvalidStatusTransitionError
from delivery_system.transactions import CourierAcceptance, EditTransaction

from .helpers import add_order, make_manager


class EditTransactionTests(unittest.TestCase):
    def setUp(self):
        self.manager = make_manager()
        self.delivery = add_order(self.manager, items_cost=500, distance_km=5)

    def test_commit_on_success(self):
        transaction = EditTransaction(self.delivery)
        with transaction as delivery:
            delivery.distance_km = 9
            delivery.order.items_cost = 650
        self.assertTrue(transaction.committed)
        self.assertFalse(transaction.rolled_back)
        self.assertEqual((self.delivery.distance_km, self.delivery.order.items_cost), (9.0, 650.0))

    def test_rollback_on_error(self):
        transaction = EditTransaction(self.delivery)
        with self.assertRaises(RuntimeError):
            with transaction as delivery:
                delivery.distance_km = 9
                delivery.order.items_cost = 650
                raise RuntimeError("збій")
        self.assertTrue(transaction.rolled_back)
        self.assertEqual((self.delivery.distance_km, self.delivery.order.items_cost), (5.0, 500.0))

    def test_rollback_restores_status_history(self):
        with self.assertRaises(RuntimeError):
            with EditTransaction(self.delivery) as delivery:
                delivery.order.change_status(OrderStatus.CANCELLED)
                raise RuntimeError("збій")
        self.assertEqual(self.delivery.order.status, OrderStatus.CREATED)
        self.assertEqual(len(self.delivery.order.history), 1)

    def test_exception_is_not_suppressed(self):
        with self.assertRaises(ValueError):
            with EditTransaction(self.delivery):
                raise ValueError("не приховується")


class CourierAcceptanceTests(unittest.TestCase):
    def setUp(self):
        self.manager = make_manager()
        self.delivery = add_order(self.manager)
        self.courier = self.manager.get_courier("CR-01")

    def test_success_marks_courier_busy_and_status(self):
        with CourierAcceptance(self.delivery, self.courier) as delivery:
            self.assertIs(delivery, self.delivery)
            self.assertTrue(self.courier.is_busy)
        self.assertEqual(self.delivery.order.status, OrderStatus.ACCEPTED)
        self.assertIs(self.delivery.courier, self.courier)
        self.assertIsNotNone(self.delivery.accepted_at)

    def test_rollback_on_error_inside_block(self):
        with self.assertRaises(RuntimeError):
            with CourierAcceptance(self.delivery, self.courier):
                raise RuntimeError("збій під час передачі")
        self.assertFalse(self.courier.is_busy)
        self.assertIsNone(self.delivery.courier)
        self.assertEqual(self.delivery.order.status, OrderStatus.CREATED)
        self.assertIsNone(self.delivery.accepted_at)

    def test_busy_courier_rejected(self):
        self.courier.is_busy = True
        with self.assertRaises(CourierBusyError):
            with CourierAcceptance(self.delivery, self.courier):
                pass
        self.assertEqual(self.delivery.order.status, OrderStatus.CREATED)

    def test_only_new_order_can_be_accepted(self):
        self.delivery.order.change_status(OrderStatus.CANCELLED)
        with self.assertRaises(InvalidStatusTransitionError):
            with CourierAcceptance(self.delivery, self.courier):
                pass
        self.assertFalse(self.courier.is_busy)


if __name__ == "__main__":
    unittest.main()
