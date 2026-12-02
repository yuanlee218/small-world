from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from .questionnaire import QuestionnaireForm, get_questionnaire_backend


def initial_values(profile):
    initial = {"school": profile.get("school", ""), "class_year": str(profile.get("class_year", "")),
               "known_classmates": "\n".join(profile.get("known_classmates", []))}
    for answer in profile.get("answers", []):
        key = answer["question_key"]
        initial[f"answer_{key}"] = answer["text"]
        initial[f"private_{key}"] = answer["is_private"]
    return initial


@never_cache
@login_required
@require_http_methods(["GET", "POST"])
def questionnaire(request, preview=False):
    if preview and not settings.DEBUG:
        raise Http404
    backend = None if preview else get_questionnaire_backend()
    if not preview and backend is None:
        messages.info(request, "The updated questionnaire will be available soon. You can still edit your current interest below.")
        return redirect("dashboard")
    initial = {} if preview else initial_values(backend.load(request.user))
    form = QuestionnaireForm(request.POST if request.method == "POST" else None,
                             initial=initial, user_email=request.user.email)
    validated = False
    if request.method == "POST" and form.is_valid():
        if preview:
            validated = True
        else:
            try:
                backend.save(request.user, form.payload())
            except ValueError:
                form.add_error(None, "We couldn’t save these changes. Review your answers and try again.")
            else:
                messages.success(request, "Your questionnaire has been saved.")
                return redirect("questionnaire")
    return render(request, "questionnaire.html", {"questionnaire_form": form, "preview": preview,
                  "validated": validated, "rows": form.question_rows()})
