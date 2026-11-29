from storeapp.models import Product, Category, Cart, Cartitems, SavedItem

class OrderRepository:
    def get_cart_items_locked(self, cart):
        return cart.items.select_related('product').select_for_update().all()

    def deduct_product_inventory(self, product, quantity: int):
        product.inventory -= quantity
        product.save(update_fields=['inventory'])

    def mark_cart_completed(self, cart):
        cart.completed = True
        cart.save(update_fields=['completed'])


class ProductRepository:
    def get_all_products(self):
        return Product.objects.all()

    def get_top_deals(self):
        return Product.objects.filter(discount=True)

    def get_all_categories(self):
        return Category.objects.all()

    def get_category_by_slug(self, slug: str):
        return Category.objects.get(slug=slug)

    def get_products_by_category(self, category):
        return Product.objects.filter(category=category)

    def get_product_by_slug(self, slug: str):
        return Product.objects.get(slug=slug)

    def get_similar_products(self, product):
        return Product.objects.filter(category=product.category).exclude(slug=product.slug)

    def get_products_by_slugs(self, slugs: list):
        return Product.objects.filter(slug__in=slugs)


class CartRepository:
    def get_active_cart_by_session(self, session_id: str):
        return Cart.objects.get(session_id=session_id, completed=False)

    def get_saved_item(self, product):
        return SavedItem.objects.filter(product=product).first()

