# ---- Stage 1: Build dependencies ----
FROM python:3.11-slim@sha256:e529028263dbe6910a2d96f7d2b8f5266385e917fd45d286ef166977c094a51e AS builder

WORKDIR /app

COPY hephaestus/requirements.lock .
RUN pip install --no-cache-dir --prefix=/install --require-hashes -r requirements.lock

# ---- Stage 2: Runtime ----
# Use Google Distroless Python image for strict hardening (no bash/sh, no package manager)
FROM gcr.io/distroless/python3-debian12:nonroot@sha256:0f8ca62dea61023c1fe02e445bd154ee02b2d97aec377f965ae3c641ec838e61

WORKDIR /app

# Copy dependencies and source code
COPY --from=builder /install /usr/local
COPY hephaestus/main.py .
COPY hephaestus/command_guard.py /hephaestus/command_guard.py
# Prepared components only; this does not enable production execution.
COPY hephaestus/sqli_containment.py /hephaestus/sqli_containment.py
COPY hephaestus/sqli_action_state.py /hephaestus/sqli_action_state.py
# Each runs only as its own process, from /: python3 -m hephaestus.workload --config <file>, or hephaestus.http_containment.
# The service never starts them. Each needs ZD_ENFORCER_STATE_FILE on its own persistent volume, one replica, strategy Recreate.
COPY hephaestus/enforcer.py hephaestus/http_containment.py hephaestus/workload.py /hephaestus/
# Decisions by a model, also its own process: python3 -m hephaestus.llm_decider --config <file>. Needs ZD_LLM_STATE_FILE on its
# own volume, one replica, the decision_llm key and OPENAI_API_KEY. The service holds neither.
COPY hephaestus/llm_decider.py /hephaestus/
# Explicit functional entrypoint; no automatic activation by the service.
COPY hephaestus/recovery.py /hephaestus/recovery.py
COPY nemesis/command_guard.py /nemesis/command_guard.py
COPY event_pipeline /event_pipeline

# Configure python path to find copied site-packages
ENV PYTHONPATH=/usr/local/lib/python3.11/site-packages
ENV PYTHONUNBUFFERED=1

EXPOSE 8000

# Start application directly via python interpreter (no shell execution)
ENTRYPOINT ["/usr/bin/python3", "-m", "uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]

