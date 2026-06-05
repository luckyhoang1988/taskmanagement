from django.urls import path

from . import views

app_name = 'tasks'

urlpatterns = [
    path('', views.dashboard, name='dashboard'),
    # Tasks
    path('tasks/', views.task_list, name='task_list'),
    path('tasks/create/', views.task_create, name='task_create'),
    path('tasks/import/', views.task_import, name='task_import'),
    path('tasks/bulk/', views.task_bulk_action, name='task_bulk_action'),
    path('tasks/<int:pk>/', views.task_detail, name='task_detail'),
    path('tasks/<int:pk>/edit/', views.task_edit, name='task_edit'),
    path('tasks/<int:pk>/delete/', views.task_delete, name='task_delete'),
    path('tasks/<int:pk>/comment/', views.add_comment, name='add_comment'),
    path('tasks/<int:pk>/subtask/', views.add_subtask, name='add_subtask'),
    path('tasks/<int:pk>/attach/', views.attachment_upload, name='attachment_upload'),
    path('attachments/<int:pk>/delete/', views.attachment_delete, name='attachment_delete'),
    path('tasks/<int:pk>/clone/', views.task_clone, name='task_clone'),
    path('tasks/<int:pk>/follow/', views.task_follow_toggle, name='task_follow_toggle'),
    # Checklist
    path('tasks/<int:pk>/checklist/add/', views.checklist_add, name='checklist_add'),
    path('checklist/<int:pk>/toggle/', views.checklist_toggle, name='checklist_toggle'),
    path('checklist/<int:pk>/delete/', views.checklist_delete, name='checklist_delete'),
    # Kanban & Calendar
    path('kanban/', views.kanban, name='kanban'),
    path('kanban/update/', views.kanban_update_status, name='kanban_update_status'),
    path('calendar/', views.calendar, name='calendar'),
    path('calendar/feed/', views.calendar_feed, name='calendar_feed'),
    # Projects
    path('projects/', views.project_list, name='project_list'),
    path('projects/create/', views.project_create, name='project_create'),
    path('projects/<int:pk>/', views.project_detail, name='project_detail'),
    path('projects/<int:pk>/edit/', views.project_edit, name='project_edit'),
    # Team
    path('team/', views.team, name='team'),
    # Notifications
    path('notifications/', views.notification_list, name='notification_list'),
    path('notifications/count/', views.notification_count, name='notification_count'),
    path('notifications/<int:pk>/read/', views.notification_read, name='notification_read'),
    path('notifications/read-all/', views.notification_read_all, name='notification_read_all'),
    path('notifications/preferences/', views.notification_preferences, name='notification_preferences'),
]
