FROM python:3.12-slim

RUN apt-get update \
 && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-fra \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY docextract ./docextract

EXPOSE 8000
CMD ["uvicorn", "docextract.api:app", "--host", "0.0.0.0", "--port", "8000"]
