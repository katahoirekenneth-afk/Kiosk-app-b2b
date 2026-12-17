# Rubik's Tensor Lab data API. Build: docker build -t tensorlab-api .   Run: docker run -p 8000:8000 tensorlab-api
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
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
CMD ["uvicorn", "api.app:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers"]
