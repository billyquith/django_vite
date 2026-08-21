""" Django app configuration for the Vite SPA app. """

from django.apps import AppConfig
from . import spa


class ViteSpaConfig(AppConfig):
    default_auto_field = 'django.db.models.AutoField'
    name = 'vite_spa'

    def ready(self):
        spa.ViteSpa.instance().assets.load_manifest()
