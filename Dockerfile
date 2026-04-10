FROM python:3.11-slim

WORKDIR /app

COPY api ./api
COPY worker ./worker
COPY shared ./shared
COPY onprem ./onprem
COPY data ./data
COPY pyproject.toml .

RUN pip install --no-cache-dir .

CMD ["python", "-m", "worker.main"]
