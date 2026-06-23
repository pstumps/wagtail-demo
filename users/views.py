from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render

from .forms import UserBiographyForm
from .models import UserBiography


@login_required
def edit_biography(request):
    """Let the logged-in user create or update their biography.

    New/edited content is saved as a revision and submitted to the moderation
    workflow. Clean content is published automatically; flagged content stays
    unpublished until a moderator approves it.
    """
    try:
        biography = UserBiography.objects.get(user=request.user)
    except UserBiography.DoesNotExist:
        biography = None

    if request.method == "POST":
        form = UserBiographyForm(request.POST, instance=biography)
        if form.is_valid():
            biography = form.save(commit=False)
            biography.user = request.user

            if biography.pk is None:
                # Persist a brand-new bio as an unpublished draft so it is not
                # visible until moderation completes.
                biography.live = False
                biography.save()

            # Store the submitted content as a revision without overwriting the
            # currently published bio (if any).
            revision = biography.save_revision()

            workflow = biography.get_workflow()
            if workflow is None:
                # No moderation workflow assigned: publish straight away. This
                # is an app-controlled publish of the user's own bio, so it is
                # not gated on the user holding Wagtail publish permission.
                revision.publish(user=request.user, skip_permission_checks=True)
                messages.success(request, "Your biography has been published.")
            elif biography.workflow_in_progress:
                messages.info(
                    request,
                    "Your changes were saved. A previous submission is still "
                    "awaiting review.",
                )
            else:
                workflow.start(biography, request.user)
                messages.success(
                    request, "Your biography was submitted for moderation."
                )

            return redirect("users:edit_biography")
    else:
        form = UserBiographyForm(instance=biography)

    return render(
        request,
        "users/biography_form.html",
        {"form": form, "biography": biography},
    )

