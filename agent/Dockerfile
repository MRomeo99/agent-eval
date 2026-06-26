FROM python:3.11-slim

WORKDIR /app

COPY pyproject.toml .
RUN pip install -e ".[dev]" --no-cache-dir

COPY . .

EXPOSE 8002
CMD ["python", "-m", "agent.mock_agent"]
