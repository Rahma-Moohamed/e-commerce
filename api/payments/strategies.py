import random
from abc import ABC, abstractmethod

from abc import ABC, abstractmethod

class PaymentStrategy(ABC):
    @abstractmethod
    def pay(self, amount: float, order) -> dict:
        pass

class CashOnDelivery(PaymentStrategy):
    def pay(self, amount: float, order) -> dict:
        return {
            "success": True,
            "method": "COD",
            "message": "Order confirmed for Cash on Delivery"
        }

class CardPayment(PaymentStrategy):
    def pay(self, amount: float, order) -> dict:
        return {
            "success": True,
            "method": "Card",
            "message": "Paid successfully via Card"
        }
class WalletPayment(PaymentStrategy):
    def pay(self, amount: float, order) -> dict:
        return {
            "success": True,
            "method": "Wallet",
            "message": f"تم الدفع بنجاح عبر المحفظة الإلكترونية بمبلغ {amount}."
        }

class FawryPayment(PaymentStrategy):
    def pay(self, amount: float, order) -> dict:
        ref_number = random.randint(10000000, 99999999)
        return {
            "success": True,
            "method": "Fawry",
            "message": f"تم إصدار كود دفع فوري رقم: {ref_number} بقيمة {amount}."
        }
