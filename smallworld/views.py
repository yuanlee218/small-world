import os

from django.db import DatabaseError, connection
from django.http import JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET


@never_cache
@require_GET
def health(request):
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
    except DatabaseError:
        return JsonResponse(
            {"status": "error", "database": "unavailable"},
            status=503,
        )

    response = {"status": "ok", "database": "ok"}
    commit = os.environ.get("RENDER_GIT_COMMIT")
    if commit:
        response["commit"] = commit
    return JsonResponse(response)
