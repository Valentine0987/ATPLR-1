"""Власний ітератор для кастомного обходу доставок."""
from typing import List

from .models import Delivery


class ActiveDeliveryIterator:
    """Обходить лише активні доставки в порядку спадання пріоритету, а за рівних пріоритетів — за часом створення."""

    def __init__(self, deliveries: List[Delivery]):
        self._queue = sorted(
            (d for d in deliveries if d.order.status.is_active),
            key=lambda d: (-d.priority, d.order.created_at),
        )
        self._index = 0

    def __iter__(self) -> "ActiveDeliveryIterator":
        return self

    def __next__(self) -> Delivery:
        if self._index >= len(self._queue):
            raise StopIteration
        delivery = self._queue[self._index]
        self._index += 1
        return delivery
