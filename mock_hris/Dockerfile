FROM python:3.12-slim

WORKDIR /app

RUN pip install --no-cache-dir fastapi==0.115.5 uvicorn[standard]==0.32.1

COPY mock_hris/server.py /app/server.py
COPY client/hris-data/employees.json /app/client/hris-data/employees.json

EXPOSE 8080

CMD ["uvicorn", "server:app", "--host", "0.0.0.0", "--port", "8080"]
