FROM python:3.12-slim

RUN apt-get update && apt-get install -y --no-install-recommends \
    tesseract-ocr \
    tesseract-ocr-ben \
    libgl1 \
    libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY mark303 /app/mark303

RUN pip install --no-cache-dir /app/mark303

WORKDIR /data
ENTRYPOINT ["m303"]
