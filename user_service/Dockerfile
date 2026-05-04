FROM python:3.10-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .
# Expose port (will be overridden in docker-compose)
EXPOSE 8000 

CMD ["gunicorn", "core.wsgi:application", "--bind", "0.0.0.0:8000"]