FROM python:3.12-slim
WORKDIR /app
COPY era835_mcp_http.py /app/era835_mcp_http.py
USER nobody
EXPOSE 8089
CMD ["python3", "-u", "/app/era835_mcp_http.py"]
