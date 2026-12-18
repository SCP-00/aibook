FROM python:3.11-slim
WORKDIR /app
COPY studio/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY studio/*.py ./
COPY studio/importers/*.py ./importers/
COPY studio/seed ./seed/
ENV STUDIO_DATA_DIR=/data
CMD ["python", "-m", "uvicorn", "server:app", "--host", "0.0.0.0", "--port", "8787"]
