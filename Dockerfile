FROM python:3.14-slim
WORKDIR /app
COPY requirements.txt .
RUN --mount=type=secret,id=ca,target=/run/secrets/ca.pem if [ -f /run/secrets/ca.pem ]; then export PIP_CERT=/run/secrets/ca.pem; fi; pip install --no-cache-dir -r requirements.txt && useradd --create-home pyatak && mkdir state && chown pyatak state
COPY --chown=pyatak:pyatak bot bot
COPY --chown=pyatak:pyatak data data
USER pyatak
ENV PYATAK_READY_FILE=/tmp/pyatak-ready
CMD ["python", "-u", "-m", "bot"]
