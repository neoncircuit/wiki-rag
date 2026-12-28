FROM python:3.12-slim

WORKDIR /app

COPY apps/backend-py/requirements.txt /app/apps/backend-py/requirements.txt
RUN pip install --no-cache-dir -r /app/apps/backend-py/requirements.txt

COPY apps/backend-py /app/apps/backend-py

RUN mkdir -p \
    /app/data/cache \
    /app/data/chroma \
    /app/data/logs \
    /app/data/bm25 \
    /app/data/feedback \
    /app/data/eval \
    /app/data/eval/results

ENV PYTHONPATH=/app/apps/backend-py
EXPOSE 8000

# Default process is the FastAPI health API. Run the Click CLI by overriding
# the command, for example:
#   docker compose run --rm wiki-rag python apps/backend-py/main.py list
CMD ["python", "-m", "uvicorn", "api:app", "--app-dir", "apps/backend-py", "--host", "0.0.0.0", "--port", "8000"]
