from abc import ABC, abstractmethod

class DiscountStrategy(ABC):
    @abstractmethod
    def apply_discount(self, total_amount: float) -> float:
        pass

class NoDiscount(DiscountStrategy):
    def apply_discount(self, total_amount: float) -> float:
        return total_amount

class PercentageDiscount(DiscountStrategy):
    def __init__(self, percentage: float):
        self.percentage = percentage

    def apply_discount(self, total_amount: float) -> float:
        discount_value = total_amount * (self.percentage / 100)
        return max(0.0, round(total_amount - discount_value, 2))

class FixedAmountDiscount(DiscountStrategy):
    def __init__(self, discount_amount: float):
        self.discount_amount = discount_amount

    def apply_discount(self, total_amount: float) -> float:
        return max(0.0, round(total_amount - self.discount_amount, 2))
