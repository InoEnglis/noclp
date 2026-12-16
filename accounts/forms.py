from django import forms
from django.core.files.uploadedfile import UploadedFile

from .models import User

MAX_AVATAR_BYTES = 2 * 1024 * 1024  # 2 MB


class ProfileForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ["avatar", "bio"]
        widgets = {"bio": forms.Textarea(attrs={"rows": 3})}

    def clean_avatar(self):
        f = self.cleaned_data.get("avatar")
        # Only check size on a fresh upload, not on the stored file or a "clear"
        if isinstance(f, UploadedFile) and f.size > MAX_AVATAR_BYTES:
            raise forms.ValidationError("Image must be 2 MB or smaller.")
        return f