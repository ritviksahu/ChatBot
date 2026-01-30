
FROM python:3.9-slim

WORKDIR /app

RUN pip install redis bcrypt

COPY server.py .
COPY server.crt .
COPY server.key .

CMD ["python", "server.py"]