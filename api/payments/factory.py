from .strategies import CashOnDelivery, CardPayment, PaymentStrategy

class PaymentFactory:
    @staticmethod
    def get_strategy(method: str) -> PaymentStrategy:
        strategies = {
            "cod": CashOnDelivery(),
            "card": CardPayment(),
        }
        strategy = strategies.get(method.lower())
        if not strategy:
            raise ValueError("Invalid payment method")
        return strategy
