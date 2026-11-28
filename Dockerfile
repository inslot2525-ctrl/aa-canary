FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY canary ./canary
COPY experiment/thresholds.json ./experiment/thresholds.json
RUN useradd --create-home canary && mkdir -p results && chown canary results
USER canary
ENTRYPOINT ["python", "-u", "-m", "canary"]
CMD ["watch", "--every", "60"]
