from pathlib import Path

from django.conf import settings
from django.http import FileResponse, Http404, JsonResponse
from django.views.decorators.cache import never_cache


def health(request):
    """Liveness probe used by the desktop launcher and hosting platforms."""
    return JsonResponse({"status": "ok"})


@never_cache
def spa(request, path=""):
    """Serve the React app's index.html for client-side routes (only when FRONTEND_DIST is configured)."""
    if not settings.FRONTEND_DIST:
        raise Http404
    index = Path(settings.FRONTEND_DIST) / "index.html"
    if not index.is_file():
        raise Http404
    return FileResponse(open(index, "rb"), content_type="text/html")
