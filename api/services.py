from django.db import transaction
from .payments.strategies import PaymentStrategy, CashOnDelivery
from .discounts.strategies import DiscountStrategy, NoDiscount
from .repositories import OrderRepository


class OrderService:
    def __init__(
        self,
        payment_strategy: PaymentStrategy = None,
        discount_strategy: DiscountStrategy = None,
        order_repository: OrderRepository = None
    ):
        self.payment_strategy = payment_strategy or CashOnDelivery()
        self.discount_strategy = discount_strategy or NoDiscount()
        self.order_repository = order_repository or OrderRepository()

    @transaction.atomic
    def complete_order(self, cart) -> dict:
        items = list(self.order_repository.get_cart_items_locked(cart))

        if not items:
            raise ValueError("Your cart is empty.")

        for item in items:
            if item.product.inventory < item.quantity:
                raise ValueError(
                    f"عذراً، الكمية المطلوبة من '{item.product.name}' غير متوفرة حالياً في المخزون."
                )

        original_total = cart.cart_total
        final_total = self.discount_strategy.apply_discount(original_total)

        payment_result = self.payment_strategy.pay(final_total, cart)

        if payment_result["success"]:
            for item in items:
                self.order_repository.deduct_product_inventory(item.product, item.quantity)

            self.order_repository.mark_cart_completed(cart)

        payment_result["original_total"] = original_total
        payment_result["final_total"] = final_total
        return payment_result




