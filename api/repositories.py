class OrderRepository:
    def get_cart_items_locked(self, cart):
        return cart.items.select_related('product').select_for_update().all()

    def deduct_product_inventory(self, product, quantity: int):
        product.inventory -= quantity
        product.save(update_fields=['inventory'])

    def mark_cart_completed(self, cart):
        cart.completed = True
        cart.save(update_fields=['completed'])
