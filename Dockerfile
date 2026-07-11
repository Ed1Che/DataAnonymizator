# DataAnonymizator — containerized pipeline run.
# Build:  docker build -t dataanonymizator .
# Run:    docker run --rm -e HASH_SALT=$(openssl rand -hex 32) \
#             -v "$PWD/data:/app/data" -v "$PWD/logs:/app/logs" dataanonymizator
FROM python:3.12-slim

# Run as a non-root user: the pipeline needs no privileges.
RUN useradd --create-home --uid 10001 anonymizer
WORKDIR /app

COPY requirements.txt pyproject.toml README.md LICENSE alembic.ini ./
COPY src/ src/
COPY config/ config/
COPY database/ database/
COPY data/dictionaries/ data/dictionaries/

RUN pip install --no-cache-dir -r requirements.txt && pip install --no-cache-dir .

RUN mkdir -p data/raw data/processed data/output logs \
    && chown -R anonymizer:anonymizer /app
USER anonymizer

# Seed synthetic data, then run the full pipeline.
CMD ["sh", "-c", "dataanonymizator seed && dataanonymizator run && dataanonymizator report"]
