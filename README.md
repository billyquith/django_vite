# django-vite-spa

Vite SPA
========

The purpose of this app is to help work with a Vite React SPA in Django.
Django has HTML template functionality but there are many advantages to
writing web front ends in dynamic fashion with something like React. This
app is intended to help them play nicely together, with Vite being used as
the build and packaging tool.

## Installation

```
pip install git+https://github.com/<your-org>/django_vite.git
```

Then add `vite_spa` to `INSTALLED_APPS`:

```python
INSTALLED_APPS = [
    ...
    'vite_spa',
]
```

Include its URLs (typically as a catch-all, last in your root `urlconf`, so
client-side routes fall through to the SPA):

```python
urlpatterns = [
    ...
    path('', include('vite_spa.urls')),
]
```

## Settings

| Setting                     | Default                        | Description |
|------------------------------|---------------------------------|--------------|
| `VITESPA_DEV_MODE`           | `False`                         | Enable development mode (see below). Must be hard-coded `False` outside of a dev-only settings module. |
| `VITESPA_SPA_ROOT`           | `<BASE_DIR>/frontend`           | Path to the Vite SPA implementation root directory. |
| `VITESPA_MANIFEST_PATH`      | `manifest.json`                 | Path to the built Vite manifest file (production only). |
| `VITESPA_VITE_URL`           | `http://localhost:5173/`        | URL of the Vite dev server. |
| `VITESPA_DEV_EMAIL_DOMAIN`   | `example.com`                   | Email domain used to build the dev-mode auto-login user (`{username}@{domain}`). |

## Functionality

### Developer mode support

In "dev mode" you run a local developer Django server (`python manage.py
runserver`), and (in a different shell) a Vite dev server (`cd frontend; npm
run dev`). Both support hot reloading, so any Python server or frontend
changes are instantly applied when you save the file.

This creates a problem though as the two servers are running in two
different shells, with different endpoints (they are both at `localhost` but
with different ports, e.g. 8000 and 5173). To avoid authentication issues
we have a fake authentication process for *dev only* that automatically
logs you in as the person logged into the server shell (i.e. `echo $USER`).
This removes the authentication problem from developer sessions and lets
you get on with development.

See `ViteSpaDevAuthenticationBackend` in `auth.py`, and
`DevAutoLoginMiddleware` in `middleware.py`.

To enable it, in your **dev-only** settings module:

```python
VITESPA_DEV_MODE = True

AUTHENTICATION_BACKENDS = [
    'vite_spa.auth.ViteSpaDevAuthenticationBackend',
    'django.contrib.auth.backends.ModelBackend',
]

MIDDLEWARE = [
    ...
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    # any other request-authentication middleware (e.g. token auth) goes here
    'vite_spa.middleware.DevAutoLoginMiddleware',
    ...
]
```

`ViteSpaDevAuthenticationBackend` must be listed in `AUTHENTICATION_BACKENDS`
whenever `VITESPA_DEV_MODE` is on — the dev session stores the backend's
dotted path, and Django re-resolves it on every subsequent request. If it's
missing from the list, Django can't load the user on the next request and
silently drops the session back to anonymous.

### Login

This app does not ship an authentication/login system of its own — that's
left to the host project. When the current user is not authenticated,
`templates/vite_spa/index.html` renders a `{% block login %}` containing a
plain link to `settings.LOGIN_URL`. Override this block in a project-level
template (or override the whole template) to plug in your own login UI
(SSO button, form, etc).

### Loading the compiled Vite scripts

The output from a Vite build is put in `frontend/dist/`. This contains a
manifest which lists all of the files created and their dependencies.
Vite contains a template, which calls a Django template macro:
`vite_asset 'src/main.tsx'`. This parses the manifest and makes a list of
all the files (JavaScript and CSS) needed to load the compiled Vite files.
I.e. this is our complete SPA.

### Hot reloading in development

Vite supports hot reloading of TypeScript (`.ts`), React (`.tsx`), and CSS
files. Use the macro `vite_dev_client` to add this functionality.

## License

Apache-2.0, see [LICENSE](LICENSE).
