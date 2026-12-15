FROM python:3.13-alpine@sha256:b47659d21a60135f52f162f9a9234784dcef99bdbaf6cd57c8486bfd0eddb29d
WORKDIR /app
COPY pilot.py worker.py ./
COPY config /app/config
COPY wiki /app/wiki
ENV PYTHONUNBUFFERED=1
CMD ["python", "pilot.py"]
COPY commissioning/gateway.py /app/commissioning/gateway.py
