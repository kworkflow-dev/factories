FROM python:3.13-slim
COPY requirements.txt pager.py /app/
RUN pip install --no-cache-dir -r /app/requirements.txt
USER 65534
CMD ["python", "/app/pager.py"]
