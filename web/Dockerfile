# syntax=docker/dockerfile:1
# The gateway image: nginx with our config, and the React UI built and baked in (build context: web/).

# ---- Stage 1: build the UI ----------------------------------------------------------------------
# Node is needed only to BUILD the UI (TypeScript + JSX -> plain JS/CSS files). None of it reaches
# the final image: nginx serves the built files, and no Node runs in production.
FROM node:24-alpine AS ui
WORKDIR /ui
# The lock file first, on its own: this layer (the slow "npm ci") is reused until a package changes.
COPY ui/package.json ui/package-lock.json ./
# npm ci installs EXACTLY what package-lock.json says (unlike npm install, it never updates it).
RUN --mount=type=cache,target=/root/.npm npm ci --no-audit --no-fund
COPY ui/ ./
# Type-checks, then writes dist/: index.html + assets/index-<hash>.js and .css.
RUN npm run build

# ---- Stage 2: nginx -----------------------------------------------------------------------------
FROM nginx:1.27-alpine
# openssl hashes the admin password at start-up (40-admin-password.sh). The Alpine nginx image
# does not include it.
RUN apk add --no-cache openssl
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY security-headers.conf /etc/nginx/snippets/security-headers.conf
COPY admin-ok.json /usr/share/nginx/admin/ok.json
COPY --chmod=0755 40-admin-password.sh /docker-entrypoint.d/40-admin-password.sh
COPY --from=ui /ui/dist/ /usr/share/nginx/html/
HEALTHCHECK --interval=10s --timeout=3s --retries=5 \
    CMD wget -q -O /dev/null http://127.0.0.1/healthz || exit 1
