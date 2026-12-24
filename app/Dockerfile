# 使うのは Python の標準ライブラリだけ（pip install はしない）。
# 3.15 以降は .pth に加えて .start も起動時に処理されるため、版を固定している。
FROM python:3.15-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN groupadd -r appuser && useradd -r -g appuser -s /sbin/nologin appuser \
 && mkdir -p /app/data /state && chown appuser:appuser /state

WORKDIR /app
COPY *.py *.json ./

USER appuser
EXPOSE 8000
# 起動するアプリ（index / runner / gate）は docker-compose.yml の command で選ぶ
