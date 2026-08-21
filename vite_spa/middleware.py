"""
Dev-only auto-login middleware.

In ``VITESPA_DEV_MODE`` (a development-only settings profile) this middleware
auto-logs every anonymous request in as the local developer, avoiding the
need to scatter ``get_spa_auth_user()`` calls through individual view
functions.

Why middleware instead of per-view calls?
- It runs for every request automatically — streaming, sessions, admin, etc.
- A single code path means a single place to audit / fix.
- Non-dev environments should never set ``VITESPA_DEV_MODE`` (it must be
  hard-coded False in the base settings and only overridable in a dev-only
  settings module).
"""

import logging
from asyncio import iscoroutinefunction

from asgiref.sync import markcoroutinefunction, sync_to_async
from django.conf import settings

from .auth import _login_as_dev_user

LOG = logging.getLogger(__name__)


class DevAutoLoginMiddleware:
    """Auto-login the local developer on every anonymous request.

    Only active when ``settings.VITESPA_DEV_MODE`` is True. In all other
    environments the check short-circuits immediately and the middleware is
    a pure pass-through.

    Must be placed *after* ``AuthenticationMiddleware`` (and after any other
    request-authentication middleware, e.g. token auth) in the MIDDLEWARE
    list so that:
    - sessions already recognised by Django are not re-logged-in unnecessarily;
    - requests already authenticated by another mechanism are not accidentally
      upgraded to a dev session on top of it.
    """

    async_capable = True
    sync_capable = True

    def __init__(self, get_response):
        self.get_response = get_response
        if iscoroutinefunction(get_response):
            markcoroutinefunction(self)

    def __call__(self, request):
        if iscoroutinefunction(self.get_response):
            return self._acall(request)
        return self._scall(request)

    def _scall(self, request):
        if settings.VITESPA_DEV_MODE and request.user.is_anonymous:
            _login_as_dev_user(request)
        return self.get_response(request)

    async def _acall(self, request):
        if settings.VITESPA_DEV_MODE and request.user.is_anonymous:
            await sync_to_async(_login_as_dev_user)(request)
        return await self.get_response(request)
