# demo-api imajı. CI, APP_VERSION'ı git commit kısa SHA'sı olarak verir.
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# Önce bağımlılıklar: kod değiştiğinde bu katman önbellekten gelir.
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY main.py release_note.txt ./

# Root olmayan kullanıcı (Kubernetes'te runAsNonRoot ile de zorlanır).
RUN useradd --uid 10001 --no-create-home --shell /usr/sbin/nologin appuser
USER 10001

ARG APP_VERSION=dev
ENV APP_VERSION=${APP_VERSION}

EXPOSE 8080

# --timeout-graceful-shutdown: SIGTERM gelince açık istekleri bitirmek için süre tanır.
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8080", "--timeout-graceful-shutdown", "20", "--no-access-log"]
