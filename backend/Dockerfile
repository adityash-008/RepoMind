FROM python:3.14-slim
WORKDIR /srv/repomind
COPY pyproject.toml .
COPY app ./app
RUN pip install --no-cache-dir . && useradd --system repomind
USER repomind
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]
