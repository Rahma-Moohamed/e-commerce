from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


def copy_cart_owners_to_users(apps, schema_editor):
    Cart = apps.get_model('storeapp', 'Cart')
    Customer = apps.get_model('UserProfile', 'Customer')
    database = schema_editor.connection.alias

    customer_users = dict(
        Customer.objects.using(database).values_list('id', 'user_id')
    )
    cart_owners = list(
        Cart.objects.using(database)
        .exclude(owner_id=None)
        .values_list('pk', 'owner_id')
    )
    for cart_id, customer_id in cart_owners:
        user_id = customer_users.get(customer_id)
        if user_id is None:
            raise RuntimeError(
                'Cannot migrate cart owner: customer has no linked user.'
            )
        Cart.objects.using(database).filter(pk=cart_id).update(
            owner_user_id=user_id
        )


def copy_cart_owners_to_customers(apps, schema_editor):
    Cart = apps.get_model('storeapp', 'Cart')
    Customer = apps.get_model('UserProfile', 'Customer')
    database = schema_editor.connection.alias

    user_customers = dict(
        Customer.objects.using(database).values_list('user_id', 'id')
    )
    cart_owners = list(
        Cart.objects.using(database)
        .exclude(owner_user_id=None)
        .values_list('pk', 'owner_user_id')
    )
    for cart_id, user_id in cart_owners:
        customer_id = user_customers.get(user_id)
        if customer_id is None:
            customer = Customer.objects.using(database).create(user_id=user_id)
            customer_id = customer.pk
            user_customers[user_id] = customer_id
        Cart.objects.using(database).filter(pk=cart_id).update(
            owner_id=customer_id
        )


class Migration(migrations.Migration):

    dependencies = [
        ('UserProfile', '0007_remove_customer_username'),
        ('storeapp', '0022_profile_order_orderitem'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AddField(
            model_name='cart',
            name='owner_user',
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.CASCADE,
                related_name='carts',
                to=settings.AUTH_USER_MODEL,
            ),
        ),
        migrations.RunPython(
            copy_cart_owners_to_users,
            copy_cart_owners_to_customers,
        ),
        migrations.RemoveField(
            model_name='cart',
            name='owner',
        ),
        migrations.RenameField(
            model_name='cart',
            old_name='owner_user',
            new_name='owner',
        ),
    ]
