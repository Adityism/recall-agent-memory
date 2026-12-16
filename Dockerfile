FROM node:22-bookworm-slim AS ui
WORKDIR /src
COPY web/package*.json ./
RUN --mount=type=secret,id=proxy_ca if [ -f /run/secrets/proxy_ca ]; then export NODE_EXTRA_CA_CERTS=/run/secrets/proxy_ca; fi; npm ci
COPY web/ ./
RUN npm run build

FROM python:3.12-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 MEMORY_DB=/data/memory.db
WORKDIR /srv
COPY requirements.txt ./
RUN --mount=type=secret,id=proxy_ca if [ -f /run/secrets/proxy_ca ]; then export PIP_CERT=/run/secrets/proxy_ca; fi; pip install --no-cache-dir --require-hashes -r requirements.txt && \
    mkdir /data && chown 10001:10001 /data
COPY --chown=10001:10001 app/ ./app/
COPY --from=ui --chown=10001:10001 /src/dist ./web/dist
USER 10001:10001
EXPOSE 3000
HEALTHCHECK --interval=15s --timeout=4s --start-period=7s CMD ["python","-c","import urllib.request;urllib.request.urlopen('http://127.0.0.1:3000/readyz',timeout=2)"]
CMD ["python","-m","uvicorn","app.api:app","--host","0.0.0.0","--port","3000","--no-access-log","--timeout-keep-alive","5"]
