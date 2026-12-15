import unittest

from delivery_system.enums import DeliveryType, OrderStatus, SortKey
from delivery_system.exceptions import EntityNotFoundError, ValidationError
from delivery_system.manager import DeliveryManager, FeeCalculator
from delivery_system.models import ExpressDelivery, StandardDelivery

from .helpers import add_order, make_manager


class CollectionTests(unittest.TestCase):
    def setUp(self):
        self.manager = make_manager()
        self.first = add_order(self.manager, name="Анна Іванова", items_cost=1000, distance_km=12)
        self.second = add_order(self.manager, name="Богдан Петренко", kind=DeliveryType.EXPRESS,
                                items_cost=300, distance_km=3, priority_level=2)

    def test_len_and_contains(self):
        self.assertEqual(len(self.manager), 2)
        self.assertIn("ORD-0001", self.manager)
        self.assertNotIn("ORD-9999", self.manager)

    def test_getitem_by_id_and_index(self):
        self.assertIs(self.manager["ORD-0002"], self.second)
        self.assertIs(self.manager[0], self.first)
        self.assertIs(self.manager[-1], self.second)

    def test_getitem_missing_id_raises_keyerror(self):
        with self.assertRaises(KeyError):
            self.manager["ORD-9999"]
        with self.assertRaises(EntityNotFoundError) as context:
            self.manager["ORD-9999"]
        self.assertIn("ORD-9999", str(context.exception))

    def test_getitem_bad_index_and_type(self):
        with self.assertRaises(IndexError):
            self.manager[10]
        with self.assertRaises(TypeError):
            self.manager[1.5]

    def test_ids_are_sequential(self):
        self.assertEqual([self.first.order.order_id, self.second.order.order_id], ["ORD-0001", "ORD-0002"])

    def test_failed_order_does_not_consume_number(self):
        with self.assertRaises(ValidationError):
            add_order(self.manager, items_cost=-5)
        self.assertEqual(add_order(self.manager).order.order_id, "ORD-0003")

    def test_unknown_restaurant(self):
        with self.assertRaises(EntityNotFoundError):
            add_order(self.manager, restaurant_id="R-99")

    def test_add_delivery_type_and_duplicates(self):
        with self.assertRaises(TypeError):
            self.manager.add_delivery("не доставка")
        with self.assertRaises(ValidationError):
            self.manager.add_delivery(self.first)

    def test_remove_delivery(self):
        self.manager.remove_delivery("ORD-0001")
        self.assertEqual(len(self.manager), 1)
        with self.assertRaises(EntityNotFoundError):
            self.manager.remove_delivery("ORD-0001")

    def test_cannot_remove_active_delivery(self):
        self.manager.assign_courier("ORD-0001", "CR-01")
        with self.assertRaises(ValidationError):
            self.manager.remove_delivery("ORD-0001")
        self.assertEqual(len(self.manager), 2)


class OperationsTests(unittest.TestCase):
    def setUp(self):
        self.manager = make_manager()
        add_order(self.manager, name="Анна Іванова", phone="+380671111111", items_cost=1000, distance_km=12)
        add_order(self.manager, name="Богдан Петренко", phone="+380672222222", kind=DeliveryType.EXPRESS,
                  items_cost=300, distance_km=3, priority_level=3)
        add_order(self.manager, name="Анатолій Коваль", phone="+380673333333", items_cost=200, distance_km=2)

    def test_assign_courier_and_status_flow(self):
        delivery = self.manager.assign_courier("ORD-0001", "CR-01")
        self.assertEqual(delivery.order.status, OrderStatus.ACCEPTED)
        self.assertTrue(self.manager.get_courier("CR-01").is_busy)
        self.manager.change_status("ORD-0001", OrderStatus.IN_DELIVERY)
        self.manager.change_status("ORD-0001", OrderStatus.DELIVERED)
        courier = self.manager.get_courier("CR-01")
        self.assertFalse(courier.is_busy)
        self.assertEqual(courier.completed_orders, 1)
        self.assertIsNotNone(delivery.delivered_at)

    def test_busy_courier_rejected(self):
        self.manager.assign_courier("ORD-0001", "CR-01")
        with self.assertRaises(ValidationError):
            self.manager.assign_courier("ORD-0002", "CR-01")
        self.assertEqual(self.manager["ORD-0002"].order.status, OrderStatus.CREATED)

    def test_accepted_status_requires_courier(self):
        with self.assertRaises(ValidationError):
            self.manager.change_status("ORD-0001", OrderStatus.ACCEPTED)

    def test_invalid_transition(self):
        with self.assertRaises(ValidationError):
            self.manager.change_status("ORD-0001", OrderStatus.DELIVERED)

    def test_cancel_frees_courier(self):
        self.manager.assign_courier("ORD-0001", "CR-01")
        self.manager.change_status("ORD-0001", OrderStatus.CANCELLED, "відмова")
        self.assertFalse(self.manager.get_courier("CR-01").is_busy)

    def test_update_delivery_success(self):
        self.manager.update_delivery("ORD-0001", distance_km=4, items_cost=800, address="вул. Нова, 1")
        delivery = self.manager["ORD-0001"]
        self.assertEqual((delivery.distance_km, delivery.order.items_cost), (4.0, 800.0))
        self.assertEqual(delivery.order.customer.address, "вул. Нова, 1")

    def test_update_delivery_rolls_back_on_error(self):
        before = (self.manager["ORD-0001"].distance_km, self.manager["ORD-0001"].order.items_cost)
        with self.assertRaises(ValidationError):
            self.manager.update_delivery("ORD-0001", items_cost=900, distance_km=500)
        after = (self.manager["ORD-0001"].distance_km, self.manager["ORD-0001"].order.items_cost)
        self.assertEqual(before, after)

    def test_update_rejects_unknown_or_foreign_fields(self):
        with self.assertRaises(ValidationError):
            self.manager.update_delivery("ORD-0001", priority_level=2)
        with self.assertRaises(ValidationError):
            self.manager.update_delivery("ORD-0002", contactless=True)
        with self.assertRaises(ValidationError):
            self.manager.update_delivery("ORD-0001", status="x")
        with self.assertRaises(ValidationError):
            self.manager.update_delivery("ORD-0001")

    def test_update_final_delivery_forbidden(self):
        self.manager.change_status("ORD-0003", OrderStatus.CANCELLED)
        with self.assertRaises(ValidationError):
            self.manager.update_delivery("ORD-0003", distance_km=5)

    def test_search(self):
        self.assertEqual([d.order.order_id for d in self.manager.search("ord-0002")], ["ORD-0002"])
        self.assertEqual(len(self.manager.search("ан")), 3)
        self.assertEqual(len(self.manager.search("петр")), 1)
        self.assertEqual(len(self.manager.search("+380672222222")), 1)
        self.assertEqual(self.manager.search("немає такого"), [])
        with self.assertRaises(ValidationError):
            self.manager.search("   ")

    def test_filter(self):
        self.manager.assign_courier("ORD-0001", "CR-01")
        self.assertEqual(len(self.manager.filter_by(status=OrderStatus.CREATED)), 2)
        self.assertEqual(len(self.manager.filter_by(kind=DeliveryType.EXPRESS)), 1)
        self.assertEqual(len(self.manager.filter_by(OrderStatus.ACCEPTED, DeliveryType.STANDARD)), 1)
        self.assertEqual(len(self.manager.filter_by()), 3)

    def test_sorting(self):
        ids = lambda key, reverse=False: [d.order.order_id for d in self.manager.sorted_by(key, reverse)]
        self.assertEqual(ids(SortKey.COST), ["ORD-0003", "ORD-0002", "ORD-0001"])
        self.assertEqual(ids(SortKey.TIME), ["ORD-0002", "ORD-0003", "ORD-0001"])
        self.assertEqual(ids(SortKey.PRIORITY, True)[0], "ORD-0002")
        self.assertEqual(ids(SortKey.DISTANCE), ["ORD-0003", "ORD-0002", "ORD-0001"])

    def test_statistics(self):
        self.manager.assign_courier("ORD-0001", "CR-01")
        stats = self.manager.statistics()
        self.assertEqual(stats.total, 3)
        self.assertEqual(stats.by_status[OrderStatus.CREATED], 2)
        self.assertEqual(stats.by_type[DeliveryType.EXPRESS], 1)
        self.assertEqual(stats.busy_couriers, 1)
        self.assertGreater(stats.average_cost, 0)

    def test_statistics_empty(self):
        stats = make_manager().statistics()
        self.assertEqual((stats.total, stats.average_cost, stats.revenue), (0, 0.0, 0.0))

    def test_revenue_counts_delivered_with_fee(self):
        self.manager.assign_courier("ORD-0003", "CR-01")
        self.manager.change_status("ORD-0003", OrderStatus.IN_DELIVERY)
        self.manager.change_status("ORD-0003", OrderStatus.DELIVERED)
        expected = self.manager["ORD-0003"].total_cost() * 1.1
        self.assertAlmostEqual(self.manager.statistics().revenue, expected)

    def test_fee_calculator_functor(self):
        calculator = FeeCalculator(0.1, history_size=2)
        deliveries = [self.manager[0], self.manager[1], self.manager[2]]
        prices = [calculator(d) for d in deliveries]
        self.assertAlmostEqual(prices[0], deliveries[0].total_cost() * 1.1)
        self.assertEqual(calculator.calculations_made, 3)
        self.assertAlmostEqual(calculator.total_revenue, sum(prices))
        self.assertEqual(len(calculator.history), 2)
        with self.assertRaises(ValidationError):
            FeeCalculator(1.5)


if __name__ == "__main__":
    unittest.main()


class DirectoryRemovalTests(unittest.TestCase):
    """Видалення ресторанів і кур'єрів."""

    def setUp(self):
        self.manager = DeliveryManager()
        self.restaurant = self.manager.add_restaurant("Тест", "вул. Тестова, 1", 4.5)
        self.courier = self.manager.add_courier("Кур'єр Тест", "+380501112233")

    def _order(self):
        return self.manager.place_order("Клієнт", "+380671112233", "вул. А, 1",
                                        self.restaurant.restaurant_id, 100, 1, 2)

    def test_remove_unused_restaurant_and_courier(self):
        self.manager.remove_restaurant(self.restaurant.restaurant_id)
        self.manager.remove_courier(self.courier.courier_id)
        self.assertEqual(self.manager.restaurants, [])
        self.assertEqual(self.manager.couriers, [])

    def test_restaurant_with_new_order_cannot_be_removed(self):
        self._order()
        with self.assertRaises(ValueError):
            self.manager.remove_restaurant(self.restaurant.restaurant_id)

    def test_busy_courier_cannot_be_removed(self):
        order = self._order()
        self.manager.assign_courier(order.order.order_id, self.courier.courier_id)
        with self.assertRaises(ValueError):
            self.manager.remove_courier(self.courier.courier_id)

    def test_missing_ids_raise_key_error_with_message(self):
        with self.assertRaises(KeyError) as ctx:
            self.manager.remove_restaurant("R-99")
        self.assertIn("R-99", str(ctx.exception))
        with self.assertRaises(KeyError):
            self.manager.remove_courier("CR-99")
