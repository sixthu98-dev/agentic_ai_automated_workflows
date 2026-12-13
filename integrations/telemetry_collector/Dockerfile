FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PORT=8001 TELEMETRY_DB_PATH=/data/telemetry.sqlite3
WORKDIR /app
COPY requirements-runtime.txt ./requirements-runtime.txt
RUN python -m pip install --no-cache-dir --disable-pip-version-check -r requirements-runtime.txt     && groupadd --system --gid 10001 app     && useradd --system --uid 10001 --gid app --home-dir /app app     && mkdir -p /data     && chown 10001:10001 /data
COPY . .
USER 10001:10001
EXPOSE 8001
VOLUME ["/data"]
HEALTHCHECK --interval=10s --timeout=3s --start-period=10s --retries=3   CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8001/healthz', timeout=2)"
CMD ["uvicorn", "integrations.telemetry_collector.app:app", "--host", "0.0.0.0", "--port", "8001"]
