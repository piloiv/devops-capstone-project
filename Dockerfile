FROM python:3.9-slim

# Set the working directory
WORKDIR /app

# Install Python dependencies
COPY requirements.txt ./
RUN python -m pip install --no-cache-dir -r requirements.txt

# Copy the application
COPY service/ ./service/

# Create a non-root user
RUN useradd --create-home theia && \
    chown -R theia:theia /app

# Switch to the non-root user
USER theia

# Expose the application port
EXPOSE 8080

# Start the application using Gunicorn
CMD ["gunicorn", "--bind=0.0.0.0:8080", "--log-level=info", "service:app"]
