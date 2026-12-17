# Rubik's Tensor Lab data API. Build: docker build -t tensorlab-api .   Run: docker run -p 8000:8000 tensorlab-api
# Listens on $PORT when the platform sets it (Cloud Run sets 8080), otherwise on 8000.
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PORT=8000
WORKDIR /app
COPY api/requirements.txt api/requirements.txt
RUN pip install --no-cache-dir -r api/requirements.txt
COPY backend backend
COPY data data
COPY ledger ledger
COPY api api
RUN useradd --create-home --uid 10001 app && python3 backend/tl.py validate
USER app
EXPOSE 8000
CMD ["sh", "-c", "exec uvicorn api.app:app --host 0.0.0.0 --port \"${PORT}\" --proxy-headers --forwarded-allow-ips '*'"]
