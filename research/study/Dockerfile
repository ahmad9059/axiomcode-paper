# Reproducible environment for the harness-audit replay study.
#
#   docker build -t harness-audit research/study
#   docker run --rm -v "$PWD/research/data:/work/data" harness-audit
#
# The container has no model access and makes no network calls: it reads the
# corpus that was derived from the pinned SWE-bench archive and replays it.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /research/study

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY src ./src
COPY scripts ./scripts

# Default: rebuild every derived table and figure source from the corpus.
CMD ["sh", "-c", "python scripts/01_run.py && python scripts/02_analyze.py && python scripts/05_extended.py && python scripts/03_figures.py && python scripts/06_extended_tables.py && python scripts/04_numbers.py"]
