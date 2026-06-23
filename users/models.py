from django.contrib.contenttypes.fields import GenericRelation
from django.db import models

from wagtail.admin.panels import FieldPanel, PublishingPanel
from wagtail.fields import RichTextField
from wagtail.models import (
    AbstractGroupApprovalTask,
    DraftStateMixin,
    LockableMixin,
    RevisionMixin,
    WorkflowMixin,
    WorkflowState,
)

from .moderation import moderate_bio


class User(models.Model):
    user = models.OneToOneField('auth.User', on_delete=models.CASCADE)
    display_name = models.CharField(max_length=100, blank=True, null=True)
    moderator = models.BooleanField(default=False)

    def __str__(self):
        return self.display_name or str(self.user)


# Status codes surfaced to end users.
MODERATION_APPROVED = "approved"
MODERATION_PENDING = "pending"
MODERATION_REJECTED = "rejected"
MODERATION_DRAFT = "draft"

MODERATION_STATUS_LABELS = {
    MODERATION_APPROVED: "Approved",
    MODERATION_PENDING: "Pending review",
    MODERATION_REJECTED: "Rejected — changes requested",
    MODERATION_DRAFT: "Draft",
}


class UserBiography(
    WorkflowMixin,
    DraftStateMixin,
    LockableMixin,
    RevisionMixin,
    models.Model,
):
    """A user's biography, moderated via a Wagtail workflow.

    The mixin ordering is required by Wagtail:
    ``WorkflowMixin, DraftStateMixin, LockableMixin, RevisionMixin``.
    """

    user = models.OneToOneField('auth.User', on_delete=models.CASCADE)
    bio = RichTextField(blank=True, null=True)

    # Generic relations required by the revision/workflow mixins so related
    # state is cleaned up with the object and is queryable from those models.
    _revisions = GenericRelation(
        "wagtailcore.Revision",
        related_query_name="user_biography",
    )
    workflow_states = GenericRelation(
        "wagtailcore.WorkflowState",
        content_type_field="base_content_type",
        object_id_field="object_id",
        related_query_name="user_biography",
        for_concrete_model=False,
    )

    panels = [
        FieldPanel("user"),
        FieldPanel("bio"),
        PublishingPanel(),
    ]

    class Meta:
        verbose_name = "user biography"
        verbose_name_plural = "user biographies"

    def __str__(self):
        return f"Biography for {self.user}"

    @property
    def revisions(self):
        return self._revisions

    @property
    def moderation_status(self):
        """Machine-readable moderation status for the current bio."""
        workflow_state = self.current_workflow_state
        if workflow_state:
            if workflow_state.status == WorkflowState.STATUS_NEEDS_CHANGES:
                return MODERATION_REJECTED
            return MODERATION_PENDING
        if self.live:
            return MODERATION_APPROVED
        return MODERATION_DRAFT

    @property
    def moderation_status_label(self):
        """Human-readable status to show users (approved/pending/rejected)."""
        return MODERATION_STATUS_LABELS[self.moderation_status]


class BioModerationTask(AbstractGroupApprovalTask):
    """Workflow task that runs AI moderation on a biography.

    Clean bios are approved automatically (and therefore published immediately
    by the workflow). Flagged bios stay in progress so that a member of the
    assigned group(s) can review and approve or reject them in the Wagtail admin.
    """

    def start(self, workflow_state, user=None):
        task_state = super().start(workflow_state, user=user)

        # Inspect the submitted revision rather than the live object, so we
        # moderate exactly what the user is trying to publish.
        reviewed = task_state.revision.as_object()
        result = moderate_bio(reviewed.bio)

        if result.is_clean:
            task_state.approve(
                user=user,
                update=False,
                comment=f"Approved. {result.summary}",
            )
        else:
            task_state.comment = (
                f"This biography has been flagged. {result.summary}"
            )
            task_state.save(update_fields=["comment"])

        return task_state

    @classmethod
    def get_description(cls):
        return (
            "AI checks the biography. Clean content is approved and published "
            "automatically; flagged content is held for review by the chosen groups."
        )

    class Meta:
        verbose_name = "AI bio moderation task"
        verbose_name_plural = "AI bio moderation tasks"
