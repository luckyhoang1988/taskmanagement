from django import forms
from django.contrib.auth.forms import PasswordChangeForm
from django.contrib.auth.models import Permission
from django.contrib.auth.password_validation import validate_password
from django.db.models import Q

from .models import User
from .permissions import CAPABILITIES


class ChangePasswordForm(PasswordChangeForm):
    """User tự đổi mật khẩu (bắt nhập mật khẩu cũ + chạy validator của Django)."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs['class'] = 'form-control'


def capability_permission_queryset():
    """Queryset gồm đúng các Permission là capability của ITTMS."""
    q = Q()
    for app_label, _model, codename, _name in CAPABILITIES:
        q |= Q(content_type__app_label=app_label, codename=codename)
    return Permission.objects.filter(q).select_related('content_type')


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


class _UserAdminFormBase(forms.ModelForm):
    """Cơ sở dùng chung cho form tạo/sửa user của trang quản trị.

    Phơi bày checkbox "quyền chi tiết" (capability) gắn vào user_permissions; chỉ
    quản lý đúng tập capability, không đụng các permission khác.
    """

    capabilities = forms.ModelMultipleChoiceField(
        queryset=Permission.objects.none(),
        required=False,
        widget=forms.CheckboxSelectMultiple,
        label='Quyền chi tiết',
        help_text='Cấp thêm quyền cho từng người. Vai trò "Quản lý" mặc định đã có toàn bộ quyền.',
    )

    class Meta:
        model = User
        fields = ('username', 'first_name', 'last_name', 'email', 'role',
                  'department', 'position', 'phone')
        widgets = {
            'username': forms.TextInput(attrs={'class': 'form-control'}),
            'first_name': forms.TextInput(attrs={'class': 'form-control'}),
            'last_name': forms.TextInput(attrs={'class': 'form-control'}),
            'email': forms.EmailInput(attrs={'class': 'form-control'}),
            'role': forms.Select(attrs={'class': 'form-select'}),
            'department': forms.TextInput(attrs={'class': 'form-control'}),
            'position': forms.TextInput(attrs={'class': 'form-control'}),
            'phone': forms.TextInput(attrs={'class': 'form-control'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        cap_qs = capability_permission_queryset()
        self.fields['capabilities'].queryset = cap_qs
        if self.instance.pk:
            self.fields['capabilities'].initial = self.instance.user_permissions.filter(
                pk__in=cap_qs.values('pk')
            )

    def _save_capabilities(self, user):
        """Đồng bộ user_permissions với checkbox đã chọn (chỉ trong phạm vi capability)."""
        cap_qs = self.fields['capabilities'].queryset
        user.user_permissions.remove(*cap_qs)
        selected = self.cleaned_data.get('capabilities')
        if selected:
            user.user_permissions.add(*selected)


class UserCreateForm(_UserAdminFormBase):
    """Tạo user mới + đặt mật khẩu + cấp quyền."""

    password1 = forms.CharField(
        label='Mật khẩu', widget=forms.PasswordInput(attrs={'class': 'form-control'})
    )
    password2 = forms.CharField(
        label='Nhập lại mật khẩu', widget=forms.PasswordInput(attrs={'class': 'form-control'})
    )

    def clean_password2(self):
        p1 = self.cleaned_data.get('password1')
        p2 = self.cleaned_data.get('password2')
        if p1 and p2 and p1 != p2:
            raise forms.ValidationError('Mật khẩu nhập lại không khớp.')
        validate_password(p2, self.instance)
        return p2

    def save(self, commit=True):
        user = super().save(commit=False)
        user.set_password(self.cleaned_data['password1'])
        if commit:
            user.save()
            self._save_capabilities(user)
        return user


class UserEditForm(_UserAdminFormBase):
    """Sửa thông tin, vai trò, trạng thái và quyền của user (không đổi mật khẩu)."""

    class Meta(_UserAdminFormBase.Meta):
        fields = _UserAdminFormBase.Meta.fields + ('is_active',)
        widgets = {
            **_UserAdminFormBase.Meta.widgets,
            'is_active': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }

    def save(self, commit=True):
        user = super().save(commit=commit)
        if commit:
            self._save_capabilities(user)
        return user


class SetPasswordAdminForm(forms.Form):
    """Đặt lại mật khẩu cho một user khác (dùng cho trang quản trị)."""

    password1 = forms.CharField(
        label='Mật khẩu mới', widget=forms.PasswordInput(attrs={'class': 'form-control'})
    )
    password2 = forms.CharField(
        label='Nhập lại mật khẩu', widget=forms.PasswordInput(attrs={'class': 'form-control'})
    )

    def __init__(self, *args, target_user=None, **kwargs):
        self.target_user = target_user
        super().__init__(*args, **kwargs)

    def clean_password2(self):
        p1 = self.cleaned_data.get('password1')
        p2 = self.cleaned_data.get('password2')
        if p1 and p2 and p1 != p2:
            raise forms.ValidationError('Mật khẩu nhập lại không khớp.')
        validate_password(p2, self.target_user)
        return p2

    def save(self):
        self.target_user.set_password(self.cleaned_data['password1'])
        self.target_user.save(update_fields=['password'])
        return self.target_user
