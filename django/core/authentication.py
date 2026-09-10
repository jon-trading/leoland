from rest_framework.authentication import BaseAuthentication


class CloudflareDjangoUserAuthentication(BaseAuthentication):
    """
    DRF adapter for the Django user established by CloudflareAccessMiddleware.

    This class does not trust or parse headers itself.  The outer middleware
    has already validated the Cloudflare Access JWT before request.user can
    become authenticated.
    """

    def authenticate(self, request):
        user = getattr(request._request, "user", None)
        if user is not None and user.is_authenticated:
            return user, None
        return None
