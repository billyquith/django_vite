
import logging
from django.urls import re_path
from . import views
from django.views.generic.base import TemplateView

LOG = logging.getLogger(__name__)


urlpatterns = [
    # Pass all remaining paths to the SPA index page
    re_path(r'^(?P<path>.*)$', views.spa_index, name='index'),
]
