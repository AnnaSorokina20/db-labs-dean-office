FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY lab5.py reports.py check.py schema.sql data.sql ./
COPY views views
COPY static static
USER 1000
CMD ["gunicorn","--bind","0.0.0.0:8000","--workers","2","lab5:app"]
