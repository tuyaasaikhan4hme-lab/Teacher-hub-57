FROM python:3.13-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
ENV HOST=0.0.0.0 PORT=8001 SMART_HUB_DB=/data/smart_teacher_hub.sqlite3 SMART_HUB_OCR=off PYTHONUNBUFFERED=1
EXPOSE 8001
CMD ["python", "server.py"]
