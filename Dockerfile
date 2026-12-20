FROM node:22-slim@sha256:bb1bfa8eeb0ecbb463fc52f1b689d147b73f53cc57ab6cf0d22eb27504e27070 AS frontend
WORKDIR /workspace
COPY package.json package-lock.json tsconfig.json vitest.config.ts vitest.setup.ts ./
COPY apps apps
COPY packages packages
RUN npm ci --ignore-scripts && npm run build && npm run build:card

FROM python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016
WORKDIR /app
RUN apt-get update \
    && apt-get install -y --no-install-recommends nginx util-linux \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --system --user-group --no-create-home --shell /usr/sbin/nologin guestplayer
COPY backend/requirements.txt backend/
RUN pip install --no-cache-dir --require-hashes --only-binary=:all: -r backend/requirements.txt
RUN groupadd --system guestplayer-db \
    && usermod --append --groups guestplayer-db guestplayer \
    && useradd --system --user-group --groups guestplayer-db --no-create-home --shell /usr/sbin/nologin guestplayer-admin
COPY backend/pyproject.toml backend/
COPY backend/app backend/app
COPY backend/migrations backend/migrations
COPY --from=frontend /workspace/apps/player/dist /app/frontend/player
COPY --from=frontend /workspace/apps/admin/dist /app/frontend/admin
COPY --from=frontend /workspace/dist/dashboard /app/frontend/dashboard
COPY rootfs/etc/nginx/nginx.conf /etc/nginx/nginx.conf
RUN touch /etc/nginx/realip.conf /etc/nginx/trusted_geo.conf /etc/nginx/dashboard_key.conf
EXPOSE 8000 8001
COPY start.sh /app/start.sh
RUN chmod +x /app/start.sh

CMD ["/bin/bash", "/app/start.sh"]