FROM node:24.19.0-alpine AS frontend-build

WORKDIR /app
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM nginx:1.30.9-alpine-slim@sha256:2192246648c6f5e77d39051cc572201eca0eb006a4bad0347eeab4768415b682

RUN apk upgrade --no-cache

COPY infra/proxy/nginx.conf /etc/nginx/nginx.conf
COPY infra/proxy/default.conf.template /etc/nginx/templates/default.conf.template
COPY infra/proxy/proxy-headers.conf /etc/nginx/proxy-headers.conf
COPY infra/proxy/security-headers.conf /etc/nginx/security-headers.conf
COPY infra/proxy/15-validate-edge-env.sh /docker-entrypoint.d/15-validate-edge-env.sh
RUN chmod +x /docker-entrypoint.d/15-validate-edge-env.sh
COPY --from=frontend-build /app/dist/scale-model-collection/browser/ /usr/share/nginx/html/

EXPOSE 8080 8443
