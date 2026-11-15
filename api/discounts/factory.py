from api.discounts.strategies import (
    NoDiscount,
    PercentageDiscount,
    FixedAmountDiscount,
    DiscountStrategy
)

class DiscountFactory:
    @staticmethod
    def get_discount_strategy(promo_code: str) -> DiscountStrategy:
        if not promo_code or not promo_code.strip():
            return NoDiscount()

        code = promo_code.strip().upper()
        
        coupons = {
            "SAVE10": PercentageDiscount(10),    # خصم 10%
            "SAVE20": PercentageDiscount(20),    # خصم 20%
            "WELCOME50": FixedAmountDiscount(50) # خصم 50 دولار/جنيه ثابت
        }

        strategy = coupons.get(code)
        if not strategy:
            raise ValueError("كود الخصم المدخل غير صحيح أو منتهي الصلاحية.")
            
        return strategy