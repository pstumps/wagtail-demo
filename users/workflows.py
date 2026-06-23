"""Workflow helpers for the users app."""

from wagtail.workflows import publish_workflow_state as default_publish_workflow_state


def publish_workflow_state(workflow_state, user=None):
    """Publish the object a finished workflow is attached to.

    Mirrors Wagtail's default finish action, but for ``UserBiography`` it
    bypasses the per-user publish-permission check. Front-end users submitting
    their own bio are not Wagtail publishers; the AI moderation workflow is the
    authority that decides whether the content may go live. All other models
    (e.g. pages) keep Wagtail's default permission-checked behaviour.
    """
    from .models import UserBiography

    obj = workflow_state.content_object
    if isinstance(obj, UserBiography):
        obj.get_latest_revision().publish(user=user, skip_permission_checks=True)
    else:
        default_publish_workflow_state(workflow_state, user=user)
