FROM python:3.12-slim
ARG EXTRAS=api,llm,elasticsearch
WORKDIR /app
COPY pyproject.toml README.md ./
COPY src ./src
RUN pip install --no-cache-dir ".[${EXTRAS}]" && useradd --uid 10001 --create-home rag
COPY examples ./examples
RUN mkdir -p /data && chown -R rag:rag /app /data
USER rag
ENV LITELLM_LOCAL_MODEL_COST_MAP=True
EXPOSE 8000
ENTRYPOINT ["rag"]
CMD ["--config", "/config/rag.yaml", "serve"]
