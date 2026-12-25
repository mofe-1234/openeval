FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml .
COPY src/ src/
RUN pip install --no-cache-dir . && useradd --create-home app && mkdir /app/data && chown app:app /app/data
USER app
ENV DATABASE_PATH=/app/data/openeval.sqlite3
CMD ["uvicorn", "openeval.api:app", "--host", "0.0.0.0", "--port", "8000"]
