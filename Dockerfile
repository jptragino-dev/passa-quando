FROM node:24-alpine AS site
WORKDIR /site
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.13-slim
WORKDIR /app
COPY backend/ backend/
RUN pip install --no-cache-dir -e ./backend && useradd app && chown app /app
COPY --from=site /site/dist frontend/dist
USER app
WORKDIR /app/backend
EXPOSE 8000
CMD ["uvicorn", "passaquando.api:app", "--host", "0.0.0.0", "--port", "8000"]
