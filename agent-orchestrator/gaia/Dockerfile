# Stage 1: Build dependencies
FROM python:3.11-slim@sha256:e529028263dbe6910a2d96f7d2b8f5266385e917fd45d286ef166977c094a51e AS builder

WORKDIR /app

COPY gaia/requirements.lock .
RUN pip install --no-cache-dir --prefix=/install --require-hashes -r requirements.lock

# Stage 2: Final minimal image
# Use Google Distroless Python image for strict hardening (no bash/sh, no package manager)
FROM gcr.io/distroless/python3-debian12:nonroot@sha256:0f8ca62dea61023c1fe02e445bd154ee02b2d97aec377f965ae3c641ec838e61

WORKDIR /app

# Copy dependencies and source code
COPY --from=builder /install /usr/local
COPY gaia/main.py .
COPY gaia/diagnosis.py gaia/diagnosis_cli.py gaia/http_flood.py gaia/low_cpu.py gaia/cpu_rule.py gaia/ingress_log.py gaia/sqli_log.py gaia/dashboard.py gaia/dashboard.html /gaia/
COPY event_pipeline /event_pipeline

# Configure python path to find copied site-packages
ENV PYTHONPATH=/usr/local/lib/python3.11/site-packages
ENV PYTHONUNBUFFERED=1

EXPOSE 8000

# Start application directly via python interpreter (no shell execution)
ENTRYPOINT ["/usr/bin/python3", "-m", "uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]

