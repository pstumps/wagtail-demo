from wagtail.snippets.models import register_snippet
from wagtail.snippets.views.snippets import SnippetViewSet

from .models import UserBiography


class UserBiographyViewSet(SnippetViewSet):
    model = UserBiography
    icon = "user"
    menu_label = "User biographies"
    menu_name = "user-biographies"
    add_to_admin_menu = True
    list_display = ["user", "moderation_status_label", "live"]


register_snippet(UserBiographyViewSet)
