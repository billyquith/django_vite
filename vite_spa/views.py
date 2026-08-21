
import logging
from django.http import FileResponse, HttpResponse
from django.views.static import serve
from django.conf import settings
from .spa import VITE_BASE_URL, SPA_ROOT, VITE_OUTPUT_DIR
from django.shortcuts import render

LOG = logging.getLogger(__name__)


def serve_file(request, filename, **kwargs) -> FileResponse:
    """ Serve a static file if not served by the web server (reverse-proxy) upstream. """
    return serve(request, path=filename, document_root=settings.STATIC_ROOT)


def spa_index(request, path) -> HttpResponse:
    """Serve the SPA index.html file.

    In dev mode, DevAutoLoginMiddleware (vite_spa/middleware.py) has already
    logged in the local developer before this view runs, so request.user is
    always authenticated.  No per-view auth call is needed here.
    """
    LOG.debug(f'path: {path}')
    # We make the path relative to the SPA root and pass the path
    # to the frontend so it can handle routing.
    request.path = "/"
    return render(request, 'vite_spa/index.html', {
        'path': path,
        'login_url': settings.LOGIN_URL,
    })
