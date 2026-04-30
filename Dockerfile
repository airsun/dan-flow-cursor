FROM python:3.12.12-slim

WORKDIR /app

COPY pyproject.toml .
COPY danflow/ ./danflow/
COPY session-hub.html ./static/index.html

RUN pip install --no-cache-dir .

ENV STATIC_HTML_PATH=/app/static/index.html

CMD ["danflow", "serve", "--host", "0.0.0.0", "--port", "8000"]
