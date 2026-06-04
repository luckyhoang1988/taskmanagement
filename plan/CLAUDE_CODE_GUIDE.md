# 🚀 CLAUDE CODE - IMPLEMENTATION GUIDE
## Chuyển Design Sang Django App

---

## 📋 MỤC LỤC

1. [Claude Code Là Gì?](#claude-code-là-gì)
2. [Cài Đặt Claude Code](#cài-đặt-claude-code)
3. [Chuẩn Bị Project](#chuẩn-bị-project)
4. [Chạy Claude Code](#chạy-claude-code)
5. [Prompts & Commands](#prompts--commands)
6. [Troubleshooting](#troubleshooting)

---

## 🤖 CLAUDE CODE LÀ GÌ? {#claude-code-là-gì}

### Claude Code = AI Pair Programmer

```
Claude Code là công cụ command-line cho phép bạn:

✅ Delegate coding tasks đến AI (Claude)
✅ Code tự động (không gõ code)
✅ Iterative development (AI sửa bugs)
✅ Full stack development (frontend + backend)
✅ Integration with terminal

Vd: Bạn gõ:
    $ code "Create Django models for task management"
    
Claude sẽ:
    ✓ Tạo models.py
    ✓ Tạo migrations
    ✓ Tạo serializers
    ✓ Tạo views
    ✓ Test code
    ✓ Fix bugs
```

### Claude Code vs Coding Manually

```
┌─────────────────────┬──────────────────┬──────────────────┐
│ Aspect              │ Manual Coding     │ Claude Code      │
├─────────────────────┼──────────────────┼──────────────────┤
│ Speed               │ 8 hours          │ 2 hours          │
│ Bugs                │ Manual fix        │ AI auto-fix      │
│ Learning curve      │ Steep             │ Gentle           │
│ Quality             │ Depends on you    │ Consistent       │
│ Debugging           │ Manual            │ AI suggests      │
│ Testing             │ Manual            │ AI includes      │
└─────────────────────┴──────────────────┴──────────────────┘
```

---

## 💻 CÀI ĐẶT CLAUDE CODE {#cài-đặt-claude-code}

### Step 1: Requirements

```bash
# Kiểm tra các yêu cầu:
├─ Node.js 18+ (verify: node --version)
├─ npm 8+ (verify: npm --version)
├─ Claude API key (from https://console.anthropic.com/)
└─ Python 3.9+ (for Django project)
```

### Step 2: Cài Đặt Claude Code

```bash
# Global installation (recommended)
$ npm install -g @anthropic-ai/claude-code

# Verify installation
$ code --version
```

### Step 3: Setup API Key

```bash
# Option A: Environment variable (recommended)
$ export ANTHROPIC_API_KEY="sk-ant-xxxxxxxxxxxx"

# Option B: Create .env file in project
ANTHROPIC_API_KEY=sk-ant-xxxxxxxxxxxx

# Verify
$ echo $ANTHROPIC_API_KEY
```

### Step 4: Create Project Directory

```bash
# Create folder
$ mkdir task-manager-app
$ cd task-manager-app

# Initialize git (optional but recommended)
$ git init
$ echo "node_modules/" > .gitignore
$ echo ".env" >> .gitignore
```

---

## 📁 CHUẨN BỊ PROJECT {#chuẩn-bị-project}

### Folder Structure

```
task-manager-app/
├─ backend/
│  ├─ manage.py
│  ├─ requirements.txt
│  ├─ .env
│  ├─ taskmanager/
│  │  ├─ settings.py
│  │  ├─ urls.py
│  │  └─ wsgi.py
│  ├─ apps/
│  │  ├─ tasks/
│  │  │  ├─ models.py
│  │  │  ├─ views.py
│  │  │  ├─ serializers.py
│  │  │  ├─ urls.py
│  │  │  └─ migrations/
│  │  └─ users/
│  │     ├─ models.py
│  │     └─ views.py
│  └─ templates/
│     └─ (HTML files)
├─ frontend/
│  └─ (static HTML/CSS/JS)
├─ docker/
│  ├─ Dockerfile
│  └─ docker-compose.yml
├─ tests/
│  └─ (test files)
├─ docs/
│  ├─ API.md
│  ├─ SETUP.md
│  └─ DEPLOYMENT.md
├─ .env.example
├─ README.md
└─ .gitignore
```

### Create Base Files (Optional - Claude Code sẽ tạo)

```bash
# Create basic structure
$ mkdir -p backend/apps/tasks
$ mkdir -p backend/apps/users
$ mkdir -p frontend
$ mkdir -p tests
$ mkdir -p docs

# Create empty files (Claude Code sẽ fill in)
$ touch backend/requirements.txt
$ touch backend/manage.py
$ touch .env
$ touch README.md
```

---

## ▶️ CHẠY CLAUDE CODE {#chạy-claude-code}

### Basic Command

```bash
$ code "Your task description"

EXAMPLE:
$ code "Create Django project with models for task management"
```

### Step-by-Step Workflow

```
Step 1: Create Django Project
────────────────────────────────
$ code "Create Django project structure with manage.py"

Step 2: Create Models
────────────────────────────────
$ code "Create Task and User models with all required fields"

Step 3: Create API
────────────────────────────────
$ code "Create DRF serializers and views for task CRUD"

Step 4: Create Frontend
────────────────────────────────
$ code "Create HTML templates with Bootstrap 5 styling"

Step 5: Test Everything
────────────────────────────────
$ code "Create unit tests and run full test suite"
```

---

## 📝 PROMPTS & COMMANDS {#prompts--commands}

### Comprehensive Master Prompt

```bash
$ code "
Create a complete Django Task Management application with:

BACKEND (Django + DRF):
├─ Django 4.2 project
├─ Models: User (with role), Task, TaskNotification
├─ JWT authentication (djangorestframework-simplejwt)
├─ API endpoints:
│  ├─ POST /api/auth/login/
│  ├─ POST /api/auth/register/
│  ├─ GET/POST /api/tasks/
│  ├─ PATCH /api/tasks/{id}/status/
│  └─ GET /api/dashboard/manager/
├─ Manager dashboard API
├─ Employee task list API
├─ Email notifications on task assignment
└─ PostgreSQL database

FRONTEND (HTML/CSS/JavaScript):
├─ Purple/Lavender theme (#7B68EE)
├─ Manager Dashboard page
├─ Create Task modal form
├─ Employee My Tasks page
├─ Task Detail page with comments
├─ Responsive design (mobile, tablet, desktop)
├─ Bootstrap 5 styling
└─ Working buttons & modals

DEPLOYMENT:
├─ Docker setup (Dockerfile + docker-compose.yml)
├─ Nginx configuration
├─ Environment variables
└─ Production settings

Use design from: interactive_prototype_purple.html
Support 50 concurrent users
"
```

### Breakdown Prompts (If Master Prompt Too Long)

```bash
# 1. Setup & Models
$ code "
Create Django project with:
- manage.py
- settings.py configured for DRF
- User model with role (manager/employee)
- Task model with fields: title, description, priority, status, deadline
- TaskNotification model
- PostgreSQL setup
"

# 2. API Endpoints
$ code "
Create DRF API with:
- JWT authentication
- User registration & login
- Task CRUD endpoints
- Task status update
- Manager dashboard (stats, team overview)
- Employee task list (filtered)
- Proper permissions (Manager vs Employee)
"

# 3. Frontend
$ code "
Create HTML templates with:
- Base layout with sidebar navigation
- Manager dashboard (stats cards, task table)
- Create task modal form
- Employee my tasks page
- Task detail page
- Purple color theme (#7B68EE)
- Bootstrap 5 responsive design
- Working JavaScript for interactions
"

# 4. Testing & Deployment
$ code "
Create:
- Unit tests for models
- API endpoint tests
- Docker setup (Dockerfile + docker-compose.yml)
- Nginx configuration
- .env.example file
- README.md with setup instructions
"
```

### Interactive Prompts

```bash
# Ask Claude Code to fix bugs
$ code "Fix the login API - getting 500 error"

# Add features
$ code "Add email notifications when task is assigned"

# Optimize
$ code "Optimize database queries with select_related"

# Create tests
$ code "Create unit tests for Task model"

# Deploy
$ code "Setup Docker for production deployment"

# Documentation
$ code "Create API documentation with examples"
```

---

## 🎯 DETAILED WORKFLOW

### Week 1: Backend Development

```
Day 1-2: Project Setup & Models
─────────────────────────────
$ code "
Create Django project structure:
├─ taskmanager/ (main project)
├─ apps/tasks/ (tasks app)
├─ apps/users/ (users app)
├─ requirements.txt with all dependencies
├─ models.py with User, Task, TaskNotification
├─ settings.py configured for DRF + JWT
└─ PostgreSQL configuration
"

Day 3-4: API Endpoints
─────────────────────────────
$ code "
Create complete API:
├─ Authentication (login, register, refresh token)
├─ Task CRUD operations
├─ Task status updates
├─ Manager dashboard API
├─ Employee task list API
├─ Proper error handling
└─ DRF serializers & views
"

Day 5: Testing
─────────────────────────────
$ code "
Create tests:
├─ Unit tests for models
├─ API endpoint tests
├─ Authentication tests
├─ Permission tests
├─ Database tests
└─ Run full test suite
"
```

### Week 2: Frontend & Deployment

```
Day 6-7: Frontend Templates
─────────────────────────────
$ code "
Create HTML templates:
├─ base.html (layout)
├─ manager/dashboard.html
├─ manager/create_task_modal.html
├─ manager/all_tasks.html
├─ employee/my_tasks.html
├─ employee/task_detail.html
├─ auth/login.html
├─ auth/register.html
├─ CSS styling (purple theme)
└─ JavaScript (interactions)
"

Day 8: Integration
─────────────────────────────
$ code "
Connect frontend to API:
├─ Login form → /api/auth/login/
├─ Create task form → /api/tasks/
├─ Task list → fetch from API
├─ Status updates → PATCH API
├─ Dashboard stats → from API
└─ Test all interactions
"

Day 9-10: Deployment
─────────────────────────────
$ code "
Setup deployment:
├─ Docker setup (Dockerfile)
├─ docker-compose.yml
├─ Nginx configuration
├─ Environment variables
├─ SSL/TLS setup
├─ Database migrations
└─ Health checks
"
```

---

## 💡 USEFUL CLAUDE CODE TIPS

### 1. Ask for Refactoring

```bash
$ code "Refactor the Task model - make it DRY"
$ code "Simplify the create_task view function"
$ code "Improve database query performance"
```

### 2. Ask for Specific Features

```bash
$ code "Add pagination to task list API"
$ code "Add search functionality to tasks"
$ code "Add sorting by deadline and priority"
```

### 3. Ask for Bug Fixes

```bash
$ code "Fix: Task creation returns 400 error"
$ code "Debug: Dashboard API timing out"
$ code "Fix: Employee can see other employee tasks"
```

### 4. Ask for Documentation

```bash
$ code "Create API documentation with curl examples"
$ code "Write setup guide for local development"
$ code "Create user guide for managers and employees"
```

### 5. Ask for Tests

```bash
$ code "Create unit tests for Task model"
$ code "Create API endpoint tests"
$ code "Create integration tests"
```

---

## 📊 EXAMPLE SESSION

```
TERMINAL OUTPUT:

$ cd task-manager-app

$ export ANTHROPIC_API_KEY="sk-ant-..."

$ code "Create complete Django Task Manager with:
- User authentication (JWT)
- Task CRUD API
- Manager & Employee roles
- HTML frontend (purple theme)
- Docker setup"

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
🤖 Claude is thinking...
[...]
✅ Creating Django project
✅ Creating models
✅ Creating API views
✅ Creating HTML templates
✅ Creating Docker setup
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

Generated 12 files:
✓ manage.py
✓ settings.py
✓ models.py
✓ serializers.py
✓ views.py
✓ urls.py
✓ base.html
✓ dashboard.html
✓ Dockerfile
✓ docker-compose.yml
✓ requirements.txt
✓ .env.example

Tests run: 24/24 passed ✅

Next steps:
$ python manage.py migrate
$ python manage.py runserver
```

---

## 🔧 TROUBLESHOOTING {#troubleshooting}

### Problem: "command not found: code"

```bash
# Solution: Install globally
$ npm install -g @anthropic-ai/claude-code

# Or use npx
$ npx @anthropic-ai/claude-code "Your task"
```

### Problem: "ANTHROPIC_API_KEY not found"

```bash
# Solution 1: Set environment variable
$ export ANTHROPIC_API_KEY="sk-ant-..."

# Solution 2: Create .env file
$ cat > .env << EOF
ANTHROPIC_API_KEY=sk-ant-...
EOF

# Solution 3: Pass as argument
$ code --api-key "sk-ant-..." "Your task"
```

### Problem: "Timeout or rate limit"

```bash
# Solution: Break into smaller tasks
$ code "Create models only"
$ code "Create views only"
$ code "Create templates only"

# Instead of:
$ code "Create everything"
```

### Problem: "Generated code has bugs"

```bash
# Solution: Ask Claude Code to fix it
$ code "Fix the login endpoint - returns 500 error"
$ code "Debug the dashboard API - queries too slow"
$ code "Fix responsive design on mobile"
```

### Problem: "Dependencies missing"

```bash
# Solution: Ask Claude Code to create
$ code "Create requirements.txt with all dependencies"

# Then install
$ pip install -r backend/requirements.txt
```

---

## ✅ CHECKLIST BEFORE STARTING

```
PREPARATION:
□ Node.js 18+ installed
□ npm installed
□ Python 3.9+ installed
□ PostgreSQL installed (or use Docker)
□ Claude API key obtained
□ .env file created
□ Project folder created

DESIGN ASSETS:
□ interactive_prototype_purple.html (reference)
□ Color codes documented (#7B68EE, etc.)
□ Requirements list ready
□ Timeline confirmed (2 weeks)

KNOWLEDGE:
□ Understand task management requirements
□ Know Django basics
□ Familiar with DRF
□ Bootstrap knowledge helpful
□ Docker knowledge helpful
```

---

## 🚀 LET'S GO!

### Quick Start (Copy-Paste)

```bash
# 1. Setup
mkdir task-manager-app
cd task-manager-app
export ANTHROPIC_API_KEY="sk-ant-your-key-here"

# 2. Create full app
code "
Create Django Task Management app:
- Django backend with DRF
- JWT authentication
- Task/User models
- Complete API
- Purple-themed HTML frontend
- Docker setup
- Unit tests
"

# 3. Run
python manage.py migrate
python manage.py runserver
```

---

## 📚 OFFICIAL DOCUMENTATION

```
Claude Code Docs:
├─ Overview: https://docs.claude.com/en/docs/claude-code/overview
├─ Docs Map: https://docs.anthropic.com/en/docs/claude-code/claude_code_docs_map.md
└─ npm: https://www.npmjs.com/package/@anthropic-ai/claude-code

Claude API Docs:
├─ API Overview: https://docs.claude.com/en/api/overview
└─ Docs Map: https://docs.claude.com/en/docs_site_map.md

Support:
└─ Help: https://support.claude.com
```

---

**READY TO START WITH CLAUDE CODE?** 🚀

Next: Execute the commands above & let Claude Code build your app!
