from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase

from storeapp.models import Cart, Cartitems, Order, Product
from api.payments.strategies import PaymentStrategy
from api.services import OrderService
from django.test import TestCase



class FakePaymentSuccess(PaymentStrategy):
    def pay(self, amount: float, order) -> dict:
        return {"success": True, "method": "Fake", "message": "Test OK"}


class CreateOrderTests(APITestCase):
    def setUp(self):
        user_model = get_user_model()
        self.user = user_model.objects.create_user(
            email='buyer@example.com',
            password='test-password',
        )
        self.product = Product.objects.create(name='Test product', old_price=12.5)
        self.cart = Cart.objects.create(
            owner=self.user.customer,
            session_id='test-session',
        )
        Cartitems.objects.create(cart=self.cart, product=self.product, quantity=2)
        self.client.force_authenticate(user=self.user)

    def test_dependency_injection_with_fake_payment(self):
        service = OrderService(payment_strategy=FakePaymentSuccess())
        result = service.complete_order(self.cart)

        self.cart.refresh_from_db()
        self.assertTrue(result["success"])
        self.assertEqual(result["method"], "Fake")
        self.assertTrue(self.cart.completed)

    def test_create_order_transfers_cart_items_and_completes_cart(self):
        response = self.client.post(
            '/api/orders/',
            {'cart_id': str(self.cart.cart_id)},
            format='json',
        )

        self.assertEqual(response.status_code, 201)
        order = Order.objects.get()
        self.assertEqual(order.owner, self.user)
        self.assertEqual(order.items.count(), 1)
        self.assertEqual(order.items.get().product, self.product)
        self.assertEqual(order.items.get().quantity, 2)
        self.cart.refresh_from_db()
        self.assertTrue(self.cart.completed)
        self.assertEqual(response.data['items'][0]['quantity'], 2)

class InventoryTests(TestCase):
    def setUp(self):
        self.session_id = "test_inventory_session_123"

        other_user = get_user_model().objects.create_user(
            email='other@example.com',
            password='test-password',
        )
        other_cart = Cart.objects.create(
            owner=other_user.customer,
            session_id='other-session',
        )
        Cartitems.objects.create(
            cart=other_cart,
            product=self.product,
            quantity=1,
        )

        response = self.client.post(
            '/api/orders/',
            {'cart_id': str(other_cart.cart_id)},
            format='json',
        )

        self.assertEqual(response.status_code, 400)
        self.assertFalse(Order.objects.exists())
