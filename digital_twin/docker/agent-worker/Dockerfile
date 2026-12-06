FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/opt/cybertwin

WORKDIR /opt/cybertwin

COPY requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

COPY backend ./backend
COPY agents ./agents

USER 10001:10001
CMD ["python", "-m", "backend.agent_worker"]
