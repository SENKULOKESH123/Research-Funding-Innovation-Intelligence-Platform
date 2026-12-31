FROM python:3.12-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app
COPY frontend ./frontend
COPY tests ./tests
COPY docs/data ./docs/data

ENV DATABASE_URL=sqlite:///./research_funding.db
ENV SEED_ON_START=1
EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
