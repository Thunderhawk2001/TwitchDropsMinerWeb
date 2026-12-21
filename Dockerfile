FROM python:3.12-slim

LABEL org.opencontainers.image.title="TwitchDropsMinerWeb"
LABEL org.opencontainers.image.description="A tool for mining Twitch drops with web interface"
LABEL org.opencontainers.image.source="https://github.com/Thunderhawk2001/TwitchDropsMinerWeb"

WORKDIR /app

RUN apt-get update && apt-get install -y \
    wget \
    --no-install-recommends \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/* \
    && mkdir -p /app/logs /app/cache /app/lang /data \
    && chmod 755 /data

COPY requirements.txt /app/
RUN pip install --no-cache-dir -r /app/requirements.txt \
    && python -c "import yarl; print(f'yarl version: {yarl.__version__}')" \
    && python -c "import aiohttp; print(f'aiohttp version: {aiohttp.__version__}')" \
    && python -c "import flask; print(f'flask version: {flask.__version__}')" \
    && pip freeze > /app/installed_packages.txt

COPY *.py ./
COPY web/ ./web/
COPY lang/ ./lang/
COPY .env.example ./
COPY docker-entrypoint.sh /app/
RUN chmod +x /app/docker-entrypoint.sh

VOLUME ["/app/logs", "/app/cache", "/data"]
EXPOSE 8080

ENTRYPOINT ["/app/docker-entrypoint.sh"]
