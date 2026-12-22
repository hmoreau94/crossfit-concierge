FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml ./
COPY concierge ./concierge
COPY web ./web
RUN pip install --no-cache-dir .
ENV CONCIERGE_DATA=/data
EXPOSE 8099
CMD ["uvicorn", "concierge.main:app", "--host", "0.0.0.0", "--port", "8099"]
