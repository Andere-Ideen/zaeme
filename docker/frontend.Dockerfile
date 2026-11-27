# Zäme web app: the Solid SPA built with Vite, served by Caddy, which also proxies /api to the backend.
# Build from the repository root:  docker build -f docker/frontend.Dockerfile .
# Pinned: exact versions and digests (update together: docs/HOSTING.md, "Updating the pins").

# The frontends of the modules developed outside Zäme (build argument MODULES_FILE, the same file as
# for the backend): installed with Zäme in a Python stage, which copies their TypeScript sources
# out. Without modules the folder stays empty and the app builds as before.
FROM python:3.13.18-slim-trixie@sha256:7249d5587b78209a006dc4a3b5340678f84ea729239193aa559962cd8c1fce50 AS modules
WORKDIR /app
COPY docker/constraints.txt ./
COPY backend/ backend/
ARG MODULES_FILE=docker/modules.none.txt
COPY ${MODULES_FILE} modules.txt
RUN pip install --no-cache-dir -c constraints.txt ./backend \
 && if grep -Eq '^[^#[:space:]]' modules.txt; then pip install --no-cache-dir --require-hashes --no-deps -r modules.txt; fi \
 && mkdir -p /out && zaeme modules frontend /out --all-installed

FROM node:24.22.3-alpine3.24@sha256:116b800c3754b440ee0aa3ed2f20f5bf3d99a554bfd9adeea09ea8017f6e85f5 AS build
WORKDIR /app
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
COPY --from=modules /out/src/modules/external/ ./src/modules/external/
# typecheck and translations too: a module whose frontend doesn't fit fails the image, not the browser
RUN npm run typecheck && npm run i18n && npm run build

FROM caddy:2.11.9-alpine@sha256:003a97808e781aa9f7e75cc2f43d34d461099031faf5e20faefb9f61126836f0
COPY frontend/Caddyfile /etc/caddy/Caddyfile
COPY --from=build /app/dist /srv
EXPOSE 80 443
