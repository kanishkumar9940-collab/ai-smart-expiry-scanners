FROM python:3.13-slim
WORKDIR /app
ARG PRODUCT_DETECTOR_MODE=ocr_first
ARG PRODUCT_DETECTOR_MODEL=IDEA-Research/grounding-dino-tiny
ARG PRODUCT_DETECTOR_REVISION=a2bb814dd30d776dcf7e30523b00659f4f141c71
ENV PRODUCT_DETECTOR_MODE=${PRODUCT_DETECTOR_MODE} \
    PRODUCT_DETECTOR_MODEL=${PRODUCT_DETECTOR_MODEL} \
    PRODUCT_DETECTOR_REVISION=${PRODUCT_DETECTOR_REVISION} \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_DEFAULT_TIMEOUT=20 \
    PIP_RETRIES=2 \
    HF_HOME=/opt/huggingface \
    HF_HUB_CACHE=/opt/huggingface/hub \
    HF_HUB_OFFLINE=1 \
    TRANSFORMERS_OFFLINE=1 \
    HF_HUB_DISABLE_TELEMETRY=1
COPY pyproject.toml /tmp/pyproject.toml
RUN --mount=type=cache,target=/root/.cache/pip,sharing=locked \
    python -c "import os, tomllib; project=tomllib.load(open('/tmp/pyproject.toml', 'rb'))['project']; dependencies=project['dependencies'] + (project['optional-dependencies'].get('vision-cpu', []) if os.environ['PRODUCT_DETECTOR_MODE'] == 'grounding_dino' else []); print('\n'.join(dependencies))" > /tmp/requirements.txt && \
    if [ "$PRODUCT_DETECTOR_MODE" = "ocr_first" ]; then \
      pip install --retries 2 --timeout 20 --progress-bar on -r /tmp/requirements.txt; \
    elif [ "$PRODUCT_DETECTOR_MODE" = "grounding_dino" ]; then \
      pip install --retries 2 --timeout 20 --progress-bar on \
        --extra-index-url https://download.pytorch.org/whl/cpu -r /tmp/requirements.txt; \
    else \
      echo "Unsupported PRODUCT_DETECTOR_MODE: $PRODUCT_DETECTOR_MODE" >&2; exit 1; \
    fi
COPY . .
ENV PYTHONPATH=/app
RUN if [ "$PRODUCT_DETECTOR_MODE" = "grounding_dino" ]; then \
      HF_HUB_OFFLINE=0 python -c "import os; from huggingface_hub import snapshot_download; snapshot_download(repo_id=os.environ['PRODUCT_DETECTOR_MODEL'], revision=os.environ['PRODUCT_DETECTOR_REVISION'], cache_dir=os.environ['HF_HUB_CACHE'], allow_patterns=['added_tokens.json', 'config.json', 'model.safetensors', 'preprocessor_config.json', 'special_tokens_map.json', 'tokenizer.json', 'tokenizer_config.json', 'vocab.txt'])"; \
    fi
EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=5s --start-period=20s --retries=10 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/v1/health/ready', timeout=3)" || exit 1
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]

