from django import forms
from django.contrib.auth import get_user_model

from .models import NotificationPreference, Project, Task, TaskComment

User = get_user_model()


class TaskForm(forms.ModelForm):
    """Form Manager dùng để tạo / chỉnh sửa công việc."""

    class Meta:
        model = Task
        fields = (
            'title', 'description', 'assigned_to', 'project', 'priority',
            'deadline', 'estimated_hours', 'depends_on', 'recurrence', 'recurrence_until',
        )
        widgets = {
            'title': forms.TextInput(attrs={'class': 'form-control'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 4}),
            'assigned_to': forms.Select(attrs={'class': 'form-select'}),
            'project': forms.Select(attrs={'class': 'form-select'}),
            'priority': forms.Select(attrs={'class': 'form-select'}),
            'deadline': forms.DateTimeInput(
                attrs={'class': 'form-control', 'type': 'datetime-local'},
                format='%Y-%m-%dT%H:%M',
            ),
            'estimated_hours': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.5', 'min': 0}),
            'depends_on': forms.SelectMultiple(attrs={'class': 'form-select', 'size': 4}),
            'recurrence': forms.Select(attrs={'class': 'form-select'}),
            'recurrence_until': forms.DateInput(
                attrs={'class': 'form-control', 'type': 'date'}, format='%Y-%m-%d'
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Chỉ cho phép giao việc cho nhân viên đang hoạt động
        self.fields['assigned_to'].queryset = User.objects.filter(is_active=True).order_by(
            'first_name', 'username'
        )
        self.fields['project'].queryset = Project.objects.filter(is_active=True)
        self.fields['project'].required = False
        self.fields['deadline'].input_formats = ['%Y-%m-%dT%H:%M']
        self.fields['recurrence_until'].input_formats = ['%Y-%m-%d']
        self.fields['recurrence_until'].required = False
        # depends_on: loại trừ chính nó để tránh tự phụ thuộc
        dep_qs = Task.objects.all()
        if self.instance and self.instance.pk:
            dep_qs = dep_qs.exclude(pk=self.instance.pk)
        self.fields['depends_on'].queryset = dep_qs.order_by('-created_at')[:200]
        self.fields['depends_on'].required = False


class StatusUpdateForm(forms.ModelForm):
    """Form Employee dùng để cập nhật trạng thái, tiến độ & giờ thực tế task của mình."""

    class Meta:
        model = Task
        fields = ('status', 'progress_percentage', 'actual_hours')
        widgets = {
            'status': forms.Select(attrs={'class': 'form-select'}),
            'progress_percentage': forms.NumberInput(
                attrs={'class': 'form-control', 'min': 0, 'max': 100}
            ),
            'actual_hours': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.5', 'min': 0}),
        }

    def clean_progress_percentage(self):
        value = self.cleaned_data['progress_percentage']
        if value < 0 or value > 100:
            raise forms.ValidationError('Tiến độ phải trong khoảng 0–100%.')
        return value

    def clean(self):
        cleaned = super().clean()
        # Chặn hoàn thành nếu còn task phụ thuộc chưa xong
        if cleaned.get('status') == Task.Status.DONE and self.instance.pk:
            blocking = self.instance.blocking_dependencies()
            if blocking.exists():
                names = ', '.join(t.title for t in blocking[:3])
                raise forms.ValidationError(
                    f'Không thể hoàn thành: còn công việc phụ thuộc chưa xong ({names}).'
                )
        return cleaned


class ProjectForm(forms.ModelForm):
    """Form tạo / sửa dự án (Manager)."""

    class Meta:
        model = Project
        fields = ('name', 'description', 'color', 'is_active')
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'color': forms.TextInput(attrs={'class': 'form-control form-control-color', 'type': 'color'}),
            'is_active': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }


class AttachmentForm(forms.Form):
    """Form upload file đính kèm."""
    file = forms.FileField(widget=forms.ClearableFileInput(attrs={'class': 'form-control'}))


class SubtaskForm(forms.ModelForm):
    """Form thêm nhanh công việc con (kế thừa người thực hiện/deadline cha)."""

    class Meta:
        model = Task
        fields = ('title', 'assigned_to', 'deadline')
        widgets = {
            'title': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Tên công việc con'}),
            'assigned_to': forms.Select(attrs={'class': 'form-select'}),
            'deadline': forms.DateTimeInput(
                attrs={'class': 'form-control', 'type': 'datetime-local'}, format='%Y-%m-%dT%H:%M'
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['assigned_to'].queryset = User.objects.filter(is_active=True).order_by(
            'first_name', 'username'
        )
        self.fields['deadline'].input_formats = ['%Y-%m-%dT%H:%M']


class CommentForm(forms.ModelForm):
    """Form thêm bình luận trên task."""

    class Meta:
        model = TaskComment
        fields = ('content',)
        widgets = {
            'content': forms.Textarea(
                attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'Nhập bình luận...'}
            ),
        }


class NotificationPreferenceForm(forms.ModelForm):
    """Form cấu hình nhận email thông báo."""

    class Meta:
        model = NotificationPreference
        fields = (
            'email_on_assigned',
            'email_on_status_change',
            'email_on_comment',
            'email_on_deadline',
        )
        widgets = {
            f: forms.CheckboxInput(attrs={'class': 'form-check-input'})
            for f in (
                'email_on_assigned',
                'email_on_status_change',
                'email_on_comment',
                'email_on_deadline',
            )
        }
