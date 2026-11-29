from unittest.mock import MagicMock
from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APITestCase

from storeapp.models import Cart, Cartitems, Order, Product
from api.payments.strategies import PaymentStrategy
from api.services import OrderService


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
        self.product = Product.objects.create(name='Test product', old_price=12.5, inventory=10)
        self.cart = Cart.objects.create(
            owner=self.user,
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


class InventoryTests(APITestCase):
    def setUp(self):
        self.product = Product.objects.create(name='Out of stock product', old_price=20.0, inventory=0)

    def test_order_fails_when_product_out_of_stock(self):
        other_user = get_user_model().objects.create_user(
            email='other@example.com',
            password='test-password',
        )
        self.client.force_authenticate(user=other_user)
        other_cart = Cart.objects.create(
            owner=other_user,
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


class OrderServiceUnitTests(TestCase):
    def setUp(self):
        self.mock_payment_strategy = MagicMock()
        self.mock_discount_strategy = MagicMock()
        self.mock_order_repository = MagicMock()

        self.order_service = OrderService(
            payment_strategy=self.mock_payment_strategy,
            discount_strategy=self.mock_discount_strategy,
            order_repository=self.mock_order_repository
        )

        self.mock_cart = MagicMock()
        self.mock_cart.cart_total = 200.0

        self.mock_product = MagicMock()
        self.mock_product.name = "Wireless Mouse"
        self.mock_product.inventory = 10

        self.mock_item = MagicMock()
        self.mock_item.product = self.mock_product
        self.mock_item.quantity = 2

    def test_complete_order_success(self):
        self.mock_order_repository.get_cart_items_locked.return_value = [self.mock_item]
        self.mock_discount_strategy.apply_discount.return_value = 180.0
        self.mock_payment_strategy.pay.return_value = {
            "success": True,
            "message": "Payment successful"
        }

        result = self.order_service.complete_order(self.mock_cart)

        self.assertTrue(result["success"])
        self.assertEqual(result["original_total"], 200.0)
        self.assertEqual(result["final_total"], 180.0)
        self.mock_order_repository.deduct_product_inventory.assert_called_once_with(self.mock_product, 2)
        self.mock_order_repository.mark_cart_completed.assert_called_once_with(self.mock_cart)

    def test_complete_order_insufficient_inventory_raises_error(self):
        self.mock_item.quantity = 15
        self.mock_order_repository.get_cart_items_locked.return_value = [self.mock_item]

        with self.assertRaises(ValueError):
            self.order_service.complete_order(self.mock_cart)

        self.mock_payment_strategy.pay.assert_not_called()
        self.mock_order_repository.deduct_product_inventory.assert_not_called()

    def test_complete_order_empty_cart_raises_error(self):
        self.mock_order_repository.get_cart_items_locked.return_value = []

        with self.assertRaises(ValueError):
            self.order_service.complete_order(self.mock_cart)

        self.mock_payment_strategy.pay.assert_not_called()
