FROM python:3.12-slim

WORKDIR /app
COPY runtime-lite /app/runtime-lite
COPY specs /app/specs
COPY data /app/data

ENV PYTHONUNBUFFERED=1
ENV OPERATION_MODE=copilot

CMD ["python3", "runtime-lite/app.py"]
