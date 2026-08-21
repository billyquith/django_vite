
from django import template
from django.utils.safestring import mark_safe
from vite_spa import spa

register = template.Library()


@register.simple_tag
def vite_dev_client():
    """ Register a Vite client in dev mode. This must go before any asset imports.
    """
    return spa.dev_client_header()


@register.simple_tag
def vite_asset(filename):
    """ Load an asset and its dependencies from the manifest by filename.
    """
    return spa.ViteSpa.instance().assets.get_imports(filename)
