# 📝 CLAUDE CODE - READY-TO-USE PROMPTS
## Copy-Paste Commands Để Tạo Task Manager App

---

## 🚀 PROMPT #1: COMPLETE APP (ALL-IN-ONE)

Copy & paste this nếu bạn muốn tạo toàn bộ app một lúc:

```bash
code "
Create a complete Django Task Management application with the following:

PROJECT STRUCTURE:
├─ Django 4.2 project named 'taskmanager'
├─ apps/tasks/ (task management app)
├─ apps/users/ (user management app)
├─ Static files and templates
└─ Docker configuration

BACKEND - MODELS (models.py):
├─ User model extending AbstractUser
│  ├─ role: CharField (manager/employee)
│  ├─ department: CharField
│  └─ is_active: BooleanField
├─ Task model
│  ├─ title: CharField (max_length=255)
│  ├─ description: TextField
│  ├─ priority: CharField (critical/high/medium/low)
│  ├─ status: CharField (new/in_progress/testing/done)
│  ├─ assigned_to: ForeignKey(User)
│  ├─ created_by: ForeignKey(User)
│  ├─ deadline: DateTimeField
│  ├─ started_at: DateTimeField (nullable)
│  ├─ completed_at: DateTimeField (nullable)
│  ├─ estimated_hours: IntegerField
│  ├─ actual_hours: DecimalField (nullable)
│  ├─ progress_percentage: IntegerField (default=0)
│  └─ created_at, updated_at: DateTimeField
└─ TaskNotification model
   ├─ user: ForeignKey(User)
   ├─ task: ForeignKey(Task)
   ├─ notification_type: CharField
   ├─ is_read: BooleanField
   └─ created_at: DateTimeField

BACKEND - API (views.py, serializers.py, urls.py):
├─ Authentication
│  ├─ POST /api/auth/login/ - Login with JWT
│  ├─ POST /api/auth/logout/ - Logout
│  ├─ POST /api/auth/register/ - Register new user (manager only)
│  └─ POST /api/auth/refresh/ - Refresh JWT token
├─ Task Management
│  ├─ GET /api/tasks/ - List tasks (filtered by role)
│  ├─ POST /api/tasks/ - Create new task (manager only)
│  ├─ GET /api/tasks/{id}/ - Get task detail
│  ├─ PUT /api/tasks/{id}/ - Update task (manager only)
│  ├─ PATCH /api/tasks/{id}/status/ - Update status (employee)
│  └─ DELETE /api/tasks/{id}/ - Delete task (manager only)
├─ Dashboard
│  ├─ GET /api/dashboard/manager/ - Manager stats
│  ├─ GET /api/dashboard/employee/ - Employee stats
│  ├─ GET /api/dashboard/manager/team/ - Team overview
│  └─ GET /api/dashboard/manager/overdue/ - Overdue tasks
├─ Notifications
│  ├─ GET /api/notifications/ - Get notifications
│  ├─ PATCH /api/notifications/{id}/read/ - Mark as read
│  └─ DELETE /api/notifications/{id}/ - Delete
└─ Users
   ├─ GET /api/users/profile/ - My profile
   ├─ PUT /api/users/profile/ - Update profile
   └─ GET /api/users/team/ - Team members (manager only)

FRONTEND - TEMPLATES:
├─ base.html - Main layout with sidebar navigation
├─ navbar.html - Top navigation bar
├─ auth/login.html - Login page
├─ auth/register.html - Registration page
├─ manager/dashboard.html - Manager dashboard
│  └─ Stats (New, In Progress, Done, Overdue)
│  └─ Task table with team overview
│  └─ Overdue alerts
├─ manager/create_task.html - Create task form/modal
├─ manager/all_tasks.html - All tasks table
├─ manager/reports.html - Performance reports
├─ manager/team.html - Team members list
├─ employee/my_tasks.html - Employee task list
├─ employee/task_detail.html - Task detail with comments
└─ static/css/style.css - Purple theme styling

DESIGN SYSTEM:
├─ Colors:
│  ├─ Primary Purple: #7B68EE
│  ├─ Light Lavender: #E8E4F3
│  ├─ White: #FFFFFF
│  ├─ Dark Text: #2C2C2C
│  ├─ Success Green: #4CAF50
│  ├─ Warning Orange: #FF9500
│  ├─ Danger Red: #FF3B30
│  └─ Gray: #6B6B7B
├─ Bootstrap 5 framework
├─ Rounded corners (16-20px)
├─ Soft shadows (purple-tinted)
├─ Gradient backgrounds (purple → light purple)
└─ Responsive design (mobile, tablet, desktop)

AUTHENTICATION:
├─ JWT (djangorestframework-simplejwt)
├─ Token-based authentication
├─ Role-based access control (Manager vs Employee)
└─ Token refresh endpoint

DATABASE:
├─ PostgreSQL
├─ Database connection pooling
├─ Indexes on frequently queried fields
├─ Migrations for all models

TESTING:
├─ Unit tests for models
├─ API endpoint tests
├─ Authentication tests
├─ Permission tests
├─ At least 80% coverage

DEPENDENCIES (requirements.txt):
├─ Django 4.2
├─ djangorestframework
├─ djangorestframework-simplejwt
├─ psycopg2-binary (PostgreSQL)
├─ python-dotenv
├─ gunicorn
├─ pytest
├─ pytest-django
└─ Any other necessary packages

DEPLOYMENT:
├─ Dockerfile with production settings
├─ docker-compose.yml with Django + PostgreSQL
├─ Nginx configuration (reverse proxy, SSL)
├─ .env.example with all configuration
├─ manage.py for migrations
└─ Gunicorn WSGI server configuration

CODE QUALITY:
├─ PEP 8 compliant code
├─ Proper error handling and validation
├─ Docstrings for functions and classes
├─ DRY principles applied
└─ Security best practices

Follow the design from interactive_prototype_purple.html
Support 50 concurrent users
Optimize for performance (queries, caching, indexes)
"
```

---

## 🎯 PROMPT #2: BACKEND ONLY (Step 1)

If you prefer breaking it down, start with backend:

```bash
code "
Create Django backend for Task Manager:

1. PROJECT SETUP:
   - Create Django project 'taskmanager'
   - Configure settings.py for DRF + JWT
   - Setup PostgreSQL connection
   - Create .env file

2. MODELS (apps/tasks/models.py):
   - User (with role: manager/employee)
   - Task (title, description, priority, status, deadline, etc.)
   - TaskNotification

3. SERIALIZERS (apps/tasks/serializers.py):
   - UserSerializer
   - TaskSerializer
   - TaskCreateSerializer
   - NotificationSerializer

4. VIEWS & URLS (apps/tasks/views.py, urls.py):
   - Authentication endpoints (login, register, refresh)
   - Task CRUD endpoints
   - Dashboard endpoints
   - Notification endpoints

5. TESTS:
   - Model tests
   - API endpoint tests
   - Permission tests

6. DATABASE:
   - PostgreSQL setup
   - Migrations
   - Indexes on common queries

Include all authentication, validation, and error handling.
"
```

---

## 🎨 PROMPT #3: FRONTEND ONLY (Step 2)

After backend, create frontend:

```bash
code "
Create Django HTML frontend for Task Manager:

1. BASE TEMPLATE (base.html):
   - Navbar (logo, search, notifications, profile)
   - Sidebar (navigation menu)
   - Footer
   - Main content area
   - All in one base.html

2. MANAGER TEMPLATES:
   - dashboard.html - Stats cards, task table, overdue alerts
   - create_task.html - Task form (modal or page)
   - all_tasks.html - All tasks searchable table
   - reports.html - Analytics and performance metrics
   - team.html - Team members cards

3. EMPLOYEE TEMPLATES:
   - my_tasks.html - Personal task list
   - task_detail.html - Task detail with comments and status update

4. AUTH TEMPLATES:
   - login.html - Login form
   - register.html - Registration form

5. STYLING (static/css/style.css):
   - Purple color theme (#7B68EE)
   - Lavender backgrounds (#E8E4F3)
   - Bootstrap 5 responsive grid
   - Custom CSS for cards, buttons, badges
   - Hover effects and transitions
   - Mobile responsive (768px breakpoint)

6. JAVASCRIPT (static/js/main.js):
   - Form handling
   - API calls (fetch)
   - Modal interactions
   - Page navigation
   - Status updates
   - Real-time UI updates

COLOR SCHEME:
├─ Primary: #7B68EE (purple)
├─ Light: #E8E4F3 (lavender)
├─ White: #FFFFFF
├─ Text: #2C2C2C
├─ Gray: #6B6B7B
├─ Green: #4CAF50 (done)
├─ Orange: #FF9500 (progress)
├─ Red: #FF3B30 (danger)
└─ Yellow: #FFD700 (warning)

DESIGN:
├─ Bootstrap 5 grid system
├─ Rounded corners (16-20px border-radius)
├─ Soft shadows (0 4px 12px rgba(...))
├─ Gradient backgrounds
├─ Responsive typography
└─ Touch-friendly buttons (44px+ height)

All templates should use Jinja2 template syntax.
Use Django static files for CSS and JS.
Make it responsive for mobile, tablet, desktop.
"
```

---

## 🚀 PROMPT #4: SETUP & DEPLOYMENT (Step 3)

Then add Docker and deployment:

```bash
code "
Create deployment setup for Task Manager:

1. DOCKERFILE:
   - Python 3.11 base image
   - Install dependencies from requirements.txt
   - Copy Django project
   - Expose port 8000
   - Run Gunicorn

2. DOCKER-COMPOSE.yml:
   - Django service (Gunicorn, port 8000)
   - PostgreSQL service (port 5432)
   - Volumes for persistent data
   - Environment variables

3. NGINX CONFIGURATION:
   - Reverse proxy to Django (port 8000)
   - Serve static files
   - SSL/TLS configuration
   - Gzip compression

4. ENVIRONMENT FILES:
   - .env.example with all variables
   - .env (for development, in .gitignore)
   - Production settings in settings.py

5. SCRIPTS:
   - deploy.sh (automated deployment)
   - backup.sh (database backup)
   - migrate.sh (database migrations)

6. DOCUMENTATION:
   - README.md (project overview, setup instructions)
   - DEPLOYMENT.md (how to deploy)
   - API.md (API documentation)
   - USER_GUIDE.md (in Vietnamese)

CONFIGURATION:
├─ DEBUG = False (production)
├─ ALLOWED_HOSTS configured
├─ SECRET_KEY from environment
├─ Database URL from environment
├─ Email configuration
└─ Static files configuration

Make everything production-ready with security best practices.
"
```

---

## ✅ PROMPT #5: TESTING (Step 4)

Add comprehensive tests:

```bash
code "
Create tests for Task Manager:

1. UNIT TESTS (tests/test_models.py):
   - Test User model creation
   - Test Task model validation
   - Test status transitions
   - Test deadline calculations

2. API TESTS (tests/test_api.py):
   - Test login endpoint
   - Test task creation
   - Test task update
   - Test task status update
   - Test permissions (manager vs employee)
   - Test dashboard APIs
   - Test error cases (400, 403, 404, 500)

3. INTEGRATION TESTS (tests/test_integration.py):
   - Full workflow tests
   - End-to-end scenarios

4. FIXTURES:
   - Test users (manager, employees)
   - Test tasks (various statuses)
   - Test data for 50 users

Run tests with pytest and generate coverage report.
Target: 80%+ code coverage
"
```

---

## 🐛 PROMPT #6: BUG FIXES & IMPROVEMENTS

Once code is generated, use these for refinements:

```bash
# Fix specific bugs
code "Fix: Task creation returns 500 error. Debug and fix."

# Optimize performance
code "Optimize database queries in task list API using select_related"

# Add missing features
code "Add search functionality to task list"

# Improve code quality
code "Refactor Task model - reduce code duplication"

# Add tests
code "Create unit tests for Task model"

# Fix security issues
code "Ensure employees can only see their own tasks"
```

---

## 📊 RECOMMENDED PROMPT ORDER

### Option A: All at Once (Fast)
```
Use PROMPT #1 (complete app)
└─ Everything in one go
└─ Takes longer, but faster overall
```

### Option B: Step by Step (Safer)
```
PROMPT #2 → Backend
PROMPT #3 → Frontend
PROMPT #4 → Deployment
PROMPT #5 → Testing
└─ More control, easier to fix issues
└─ My recommendation!
```

### Option C: Iterative (Most Control)
```
PROMPT #2 → Backend
  └─ PROMPT #6 (fix bugs)
  └─ PROMPT #6 (optimize)
PROMPT #3 → Frontend
  └─ PROMPT #6 (fix styling)
PROMPT #4 → Deployment
PROMPT #5 → Testing
```

---

## 💻 COPY & PASTE EXAMPLE

### Session 1: Backend

```bash
$ cd task-manager-app
$ export ANTHROPIC_API_KEY="sk-ant-xxx"

$ code "
[PASTE PROMPT #2 HERE]
"

# Wait for Claude Code to finish...
# Files created: models.py, serializers.py, views.py, etc.
```

### Session 2: Frontend

```bash
$ code "
[PASTE PROMPT #3 HERE]
"

# Files created: base.html, dashboard.html, login.html, etc.
```

### Session 3: Deployment

```bash
$ code "
[PASTE PROMPT #4 HERE]
"

# Files created: Dockerfile, docker-compose.yml, nginx.conf, etc.
```

### Session 4: Testing

```bash
$ code "
[PASTE PROMPT #5 HERE]
"

# Tests created and run
```

---

## ⚡ QUICK REFERENCE

```
COMMAND SYNTAX:
$ code "Your task description here"

EXAMPLES:
$ code "Create Django models for task management"
$ code "Fix login endpoint returning 500 error"
$ code "Add pagination to task list API"
$ code "Optimize database queries"
$ code "Create unit tests"

HELPFUL FLAGS (if available):
$ code --help                    # Show help
$ code --version               # Show version
$ code --api-key "sk-ant-xxx"  # Specify API key
```

---

## 🎯 SUCCESS INDICATORS

After each Claude Code session, you should see:

```
✅ Files created/modified
✅ No syntax errors
✅ Tests passing
✅ Ready to run

If not:
❌ Ask Claude Code to fix
❌ Provide error message
❌ Ask for refactoring
```

---

**READY TO USE THESE PROMPTS?** 🚀

Pick one above and paste into terminal!
