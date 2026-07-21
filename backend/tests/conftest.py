import os

# Ensure predictable settings for unit tests (no external services required)
os.environ.setdefault("AUTH_SECRET", "unit-test-secret-0123456789abcdef0123456789abcdef")
