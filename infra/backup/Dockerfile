FROM restic/restic:0.19.1@sha256:136600b6ff6843d61d355f7f71f460a166429f35de6fd11b568fece3c9a4d510 AS restic

FROM postgres:18.6-bookworm

COPY --from=restic /usr/bin/restic /usr/local/bin/restic

RUN apt-get update \
    && apt-get install --no-install-recommends -y python3 python3-venv \
    && python3 -m venv /opt/backup-venv \
    && /opt/backup-venv/bin/pip install --no-cache-dir --upgrade \
        pip==26.2 \
        setuptools==83.0.0 \
    && /opt/backup-venv/bin/pip install --no-cache-dir \
        boto3==1.43.62 \
        botocore==1.43.78 \
        "psycopg[binary]==3.3.4" \
        s3transfer==0.19.2 \
        urllib3==2.7.0 \
    && rm -rf /var/lib/apt/lists/*

COPY infra/backup/backup_tool.py /opt/omaverstas/backup_tool.py

ENV PATH="/opt/backup-venv/bin:${PATH}" \
    PYTHONUNBUFFERED=1

ENTRYPOINT ["/opt/backup-venv/bin/python", "/opt/omaverstas/backup_tool.py"]
