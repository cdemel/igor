FROM python:3.10-slim

WORKDIR /app

RUN apt-get update && apt-get install -y build-essential curl && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
# If GPU is needed, CMAKE_ARGS would dynamically be set. Assuming CPU-only for now.
RUN CMAKE_ARGS="-DLLAMA_CUBLAS=off" pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 14159

CMD ["python", "server.py"]
