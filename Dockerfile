FROM node:22-slim AS frontend
WORKDIR /workspace
COPY package.json package-lock.json tsconfig.json vitest.config.ts vitest.setup.ts ./
COPY apps apps
COPY packages packages
RUN npm ci --ignore-scripts && npm run build

FROM python:3.12-slim
WORKDIR /app
RUN apt-get update \
    && apt-get install -y --no-install-recommends nginx \
    && rm -rf /var/lib/apt/lists/*
COPY backend/requirements.txt backend/
RUN pip install --no-cache-dir -r backend/requirements.txt
COPY backend/pyproject.toml backend/
COPY backend/app backend/app
COPY backend/migrations backend/migrations
COPY --from=frontend /workspace/apps/player/dist /app/frontend/player
COPY --from=frontend /workspace/apps/admin/dist /app/frontend/admin
COPY rootfs/etc/nginx/nginx.conf /etc/nginx/nginx.conf
RUN touch /etc/nginx/realip.conf /etc/nginx/trusted_geo.conf
EXPOSE 8000 8001
COPY start.sh /app/start.sh
RUN chmod +x /app/start.sh

CMD ["/bin/bash", "/app/start.sh"]