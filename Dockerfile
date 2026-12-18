FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml /app/
COPY upaps/ /app/upaps/
RUN pip install --no-cache-dir '.[postgres,interop]' && mkdir /data && chown 10001:10001 /data
USER 10001:10001
ENV PYTHONUNBUFFERED=1 UPAPS_BIND=0.0.0.0 UPAPS_PORT=8080
EXPOSE 8080
CMD ["python", "-m", "upaps.dashboard"]
