# One container for the whole app: the built front end is served by the backend.
# Works on Hugging Face Spaces (Docker SDK), Render and any host that runs a container.

FROM node:20-slim AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 && rm -rf /var/lib/apt/lists/*
RUN useradd -m -u 1000 app
WORKDIR /home/app/backend
COPY backend/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY --chown=app backend/ ./
COPY --from=web --chown=app /web/dist /home/app/frontend/dist
# Make the stand-in only if the team's model files were not copied in
RUN [ -f artifacts/readmission_model_v1.joblib ] || python -m devtools.make_standin --out artifacts
RUN mkdir -p data && chown -R app /home/app
USER app

# Served over HTTPS by the host. Quick sign-in stays on so an audience can switch roles with one click.
# Set RSIM_QUICK_SIGNIN=0 to require passwords, and RSIM_DEMO_PASSWORD to replace the published one.
ENV RSIM_COOKIE_SECURE=1 RSIM_QUICK_SIGNIN=1 RSIM_FRONTEND_DIST=/home/app/frontend/dist PORT=7860
EXPOSE 7860
CMD ["sh", "-c", "python -m uvicorn app.main:create_app --factory --host 0.0.0.0 --port ${PORT}"]
