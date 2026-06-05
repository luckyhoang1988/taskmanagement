import csv
import io
import re
from datetime import datetime

from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from .decorators import permission_required_ittms
from .forms import (
    AttachmentForm,
    CommentForm,
    NotificationPreferenceForm,
    ProjectForm,
    StatusUpdateForm,
    SubtaskForm,
    TaskForm,
)
from .models import (
    ChecklistItem,
    NotificationPreference,
    Project,
    Task,
    TaskAttachment,
    TaskNotification,
    clone_task,
)
from .signals import mark_new, set_actor

User = get_user_model()


# ---------------------------------------------------------------------------
# Dashboard
# ---------------------------------------------------------------------------
@login_required
def dashboard(request):
    """Điều hướng dashboard theo quyền: ai quản lý được mọi việc sẽ xem dashboard tổng."""
    if request.user.has_perm('tasks.manage_tasks'):
        return manager_dashboard(request)
    return employee_dashboard(request)


def _status_counts(queryset):
    """Đếm số task theo từng trạng thái + tổng + overdue cho một queryset.

    Gộp tất cả vào 1 query aggregate (thay vì 3 query riêng): tổng = sum theo trạng thái,
    overdue tính bằng conditional Count trong cùng truy vấn.
    """
    now = timezone.now()
    agg = queryset.aggregate(
        new=Count('id', filter=Q(status=Task.Status.NEW)),
        in_progress=Count('id', filter=Q(status=Task.Status.IN_PROGRESS)),
        testing=Count('id', filter=Q(status=Task.Status.TESTING)),
        done=Count('id', filter=Q(status=Task.Status.DONE)),
        overdue=Count('id', filter=Q(deadline__lt=now) & ~Q(status=Task.Status.DONE)),
    )
    agg['total'] = agg['new'] + agg['in_progress'] + agg['testing'] + agg['done']
    return agg


def manager_dashboard(request):
    tasks = Task.objects.select_related('created_by').prefetch_related('assignees')
    stats = _status_counts(tasks)
    overdue_tasks = (
        tasks.filter(deadline__lt=timezone.now())
        .exclude(status=Task.Status.DONE)
        .order_by('deadline')
    )
    recent_tasks = tasks[:10]
    context = {
        'stats': stats,
        'overdue_tasks': overdue_tasks,
        'recent_tasks': recent_tasks,
    }
    return render(request, 'tasks/manager_dashboard.html', context)


def employee_dashboard(request):
    tasks = Task.objects.filter(assignees=request.user).select_related('created_by')
    stats = _status_counts(tasks)
    # Task đang mở, sắp đến hạn lên đầu
    open_tasks = tasks.exclude(status=Task.Status.DONE).order_by('deadline')
    context = {
        'stats': stats,
        'open_tasks': open_tasks,
    }
    return render(request, 'tasks/employee_dashboard.html', context)


# ---------------------------------------------------------------------------
# Task list & CRUD
# ---------------------------------------------------------------------------
@login_required
def task_list(request):
    """Danh sách task. Manager xem tất cả, Employee chỉ xem của mình. Hỗ trợ filter."""
    tasks = Task.objects.select_related('created_by').prefetch_related('assignees')
    can_manage = request.user.has_perm('tasks.manage_tasks')
    if not can_manage:
        tasks = tasks.filter(assignees=request.user)

    status = request.GET.get('status', '')
    priority = request.GET.get('priority', '')
    assignee = request.GET.get('assignee', '')
    project = request.GET.get('project', '')
    q = request.GET.get('q', '').strip()
    date_from = request.GET.get('date_from', '')
    date_to = request.GET.get('date_to', '')

    if status:
        tasks = tasks.filter(status=status)
    if priority:
        tasks = tasks.filter(priority=priority)
    if assignee and can_manage:
        tasks = tasks.filter(assignees__id=assignee)
    if project:
        tasks = tasks.filter(project_id=project)
    if q:
        tasks = tasks.filter(Q(title__icontains=q) | Q(description__icontains=q))
    df = _parse_date(date_from)
    dt = _parse_date(date_to)
    if df:
        tasks = tasks.filter(deadline__date__gte=df)
    if dt:
        tasks = tasks.filter(deadline__date__lte=dt)
    tasks = tasks.distinct()  # tránh trùng dòng khi lọc qua M2M assignees

    # Số dòng mỗi trang: 20 (mặc định) / 30 / 50
    try:
        per_page = int(request.GET.get('per_page', 20))
    except ValueError:
        per_page = 20
    if per_page not in (20, 30, 50):
        per_page = 20
    paginator = Paginator(tasks, per_page)
    page = paginator.get_page(request.GET.get('page'))

    # Querystring giữ lại bộ lọc khi chuyển trang (bỏ tham số page)
    params = request.GET.copy()
    params.pop('page', None)
    filter_qs = params.urlencode()

    context = {
        'page_obj': page,
        'tasks': page.object_list,
        'filter_qs': filter_qs,
        'status_choices': Task.Status.choices,
        'priority_choices': Task.Priority.choices,
        'projects': Project.objects.filter(is_active=True),
        'members': User.objects.filter(is_active=True).order_by('first_name', 'username')
        if can_manage
        else None,
        'current': {
            'status': status, 'priority': priority, 'assignee': assignee,
            'project': project, 'q': q, 'date_from': date_from, 'date_to': date_to,
            'per_page': per_page,
        },
    }
    return render(request, 'tasks/task_list.html', context)


def _parse_date(value):
    """Parse chuỗi 'YYYY-MM-DD' từ input type=date, trả None nếu rỗng/sai."""
    if not value:
        return None
    try:
        return datetime.strptime(value, '%Y-%m-%d').date()
    except ValueError:
        return None


@permission_required_ittms('tasks.manage_tasks')
def task_create(request):
    if request.method == 'POST':
        form = TaskForm(request.POST)
        if form.is_valid():
            task = form.save(commit=False)
            task.created_by = request.user
            task.save()
            mark_new(task)  # để m2m_changed bỏ qua log "đổi người" khi tạo mới
            form.save_m2m()  # lưu assignees + depends_on
            messages.success(request, f'Đã tạo công việc "{task.title}".')
            return redirect(task.get_absolute_url())
    else:
        form = TaskForm()
    return render(request, 'tasks/task_form.html', {'form': form, 'mode': 'create'})


@permission_required_ittms('tasks.manage_tasks')
def task_edit(request, pk):
    task = get_object_or_404(Task, pk=pk)
    if request.method == 'POST':
        form = TaskForm(request.POST, instance=task)
        if form.is_valid():
            form.save()
            messages.success(request, 'Đã cập nhật công việc.')
            return redirect(task.get_absolute_url())
    else:
        form = TaskForm(instance=task)
    return render(request, 'tasks/task_form.html', {'form': form, 'mode': 'edit', 'task': task})


@permission_required_ittms('tasks.manage_tasks')
def task_delete(request, pk):
    task = get_object_or_404(Task, pk=pk)
    if request.method == 'POST':
        title = task.title
        task.delete()
        messages.success(request, f'Đã xóa công việc "{title}".')
        return redirect('tasks:task_list')
    return render(request, 'tasks/task_confirm_delete.html', {'task': task})


def _can_view_task(user, task):
    return user.has_perm('tasks.manage_tasks') or task.is_assignee(user)


@login_required
def task_detail(request, pk):
    task = get_object_or_404(
        Task.objects.select_related('created_by').prefetch_related('assignees'), pk=pk
    )
    if not _can_view_task(request.user, task):
        raise PermissionDenied('Bạn không có quyền xem công việc này.')

    can_update_status = task.is_assignee(request.user)
    status_form = StatusUpdateForm(instance=task)

    if request.method == 'POST':
        if not can_update_status:
            raise PermissionDenied('Chỉ người được giao mới được cập nhật trạng thái.')
        status_form = StatusUpdateForm(request.POST, instance=task)
        if status_form.is_valid():
            set_actor(task, request.user)  # ghi nhận người đổi trạng thái cho signal
            status_form.save()
            messages.success(request, 'Đã cập nhật trạng thái công việc.')
            return redirect(task.get_absolute_url())

    context = {
        'task': task,
        'status_form': status_form,
        'can_update_status': can_update_status,
        'comment_form': CommentForm(),
        'comments': task.comments.select_related('author'),
        'activities': task.activities.select_related('user')[:30],
        'subtasks': task.subtasks.prefetch_related('assignees'),
        'dependencies': task.depends_on.all(),
        'blocking': task.blocking_dependencies(),
        'attachments': task.attachments.select_related('uploaded_by'),
        'checklist': task.checklist.all(),
        'checklist_progress': task.checklist_progress,
        'is_following': task.followers.filter(pk=request.user.pk).exists(),
        'followers_count': task.followers.count(),
        'subtask_form': SubtaskForm(initial={
            'assignees': list(task.assignees.values_list('pk', flat=True)),
            'deadline': task.deadline,
        }),
        'attachment_form': AttachmentForm(),
    }
    return render(request, 'tasks/task_detail.html', context)


@login_required
def add_comment(request, pk):
    """Thêm bình luận (Manager hoặc người được giao)."""
    task = get_object_or_404(Task, pk=pk)
    if not _can_view_task(request.user, task):
        raise PermissionDenied('Bạn không có quyền bình luận công việc này.')
    if request.method == 'POST':
        form = CommentForm(request.POST)
        if form.is_valid():
            comment = form.save(commit=False)
            comment.task = task
            comment.author = request.user
            comment.save()
            messages.success(request, 'Đã thêm bình luận.')
        else:
            messages.error(request, 'Nội dung bình luận không hợp lệ.')
    return redirect(task.get_absolute_url())


# ---------------------------------------------------------------------------
# Sub-task & File đính kèm
# ---------------------------------------------------------------------------
@permission_required_ittms('tasks.manage_tasks')
def add_subtask(request, pk):
    """Manager thêm công việc con cho một task."""
    parent = get_object_or_404(Task, pk=pk)
    if request.method == 'POST':
        form = SubtaskForm(request.POST)
        if form.is_valid():
            sub = form.save(commit=False)
            sub.parent = parent
            sub.created_by = request.user
            sub.project = parent.project
            sub.priority = parent.priority
            sub.save()
            mark_new(sub)
            form.save_m2m()  # lưu assignees công việc con
            messages.success(request, 'Đã thêm công việc con.')
        else:
            messages.error(request, 'Thông tin công việc con không hợp lệ.')
    return redirect(parent.get_absolute_url())


@login_required
def attachment_upload(request, pk):
    """Tải file đính kèm lên task (Manager hoặc người được giao)."""
    task = get_object_or_404(Task, pk=pk)
    if not _can_view_task(request.user, task):
        raise PermissionDenied('Bạn không có quyền đính kèm vào công việc này.')
    if request.method == 'POST':
        form = AttachmentForm(request.POST, request.FILES)
        if form.is_valid():
            f = form.cleaned_data['file']
            TaskAttachment.objects.create(
                task=task, file=f, original_name=f.name, uploaded_by=request.user
            )
            messages.success(request, 'Đã tải lên tệp đính kèm.')
        else:
            messages.error(request, 'Tải lên thất bại.')
    return redirect(task.get_absolute_url())


@login_required
def attachment_delete(request, pk):
    """Xóa tệp đính kèm (người tải lên hoặc Manager)."""
    att = get_object_or_404(TaskAttachment, pk=pk)
    task = att.task
    if not (request.user.has_perm('tasks.manage_tasks') or att.uploaded_by_id == request.user.id):
        raise PermissionDenied('Bạn không có quyền xóa tệp này.')
    if request.method == 'POST':
        att.file.delete(save=False)
        att.delete()
        messages.success(request, 'Đã xóa tệp đính kèm.')
    return redirect(task.get_absolute_url())


# ---------------------------------------------------------------------------
# Checklist (Manager hoặc người được giao)
# ---------------------------------------------------------------------------
@login_required
@require_POST
def checklist_add(request, pk):
    """Thêm một mục checklist vào task."""
    task = get_object_or_404(Task, pk=pk)
    if not _can_view_task(request.user, task):
        raise PermissionDenied('Bạn không có quyền chỉnh checklist công việc này.')
    text = (request.POST.get('text') or '').strip()
    if text:
        last = task.checklist.order_by('-order').first()
        ChecklistItem.objects.create(
            task=task, text=text[:255], order=(last.order + 1 if last else 0)
        )
        messages.success(request, 'Đã thêm mục checklist.')
    else:
        messages.error(request, 'Nội dung checklist không được để trống.')
    return redirect(task.get_absolute_url())


@login_required
@require_POST
def checklist_toggle(request, pk):
    """Tick/bỏ tick một mục checklist (AJAX)."""
    item = get_object_or_404(ChecklistItem.objects.select_related('task'), pk=pk)
    if not _can_view_task(request.user, item.task):
        raise PermissionDenied('Bạn không có quyền chỉnh checklist công việc này.')
    item.is_done = not item.is_done
    item.save(update_fields=['is_done'])
    progress = item.task.checklist_progress
    return JsonResponse({'ok': True, 'is_done': item.is_done, 'progress': progress})


@login_required
@require_POST
def checklist_delete(request, pk):
    """Xóa một mục checklist."""
    item = get_object_or_404(ChecklistItem.objects.select_related('task'), pk=pk)
    task = item.task
    if not _can_view_task(request.user, task):
        raise PermissionDenied('Bạn không có quyền chỉnh checklist công việc này.')
    item.delete()
    messages.success(request, 'Đã xóa mục checklist.')
    return redirect(task.get_absolute_url())


# ---------------------------------------------------------------------------
# Theo dõi & Nhân bản task
# ---------------------------------------------------------------------------
@login_required
@require_POST
def task_follow_toggle(request, pk):
    """Theo dõi / bỏ theo dõi task (ai xem được task đều theo dõi được)."""
    task = get_object_or_404(Task, pk=pk)
    if not _can_view_task(request.user, task):
        raise PermissionDenied('Bạn không có quyền theo dõi công việc này.')
    if task.followers.filter(pk=request.user.pk).exists():
        task.followers.remove(request.user)
        messages.success(request, 'Đã bỏ theo dõi công việc.')
    else:
        task.followers.add(request.user)
        messages.success(request, 'Đã theo dõi công việc.')
    return redirect(task.get_absolute_url())


@permission_required_ittms('tasks.manage_tasks')
@require_POST
def task_clone(request, pk):
    """Nhân bản một task (kèm assignees + checklist) rồi mở trang chỉnh sửa."""
    task = get_object_or_404(Task, pk=pk)
    new_task = clone_task(task, request.user)
    set_actor(new_task, request.user)
    messages.success(request, f'Đã nhân bản thành "{new_task.title}". Hãy chỉnh sửa rồi lưu.')
    return redirect('tasks:task_edit', pk=new_task.pk)


# ---------------------------------------------------------------------------
# Team (Manager)
# ---------------------------------------------------------------------------
@permission_required_ittms('tasks.manage_team')
def team(request):
    members = (
        User.objects.filter(is_active=True)
        .annotate(
            total_tasks=Count('assigned_tasks', distinct=True),
            open_tasks=Count(
                'assigned_tasks',
                filter=~Q(assigned_tasks__status=Task.Status.DONE),
                distinct=True,
            ),
        )
        .order_by('first_name', 'username')
    )
    paginator = Paginator(members, 20)
    page = paginator.get_page(request.GET.get('page'))
    return render(request, 'tasks/team.html', {
        'members': page.object_list,
        'page_obj': page,
    })


# ---------------------------------------------------------------------------
# Notifications
# ---------------------------------------------------------------------------
@login_required
def notification_list(request):
    notifications = request.user.notifications.select_related('task')
    return render(request, 'tasks/notifications.html', {'notifications': notifications})


@login_required
def notification_count(request):
    """Trả số thông báo chưa đọc (JSON) cho badge navbar tự cập nhật (polling)."""
    count = request.user.notifications.filter(is_read=False).count()
    return JsonResponse({'count': count})


@login_required
def notification_read(request, pk):
    notif = get_object_or_404(TaskNotification, pk=pk, user=request.user)
    notif.is_read = True
    notif.save(update_fields=['is_read'])
    return redirect(notif.task.get_absolute_url())


@login_required
def notification_read_all(request):
    request.user.notifications.filter(is_read=False).update(is_read=True)
    messages.success(request, 'Đã đánh dấu tất cả thông báo là đã đọc.')
    return redirect('tasks:notification_list')


@login_required
def notification_preferences(request):
    """Cấu hình nhận email thông báo."""
    pref = NotificationPreference.for_user(request.user)
    if request.method == 'POST':
        form = NotificationPreferenceForm(request.POST, instance=pref)
        if form.is_valid():
            form.save()
            messages.success(request, 'Đã lưu tùy chọn thông báo.')
            return redirect('tasks:notification_preferences')
    else:
        form = NotificationPreferenceForm(instance=pref)
    return render(request, 'tasks/notification_preferences.html', {'form': form})


# ---------------------------------------------------------------------------
# Bulk operations & Import (Manager)
# ---------------------------------------------------------------------------
@permission_required_ittms('tasks.manage_tasks')
def task_bulk_action(request):
    """Thao tác hàng loạt: đổi trạng thái / gán lại / xóa nhiều task."""
    if request.method != 'POST':
        return redirect('tasks:task_list')

    ids = [v for v in request.POST.getlist('task_ids') if v.isdigit()]
    action = request.POST.get('bulk_action', '')
    if not ids:
        messages.warning(request, 'Chưa chọn công việc nào.')
        return redirect('tasks:task_list')

    qs = Task.objects.filter(pk__in=ids)
    count = qs.count()

    if action == 'delete':
        qs.delete()
        messages.success(request, f'Đã xóa {count} công việc.')
    elif action == 'set_status':
        new_status = request.POST.get('new_status')
        if new_status in dict(Task.Status.choices):
            # Lưu từng task để kích hoạt signal (log + thông báo)
            for task in qs:
                task.status = new_status
                set_actor(task, request.user)
                task.save()
            messages.success(request, f'Đã đổi trạng thái {count} công việc.')
        else:
            messages.error(request, 'Trạng thái không hợp lệ.')
    elif action == 'reassign':
        ids_assignee = [v for v in request.POST.getlist('new_assignee') if v.isdigit()]
        users = list(User.objects.filter(pk__in=ids_assignee, is_active=True))
        if users:
            # set() thay thế danh sách người thực hiện, kích hoạt m2m_changed → thông báo
            for task in qs:
                task.assignees.set(users)
            names = ', '.join(u.display_name() for u in users)
            messages.success(request, f'Đã gán lại {count} công việc cho {names}.')
        else:
            messages.error(request, 'Người thực hiện không hợp lệ.')
    else:
        messages.error(request, 'Thao tác không hợp lệ.')

    return redirect('tasks:task_list')


@permission_required_ittms('tasks.manage_tasks')
def task_import(request):
    """Nhập task hàng loạt từ file CSV.

    Cột yêu cầu: title, description, assigned_to (username), priority, deadline, estimated_hours
    deadline định dạng: YYYY-MM-DD HH:MM
    """
    if request.method == 'POST':
        upload = request.FILES.get('csv_file')
        if not upload:
            messages.error(request, 'Vui lòng chọn file CSV.')
            return redirect('tasks:task_import')

        try:
            decoded = upload.read().decode('utf-8-sig')
        except UnicodeDecodeError:
            messages.error(request, 'File phải mã hóa UTF-8.')
            return redirect('tasks:task_import')

        reader = csv.DictReader(io.StringIO(decoded))
        created, errors = 0, []
        for i, row in enumerate(reader, start=2):
            title = (row.get('title') or '').strip()
            usernames_raw = (row.get('assigned_to') or '').strip()
            deadline_raw = (row.get('deadline') or '').strip()
            if not title or not usernames_raw:
                errors.append(f'Dòng {i}: thiếu title hoặc assigned_to.')
                continue
            # Cho phép nhiều username ngăn cách bằng dấu phẩy hoặc chấm phẩy
            usernames = [u.strip() for u in re.split(r'[,;]', usernames_raw) if u.strip()]
            assignees = list(User.objects.filter(username__in=usernames, is_active=True))
            found_names = {u.username for u in assignees}
            missing = [u for u in usernames if u not in found_names]
            if missing:
                errors.append(f'Dòng {i}: không tìm thấy user {", ".join(missing)}.')
                continue
            deadline = _parse_deadline(deadline_raw)
            if not deadline:
                errors.append(f'Dòng {i}: deadline sai định dạng (YYYY-MM-DD HH:MM).')
                continue
            priority = (row.get('priority') or Task.Priority.MEDIUM).strip()
            if priority not in dict(Task.Priority.choices):
                priority = Task.Priority.MEDIUM
            est = (row.get('estimated_hours') or '').strip()
            task = Task.objects.create(
                title=title,
                description=(row.get('description') or '').strip(),
                created_by=request.user,
                priority=priority,
                deadline=deadline,
                estimated_hours=est or None,
            )
            task.assignees.set(assignees)
            created += 1

        if created:
            messages.success(request, f'Đã nhập {created} công việc.')
        for err in errors[:10]:
            messages.warning(request, err)
        if len(errors) > 10:
            messages.warning(request, f'... và {len(errors) - 10} lỗi khác.')
        return redirect('tasks:task_list')

    return render(request, 'tasks/task_import.html')


def _parse_deadline(value):
    """Parse 'YYYY-MM-DD HH:MM' thành aware datetime, trả None nếu sai."""
    for fmt in ('%Y-%m-%d %H:%M', '%Y-%m-%dT%H:%M', '%Y-%m-%d'):
        try:
            naive = datetime.strptime(value, fmt)
            return timezone.make_aware(naive)
        except (ValueError, TypeError):
            continue
    return None


# ---------------------------------------------------------------------------
# Multi-project (Manager)
# ---------------------------------------------------------------------------
@permission_required_ittms('tasks.manage_projects')
def project_list(request):
    projects = Project.objects.annotate(
        total=Count('tasks'),
        done=Count('tasks', filter=Q(tasks__status=Task.Status.DONE)),
    )
    return render(request, 'tasks/project_list.html', {'projects': projects})


@permission_required_ittms('tasks.manage_projects')
def project_create(request):
    if request.method == 'POST':
        form = ProjectForm(request.POST)
        if form.is_valid():
            project = form.save(commit=False)
            project.created_by = request.user
            project.save()
            messages.success(request, f'Đã tạo dự án "{project.name}".')
            return redirect('tasks:project_list')
    else:
        form = ProjectForm()
    return render(request, 'tasks/project_form.html', {'form': form, 'mode': 'create'})


@permission_required_ittms('tasks.manage_projects')
def project_edit(request, pk):
    project = get_object_or_404(Project, pk=pk)
    if request.method == 'POST':
        form = ProjectForm(request.POST, instance=project)
        if form.is_valid():
            form.save()
            messages.success(request, 'Đã cập nhật dự án.')
            return redirect('tasks:project_list')
    else:
        form = ProjectForm(instance=project)
    return render(request, 'tasks/project_form.html', {'form': form, 'mode': 'edit', 'project': project})


@permission_required_ittms('tasks.manage_projects')
def project_detail(request, pk):
    project = get_object_or_404(Project, pk=pk)
    tasks = project.tasks.prefetch_related('assignees')
    stats = _status_counts(tasks)
    return render(request, 'tasks/project_detail.html', {
        'project': project, 'tasks': tasks, 'stats': stats,
    })


# ---------------------------------------------------------------------------
# Kanban
# ---------------------------------------------------------------------------
@login_required
def kanban(request):
    """Bảng Kanban theo trạng thái. Employee chỉ thấy việc của mình. Hỗ trợ lọc."""
    tasks = Task.objects.select_related('project').prefetch_related('assignees')
    can_manage = request.user.has_perm('tasks.manage_tasks')
    if not can_manage:
        tasks = tasks.filter(assignees=request.user)

    project = request.GET.get('project', '')
    assignee = request.GET.get('assignee', '')
    date_from = request.GET.get('date_from', '')
    date_to = request.GET.get('date_to', '')

    if project:
        tasks = tasks.filter(project_id=project)
    if assignee and can_manage:
        tasks = tasks.filter(assignees__id=assignee)
    df = _parse_date(date_from)
    dt = _parse_date(date_to)
    if df:
        tasks = tasks.filter(deadline__date__gte=df)
    if dt:
        tasks = tasks.filter(deadline__date__lte=dt)
    tasks = tasks.distinct()

    columns = []
    for value, label in Task.Status.choices:
        columns.append({'value': value, 'label': label, 'tasks': [t for t in tasks if t.status == value]})
    return render(request, 'tasks/kanban.html', {
        'columns': columns,
        'projects': Project.objects.filter(is_active=True),
        'members': User.objects.filter(is_active=True).order_by('first_name', 'username')
        if can_manage
        else None,
        'current': {
            'project': project, 'assignee': assignee,
            'date_from': date_from, 'date_to': date_to,
        },
    })


@login_required
@require_POST
def kanban_update_status(request):
    """AJAX: đổi trạng thái task khi kéo-thả. Trả JSON."""
    task_id = request.POST.get('task_id')
    new_status = request.POST.get('status')
    task = get_object_or_404(Task, pk=task_id)

    # Quyền: ai quản lý việc của mọi người, hoặc người được giao task này
    if not (request.user.has_perm('tasks.manage_tasks') or task.is_assignee(request.user)):
        return JsonResponse({'ok': False, 'error': 'Không có quyền.'}, status=403)
    if new_status not in dict(Task.Status.choices):
        return JsonResponse({'ok': False, 'error': 'Trạng thái không hợp lệ.'}, status=400)
    # Chặn hoàn thành nếu còn phụ thuộc
    if new_status == Task.Status.DONE and task.blocking_dependencies().exists():
        return JsonResponse(
            {'ok': False, 'error': 'Còn công việc phụ thuộc chưa hoàn thành.'}, status=400
        )
    task.status = new_status
    set_actor(task, request.user)
    task.save()
    return JsonResponse({'ok': True, 'status': new_status, 'progress': task.progress_percentage})


# ---------------------------------------------------------------------------
# Calendar
# ---------------------------------------------------------------------------
@login_required
def calendar(request):
    return render(request, 'tasks/calendar.html')


@login_required
def calendar_feed(request):
    """JSON feed cho FullCalendar: mỗi task là 1 event theo deadline."""
    tasks = Task.objects.prefetch_related('assignees')
    if not request.user.has_perm('tasks.manage_tasks'):
        tasks = tasks.filter(assignees=request.user).distinct()

    color_map = {
        Task.Status.NEW: '#8e9aaf',
        Task.Status.IN_PROGRESS: '#5b9bd5',
        Task.Status.TESTING: '#FF9500',
        Task.Status.DONE: '#4CAF50',
    }
    events = [{
        'id': t.pk,
        'title': t.title,
        'start': t.deadline.isoformat(),
        'url': t.get_absolute_url(),
        'color': '#FF3B30' if t.is_overdue else color_map.get(t.status, '#7B68EE'),
        'extendedProps': {
            'status': t.get_status_display(),
            'priority': t.get_priority_display(),
            'assignees': t.assignee_names(),
            'deadline': timezone.localtime(t.deadline).strftime('%d/%m/%Y %H:%M'),
            'overdue': t.is_overdue,
        },
    } for t in tasks]
    return JsonResponse(events, safe=False)
