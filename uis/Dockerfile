# Nexova UI for development: the public website (port 3000) and the backoffice (port 3001)
# in one container, both with `next dev` hot reloading.
#
# Built from the repository root so the image can include packages/shared:
#   docker build -f uis/Dockerfile .
# docker compose does this for you (see docker-compose.yml).

FROM node:22-alpine

# Same folder layout as the repository: both apps depend on file:../../packages/shared.
WORKDIR /repo
COPY packages/shared /repo/packages/shared

# Dependencies first, separately for each app, so they are cached until a lockfile changes.
COPY uis/website/package.json uis/website/package-lock.json /repo/uis/website/
RUN cd /repo/uis/website && npm ci --no-audit --no-fund
COPY uis/backoffice/package.json uis/backoffice/package-lock.json /repo/uis/backoffice/
RUN cd /repo/uis/backoffice && npm ci --no-audit --no-fund

COPY uis/website /repo/uis/website
COPY uis/backoffice /repo/uis/backoffice
COPY uis/start.sh /repo/uis/start.sh
RUN chmod +x /repo/uis/start.sh

ENV NEXT_TELEMETRY_DISABLED=1
EXPOSE 3000 3001

CMD ["/repo/uis/start.sh"]
