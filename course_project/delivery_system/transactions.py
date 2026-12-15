"""Власні менеджери контексту: транзакційне редагування та прийняття замовлення."""
import copy
from datetime import datetime

from .enums import OrderStatus
from .exceptions import CourierBusyError, InvalidStatusTransitionError
from .models import Courier, Delivery


class EditTransaction:
    """Транзакційне редагування: за помилки стан об'єкта повертається до початкового."""

    def __init__(self, target, shared: tuple = ()):
        self.target = target
        self.shared = shared
        self.committed = False
        self.rolled_back = False
        self._snapshot = {}
        self._shared_values = {}

    def __enter__(self):
        state = self.target.__dict__
        self._shared_values = {name: state[name] for name in self.shared if name in state}
        self._snapshot = copy.deepcopy({k: v for k, v in state.items() if k not in self.shared})
        return self.target

    def __exit__(self, exc_type, exc_val, exc_tb):
        if exc_type is None:
            self.committed = True
            return False
        self._restore()
        self.rolled_back = True
        return False

    def _restore(self):
        state = self.target.__dict__
        state.clear()
        state.update(self._snapshot)
        state.update(self._shared_values)


class CourierAcceptance(EditTransaction):
    """Прийняття замовлення кур'єром: за помилки кур'єр звільняється, а замовлення повертається у вихідний стан."""

    def __init__(self, delivery: Delivery, courier: Courier):
        super().__init__(delivery, shared=("courier",))
        self.courier = courier

    def __enter__(self) -> Delivery:
        if self.courier.is_busy:
            raise CourierBusyError(f"Кур'єр {self.courier.name} наразі зайнятий!")
        if self.target.order.status != OrderStatus.CREATED:
            raise InvalidStatusTransitionError("Прийняти можна лише нове замовлення!")
        super().__enter__()
        self.courier.is_busy = True
        self.target.courier = self.courier
        self.target.accepted_at = datetime.now()
        self.target.order.change_status(OrderStatus.ACCEPTED, f"Прийняв кур'єр {self.courier.name}")
        return self.target

    def _restore(self):
        super()._restore()
        self.courier.is_busy = False
