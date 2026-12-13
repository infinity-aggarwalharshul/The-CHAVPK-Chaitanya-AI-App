FROM python:3.12-slim

WORKDIR /app

COPY server.py index.html problem_solver.js LICENSE README.md ./
COPY assets ./assets
COPY docs ./docs
COPY tests ./tests

ENV HOST=0.0.0.0
ENV PORT=8000
ENV CHAVPK_DB_PATH=/data/chavpk_auth.db

RUN mkdir -p /data

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=5s --retries=3 \
  CMD python -c "import os, urllib.request; urllib.request.urlopen(f'http://127.0.0.1:{os.environ.get(\"PORT\",\"8000\")}/api/v1/health')" || exit 1

CMD ["sh", "-c", "python server.py --host 0.0.0.0 --port ${PORT:-8000} --db ${CHAVPK_DB_PATH:-/data/chavpk_auth.db}"]
