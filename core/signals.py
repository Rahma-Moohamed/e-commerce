from django.db.models.signals import post_save
from django.dispatch import receiver
from storeapp.models import Cart, Product

@receiver(post_save, sender=Cart)
def order_completed_notification(sender, instance, created, **kwargs):
    if not created and instance.completed:
        # customer_name = instance.owner.user.username if instance.owner else "Guest"
        customer_name = (
    getattr(instance.owner, "username", None)
    or getattr(instance.owner, "email", None)
    or "Guest"
) if instance.owner else "Guest"

        print(f" [OBSERVER SIGNAL]: Order #{instance.cart_id} for {customer_name} is COMPLETED!")

@receiver(post_save, sender=Product)
def low_inventory_alert(sender, instance, **kwargs):
    if instance.inventory <= 2:
        print(f"⚠️ [LOW STOCK ALERT]: Product '{instance.name}' has only {instance.inventory} items left!")
