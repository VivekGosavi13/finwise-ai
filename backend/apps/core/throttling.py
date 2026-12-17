from django.conf import settings
from rest_framework.throttling import SimpleRateThrottle


class _ScopedThrottle(SimpleRateThrottle):
    """Reads its rate from settings.THROTTLE_RATES at call time so tests can override it."""

    def get_rate(self):
        return settings.THROTTLE_RATES[self.scope]

    def get_cache_key(self, request, view):
        user = getattr(request, "user", None)
        ident = user.pk if user is not None and user.is_authenticated else self.get_ident(request)
        return self.cache_format % {"scope": self.scope, "ident": ident}


class AuthThrottle(_ScopedThrottle):
    scope = "auth"


class AIThrottle(_ScopedThrottle):
    scope = "ai"


class HeavyThrottle(_ScopedThrottle):
    scope = "heavy"
