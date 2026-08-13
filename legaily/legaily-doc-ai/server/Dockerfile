FROM python:3.11-slim

WORKDIR /app

RUN apt-get update && apt-get install -y \
    tesseract-ocr \
    libtesseract-dev \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --upgrade pip && for i in 1 2 3 4 5; do if pip install --default-timeout=2000 -r requirements.txt; then exit 0; fi; sleep 5; done; exit 1

COPY . .

# Environment variables
ENV PYTHONPATH=/app
ENV HOST=0.0.0.0
ENV PORT=8000

CMD ["python", "run.py"]
