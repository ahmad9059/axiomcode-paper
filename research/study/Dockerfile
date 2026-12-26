# Reproducible environment for the harness-audit replay study.
#
#   make docker-study
#
# The container has no model access and makes no network calls: it replays the
# committed corpus, runs the tests, and regenerates every table, figure source,
# and number in the paper.
FROM python:3.14-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/research/study/src

WORKDIR /research/study

COPY requirements.lock ./
RUN pip install --no-cache-dir -r requirements.lock

COPY src ./src
COPY scripts ./scripts
COPY tests ./tests

CMD ["sh", "-c", "python -m pytest tests -q -p no:cacheprovider && python scripts/01_run.py && python scripts/02_analyze.py && python scripts/05_extended.py && python scripts/03_figures.py && python scripts/06_extended_tables.py && python scripts/08_gate.py && python scripts/09_iid.py && python scripts/10_calibration.py && python scripts/11_alternatives.py && python scripts/04_numbers.py && python scripts/07_validate.py"]
