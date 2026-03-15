FROM python:3.12-slim

WORKDIR /app

# Install dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY . .

# Expose ports: 8000 (API) and 8501 (Streamlit)
EXPOSE 8000 8501

# Default: run the backend API
CMD ["uvicorn", "backend.app:app", "--host", "0.0.0.0", "--port", "8000"]
