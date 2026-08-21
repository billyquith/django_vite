
import logging
import os
from django.contrib.auth.backends import ModelBackend
from django.conf import settings
from django.contrib.auth import (
    get_user_model, get_user, authenticate,
    SESSION_KEY, BACKEND_SESSION_KEY, HASH_SESSION_KEY,
)
from django.conf import settings

LOG = logging.getLogger(__name__)


UserModel = get_user_model()

class ViteSpaDevAuthenticationBackend(ModelBackend):
    """ Authenticate a user in development mode. We do this differently so we can
        use the Vite HMR server on a different port to the Django server. It therefore
        has a different domain and session so can't share auth details. So we just
        authenticate against existing users in the database.

        Note: This is only for development mode!!
    """
    def authenticate(self, request, username=None, password=None, **kwargs):
        """ Authenticate a user in development mode. """
        assert settings.VITESPA_DEV_MODE, 'This backend is ONLY for development mode'
        # Never log the password value — even in dev mode logs can be tailed by
        # other devs on shared boxes.  Log presence only.
        LOG.debug(
            'ViteSpaDevAuthenticationBackend.authenticate: username=%s, password=%s',
            username,
            '<set>' if password else '<empty>',
        )

        try:
            user = super().authenticate(request, username=username, password=password, **kwargs)
        except UserModel.DoesNotExist:
            return None

        return user

    def get_user(self, user_id):
        assert settings.VITESPA_DEV_MODE, 'This backend is ONLY for development mode'

        try:
            user = UserModel.objects.get(pk=user_id)
        except UserModel.DoesNotExist:
            return None
        return user if self.user_can_authenticate(user) else None



def _login_as_dev_user(request):
    """ Do everything needed to log in a dev user. """
    assert settings.VITESPA_DEV_MODE, 'This function should only be called in development mode'

    user_name = os.environ.get('USER', 'user_unset')
    email_domain = getattr(settings, 'VITESPA_DEV_EMAIL_DOMAIN', 'example.com')
    user_email = f'{user_name}@{email_domain}'
    dev_password = 'password'

    # Find or create the dev user, matching by email.  Checking by email (not
    # username) means we reuse an existing OIDC user whose username is the
    # OIDC subject identifier rather than the email address.
    user = UserModel.objects.filter(email=user_email).first()
    if user is None:
        user = UserModel.objects.create_user(user_email, user_email, dev_password)
        user.first_name = user_name
        user.last_name = 'Dev'
        user.is_staff = True
        user.is_superuser = True
        user.save()
        LOG.debug(f'Created dev user: {user_name}, {user_email}')
        # Newly-created user has a real password; use authenticate() so Django
        # sets user.backend correctly before we write the session.
        user = authenticate(username=user_email, password=dev_password)

    if user:
        LOG.debug(f'Logging in user: {user_name}, {user_email}')
        # Write auth into the existing session WITHOUT cycling the session key.
        #
        # django.contrib.auth.login() calls session.cycle_key() which creates a
        # new random key and deletes the old one.  When several concurrent
        # fetch() calls (e.g. TanStack Query on mount) all see an anonymous
        # session, each one would rotate the key, leaving the browser holding
        # the key from whichever response arrived last while all others become
        # invalid — producing a 401 on the very next request.
        #
        # In dev mode, session-fixation is not a concern, so we set the three
        # session variables directly.  All concurrent requests write the same
        # values into the same session key → idempotent, no conflict.
        if not hasattr(user, 'backend'):
            # Existing user retrieved directly from DB (e.g. an SSO user whose
            # password is unusable).  Tag the backend manually so Django accepts
            # the session — password auth is not required in dev mode.
            user.backend = 'vite_spa.auth.ViteSpaDevAuthenticationBackend'
        request.session[SESSION_KEY] = user._meta.pk.value_to_string(user)
        request.session[BACKEND_SESSION_KEY] = user.backend
        request.session[HASH_SESSION_KEY] = user.get_session_auth_hash()
        request.session.modified = True
        request.user = user
    else:
        LOG.error(f'Failed to authenticate user: {user_name}, {user_email}')

    return user


def get_spa_auth_user(request):
    """ Get the authenticated user from the request.

        Note this has a special case for development mode where it creates a user
        if one doesn't exist. This is to allow the Vite HMR server to work with
        the Django server when they are running on different ports and domains.

        This will return the current user if authenticated, or AnonymousUser if not
        authenticated, except in development mode where it creates a dev user.
    """

    user = get_user(request)

    LOG.debug(f'get_spa_auth_user: user={user}, is_anonymous={user.is_anonymous}')

    # We don't want to use the AnonymousUser, so we check if the user is authenticated
    if settings.VITESPA_DEV_MODE:
        if user is None or user.is_anonymous:
            # In dev mode we'll create a dev user based on who is logged into the dev machine.
            # We do this automatically here to avoid manual steps in setting up the dev environment.
            user = _login_as_dev_user(request)

    return user
