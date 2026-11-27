# Zäme worker: background jobs (git push, housekeeping) on the same /data volume as the API.
# Build from the repository root:  docker build -f docker/worker.Dockerfile .
# Pinned: exact version and digest (update both together: docs/HOSTING.md, "Updating the pins").
FROM python:3.13.18-slim-trixie@sha256:7249d5587b78209a006dc4a3b5340678f84ea729239193aa559962cd8c1fce50

RUN apt-get update \
 && apt-get install -y --no-install-recommends git openssh-client \
 && rm -rf /var/lib/apt/lists/* \
 && useradd --uid 1000 --create-home zaeme \
 && mkdir /data /config && chown zaeme:zaeme /data

WORKDIR /app
COPY docker/constraints.txt ./
COPY backend/ backend/
COPY worker/ worker/
# the exact versions the tests ran with (scripts/pin-python.py)
RUN pip install --no-cache-dir -c constraints.txt ./backend ./worker
# modules developed outside Zäme (docs/MODULES-AUTHORS.md): pinned with hashes, without pulling in
# anything unhashed; pip check fails the build when one of their dependencies is missing
ARG MODULES_FILE=docker/modules.none.txt
COPY ${MODULES_FILE} modules.txt
RUN if grep -Eq '^[^#[:space:]]' modules.txt; then \
      pip install --no-cache-dir --require-hashes --no-deps -r modules.txt && pip check; fi

USER zaeme
ENV ZAEME_DATA_DIR=/data \
    ZAEME_CONFIG=/config/zaeme.yaml \
    PYTHONUNBUFFERED=1
VOLUME /data
CMD ["zaeme-worker"]
