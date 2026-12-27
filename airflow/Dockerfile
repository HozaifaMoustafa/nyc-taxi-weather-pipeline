# Airflow, plus the pipeline's own packages in a separate environment.
# Apart on purpose: Airflow and dbt each pin many packages, and together they clash.
FROM apache/airflow:3.4.1-python3.12

COPY requirements.txt /tmp/requirements.txt
RUN python -m venv /home/airflow/pipeline \
 && /home/airflow/pipeline/bin/pip install --no-cache-dir -r /tmp/requirements.txt

COPY airflow/start.sh /start.sh
CMD ["bash", "/start.sh"]
