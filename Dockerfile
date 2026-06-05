# ITTMS — image production (gunicorn). Build: docker compose build
# Base khớp dev (Python 3.14). Nếu psycopg[binary] không có wheel cho 3.14
# trên môi trường build của bạn, đổi sang python:3.13-slim (vẫn chạy Django 6.0).
FROM python:3.14-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUTF8=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# libpq cho psycopg (psycopg[binary] đã kèm libpq, nhưng giữ runtime cho chắc).
RUN apt-get update \
    && apt-get install -y --no-install-recommends libpq5 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .
RUN chmod +x entrypoint.sh

EXPOSE 8000

ENTRYPOINT ["./entrypoint.sh"]
