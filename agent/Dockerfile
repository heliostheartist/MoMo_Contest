# Build từ thư mục gốc repo:
#   docker build --platform linux/amd64 --build-context reader=reader -f agent/Dockerfile -t momo-agent:latest agent
# app/ import gói `receipt` của reader/ (đường dẫn ../reader), nên ảnh đặt chúng cạnh nhau: /srv/agent và /srv/reader.
FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PIP_NO_CACHE_DIR=1
WORKDIR /srv/agent

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY app ./app
COPY --from=reader receipt /srv/reader/receipt

RUN useradd --system --no-create-home appuser
USER appuser

EXPOSE 8080
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8080"]
