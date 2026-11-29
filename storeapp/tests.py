import json
from django.contrib.auth import get_user_model
from django.test import TestCase

from api.services import OrderService
from api.payments.factory import PaymentFactory
from api.discounts.factory import DiscountFactory
from .models import Cart, Cartitems, Product


class InventoryTests(TestCase):
    def setUp(self):
        self.product = Product.objects.create(
            name='Inventory test product',
            slug='inventory-test-product',
            image='img/inventory-test-product.png',
            old_price=10,
            inventory=2,
        )
        self.session_id = 'inventory-test-session'
        session = self.client.session
        session['nonuser'] = self.session_id
        session.save()
        self.assertEqual(self.client.session.get('nonuser'), self.session_id)

    def post_json(self, path, payload):
        return self.client.post(
            path,
            data=json.dumps(payload),
            content_type='application/json',
        )

    def test_cannot_add_more_than_available_stock(self):
        Cart.objects.create(session_id=self.session_id)
        payload = {'p_id': str(self.product.pk), 'action': 'add'}

        first_response = self.post_json('/updatecart', payload)
        second_response = self.post_json('/updatecart', payload)
        third_response = self.post_json('/updatecart', payload)

        self.assertEqual(first_response.status_code, 200, first_response.content)
        self.assertEqual(second_response.status_code, 200)
        self.assertEqual(third_response.status_code, 409)
        self.assertEqual(Cartitems.objects.get(product=self.product).quantity, 2)

    def test_cart_quantity_cannot_exceed_available_stock(self):
        cart = Cart.objects.create(session_id=self.session_id)
        cartitem = Cartitems.objects.create(cart=cart, product=self.product, quantity=1)

        response = self.post_json('/updatequantity', {
            'id': str(self.product.pk),
            'qty': 3,
        })

        self.assertEqual(response.status_code, 409, response.content)
        cartitem.refresh_from_db()
        self.assertEqual(cartitem.quantity, 1)

    def test_product_page_shows_stock_and_disables_add_when_sold_out(self):
        Cart.objects.create(session_id=self.session_id)
        self.product.inventory = 0
        self.product.save(update_fields=['inventory'])

        response = self.client.get('/product/inventory-test-product')

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Out of stock')
        self.assertContains(response, 'id="addToCart"')
        self.assertContains(response, 'disabled')

    def test_checkout_hides_payment_when_cart_exceeds_stock(self):
        user = get_user_model().objects.create_user(
            email='inventory-checkout@example.com',
            password='TestPassword123!',
        )
        cart = Cart.objects.create(session_id=self.session_id)
        Cartitems.objects.create(cart=cart, product=self.product, quantity=3)
        self.client.force_login(user)

        response = self.client.get('/checkout')

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Update your cart before paying.')
        self.assertNotContains(response, 'paypal.com/sdk/js')

    def test_confirmed_payment_decrements_stock(self):
        user = get_user_model().objects.create_user(
            email='inventory-test@example.com',
            password='TestPassword123!',
        )
        cart = Cart.objects.create(session_id=self.session_id)
        Cartitems.objects.create(cart=cart, product=self.product, quantity=2)
        self.client.force_login(user)

        response = self.post_json('/payment', {'total': '20.00'})

        self.assertEqual(response.status_code, 200, response.content)
        self.product.refresh_from_db()
        cart.refresh_from_db()
        self.assertEqual(self.product.inventory, 0)
        self.assertTrue(cart.completed)

    def test_payment_fails_without_enough_stock(self):
        user = get_user_model().objects.create_user(
            email='inventory-out-of-stock@example.com',
            password='TestPassword123!',
        )
        cart = Cart.objects.create(session_id=self.session_id)
        Cartitems.objects.create(cart=cart, product=self.product, quantity=3)
        self.client.force_login(user)

        response = self.post_json('/payment', {'total': '30.00'})

        self.assertEqual(response.status_code, 409, response.content)
        self.product.refresh_from_db()
        cart.refresh_from_db()
        self.assertEqual(self.product.inventory, 2)
        self.assertFalse(cart.completed)


class DiscountTests(TestCase):
    def setUp(self):
        self.product = Product.objects.create(name="Test Headphones", old_price=200.0, inventory=10)
        self.cart = Cart.objects.create(session_id="discount_test_session", completed=False)
        Cartitems.objects.create(cart=self.cart, product=self.product, quantity=1)

    def _run_checkout(self, payment_method: str, promo_code: str):
        payment_strategy = PaymentFactory.get_strategy(payment_method)
        discount_strategy = DiscountFactory.get_discount_strategy(promo_code)
        service = OrderService(
            payment_strategy=payment_strategy,
            discount_strategy=discount_strategy,
        )
        return service.complete_order(self.cart)

    def test_percentage_discount_coupon(self):
        result = self._run_checkout("cod", "SAVE10")
        self.assertEqual(result["original_total"], 200.0)
        self.assertEqual(result["final_total"], 180.0)

    def test_fixed_amount_discount_coupon(self):
        result = self._run_checkout("card", "WELCOME50")
        self.assertEqual(result["final_total"], 150.0)

    def test_no_promo_code_keeps_original_price(self):
        result = self._run_checkout("wallet", "")
        self.assertEqual(result["final_total"], 200.0)

    def test_invalid_promo_code_raises_error(self):
        with self.assertRaises(ValueError):
            self._run_checkout("cod", "INVALID99")
