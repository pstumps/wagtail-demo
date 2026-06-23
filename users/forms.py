from django import forms

from .models import UserBiography


class UserBiographyForm(forms.ModelForm):
    class Meta:
        model = UserBiography
        fields = ["bio"]
        widgets = {
            "bio": forms.Textarea(
                attrs={"rows": 8, "placeholder": "Tell others about yourself…"}
            ),
        }
