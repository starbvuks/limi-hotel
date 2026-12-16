FROM python:3.13-alpine@sha256:b47659d21a60135f52f162f9a9234784dcef99bdbaf6cd57c8486bfd0eddb29d AS pilot
WORKDIR /app
COPY requirements.txt /tmp/runtime-requirements.txt
RUN pip install --no-cache-dir --only-binary=:all: --require-hashes -r /tmp/runtime-requirements.txt
COPY pilot.py worker.py agent_review.py database.py ./
COPY config /app/config
COPY wiki /app/wiki
ENV PYTHONUNBUFFERED=1
CMD ["python", "pilot.py"]
COPY commissioning/gateway.py /app/commissioning/gateway.py
COPY security/transport.py /app/security/transport.py

FROM pilot AS security
COPY security/requirements.txt /tmp/security-requirements.txt
RUN pip install --no-cache-dir --only-binary=:all: --require-hashes -r /tmp/security-requirements.txt
COPY security/identity.py security/audit.py security/bifrost.py security/registration.py /app/security/
COPY security/reviewer.py /app/security/
COPY security/demo_session.py security/software_passkey.py /app/security/

FROM pilot AS default
