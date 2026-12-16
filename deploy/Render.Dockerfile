FROM node:22-slim AS web
WORKDIR /web
COPY app/web/package*.json ./
RUN npm ci
COPY app/web/ ./
RUN npm run build

FROM python:3.12-slim
WORKDIR /srv
COPY pyproject.toml ./
RUN python - <<'PYTHON'
import subprocess, tomllib
with open("pyproject.toml", "rb") as file:
    project = tomllib.load(file)["project"]
extras = project["optional-dependencies"]
subprocess.run(["pip", "install", "--no-cache-dir", *project["dependencies"],
                *extras["course"], *extras["whatsapp"]], check=True)
PYTHON
RUN useradd -m -u 1000 rahbar && mkdir .cache && chown rahbar .cache
COPY app/server/rahbar/ app/server/rahbar/
COPY --from=web /web/.cache/dist/ app/web/.cache/dist/
ENV PYTHONPATH=/srv/app/server PYTHONUNBUFFERED=1 OPENBLAS_NUM_THREADS=1 MALLOC_ARENA_MAX=2 RAHBAR_TUTOR_MODE=course
USER rahbar
CMD ["python", "-m", "rahbar.whatsapp"]
