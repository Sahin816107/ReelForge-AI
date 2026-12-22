FROM python:3.12-slim-trixie
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg libgomp1 fonts-noto-core fonts-dejavu-core ca-certificates && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt .
RUN python -m pip install --disable-pip-version-check --no-cache-dir -r requirements.txt
RUN useradd --create-home --uid 10001 studio && mkdir -p /app/storage /cache && chown -R studio:studio /cache /app/storage
COPY . /app/
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 STORAGE=/app/storage HF_HOME=/cache
USER studio
EXPOSE 8000
CMD ["python","-m","uvicorn","backend.app:app","--host","0.0.0.0","--port","8000","--no-access-log"]
