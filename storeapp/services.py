import uuid

from .models import Cart


def get_or_create_cart(request):
    session_id = request.session.get('nonuser')
    if not session_id:
        session_id = str(uuid.uuid4())
        request.session['nonuser'] = session_id

    cart, _ = Cart.objects.get_or_create(
        session_id=session_id,
        completed=False,
    )

    if request.user.is_authenticated and cart.owner_id != request.user.pk:
        cart.owner = request.user
        cart.save(update_fields=['owner'])

    return cart
