FROM python:3.12-slim

WORKDIR /app
COPY . /app

CMD ["sh", "-c", "python3 -m unittest discover -s tests -v && python3 benchmark.py"]
