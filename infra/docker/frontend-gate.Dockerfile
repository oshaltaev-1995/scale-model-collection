FROM node:24.19.0-bookworm@sha256:4196d66a565c6f195728d9952f161f4adfe2ad753052a08b7ec7f1c5a6bda42b

WORKDIR /workspace/frontend

COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci && \
    npx playwright install --with-deps chromium && \
    npm cache clean --force && \
    rm -rf /var/lib/apt/lists/*

COPY frontend/ ./
COPY infra/proxy/security-headers.conf /workspace/infra/proxy/security-headers.conf

ENV CI=1

CMD ["npm", "run", "test:e2e"]
