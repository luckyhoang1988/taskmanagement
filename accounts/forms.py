from django import forms

from .models import User


class ProfileForm(forms.ModelForm):
    """Cho phép user tự cập nhật thông tin cá nhân (không đổi role)."""

    class Meta:
        model = User
        fields = ('first_name', 'last_name', 'email', 'department', 'position', 'phone')
        widgets = {
            'first_name': forms.TextInput(attrs={'class': 'form-control'}),
            'last_name': forms.TextInput(attrs={'class': 'form-control'}),
            'email': forms.EmailInput(attrs={'class': 'form-control'}),
            'department': forms.TextInput(attrs={'class': 'form-control'}),
            'position': forms.TextInput(attrs={'class': 'form-control'}),
            'phone': forms.TextInput(attrs={'class': 'form-control'}),
        }
