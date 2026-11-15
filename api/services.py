from django.db import transaction
from .payments.strategies import PaymentStrategy, CashOnDelivery
from .discounts.strategies import DiscountStrategy, NoDiscount

class OrderService:
    # @staticmethod

    def __init__(
        self, 
        payment_strategy: PaymentStrategy = None, 
        discount_strategy: DiscountStrategy = None
    ):
        self.payment_strategy = payment_strategy or CashOnDelivery()
        self.discount_strategy = discount_strategy or NoDiscount()

        
    @transaction.atomic
    def complete_order(cart, payment_method: str, promo_code: str = "") -> dict:

        items = cart.items.select_related('product').select_for_update().all()
        
        if not items.exists():
            raise ValueError("Your cart is empty.")

        for item in items:
            if item.product.inventory < item.quantity:
                raise ValueError(f"عذراً، الكمية المطلوبة من '{item.product.name}' غير متوفرة حالياً في المخزون.")

        original_total = cart.cart_total
        discount_strategy = DiscountFactory.get_discount_strategy(promo_code)
        final_total = discount_strategy.apply_discount(original_total)

        payment_strategy = PaymentFactory.get_strategy(payment_method)
        payment_result = payment_strategy.pay(final_total, cart)

        if payment_result["success"]:
            for item in items:
                product = item.product
                product.inventory -= item.quantity
                product.save()

            cart.completed = True
            cart.save()

        payment_result["original_total"] = original_total
        payment_result["final_total"] = final_total
        return payment_result


