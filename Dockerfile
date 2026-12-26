FROM python:3.12-slim-bookworm
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY requirements.txt ./
ARG PIP_INDEX_URL=https://pypi.org/simple
RUN pip install -i "$PIP_INDEX_URL" --no-cache-dir --retries 3 -r requirements.txt 'gunicorn>=23,<27'
COPY app.py ./
COPY templates templates
COPY static static
USER 10001:10001
CMD ["gunicorn","-w","2","--threads","2","--timeout","35","--bind","0.0.0.0:8000","app:app"]
