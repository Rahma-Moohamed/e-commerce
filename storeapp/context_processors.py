from .services import get_or_create_cart


def cart_renderer(request):
    return {
        'cart': get_or_create_cart(request),
    }