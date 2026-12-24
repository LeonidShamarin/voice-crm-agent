# The service with its own Chromium. Give the container a limit: docker run --memory 1g
FROM python:3.12-slim
WORKDIR /app
COPY certs/ /usr/local/share/ca-certificates/
RUN if ls /usr/local/share/ca-certificates/*.crt >/dev/null 2>&1; then \
      cat /usr/local/share/ca-certificates/*.crt >> /etc/ssl/certs/ca-certificates.crt; fi
ENV PIP_CERT=/etc/ssl/certs/ca-certificates.crt \
    NODE_EXTRA_CA_CERTS=/etc/ssl/certs/ca-certificates.crt \
    SSL_CERT_FILE=/etc/ssl/certs/ca-certificates.crt \
    PLAYWRIGHT_BROWSERS_PATH=/opt/browsers
COPY requirements.txt .
RUN apt-get update && apt-get install -y --no-install-recommends libatomic1 \
    && pip install --no-cache-dir -r requirements.txt \
    && playwright install --with-deps --no-shell chromium \
    && rm -rf /var/lib/apt/lists/* && useradd --create-home agent
COPY main.py ./
COPY src src
COPY web web
COPY profiles profiles
USER agent
# The public EspoCRM demo works without any setup. For your own CRM set PROFILE and ESPO_*.
ENV HOST=0.0.0.0 PORT=7860 PROFILE=public_demo
EXPOSE 7860
HEALTHCHECK --start-period=45s --interval=30s --timeout=5s \
    CMD python -c "import os,urllib.request as u;u.urlopen(f'http://localhost:{os.environ[\"PORT\"]}/health',timeout=4)"
CMD ["python", "main.py"]
