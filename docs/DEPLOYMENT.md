# Production Deployment Notes

Before running KrishiMitra AI outside local Laragon development:

1. Set `APP_ENV=production` and `FLASK_DEBUG=0`.
2. Provide a cryptographically strong `SECRET_KEY` (64+ hex characters).
3. Use a dedicated non-root MySQL user with a strong `DB_PASSWORD` (the `ProductionConfig.validate()` guard rejects empty DB passwords or default secrets).
4. Serve behind a production WSGI server (e.g., Gunicorn or Waitress on Windows) behind HTTPS with HSTS enabled so `SESSION_COOKIE_SECURE=True` works correctly.
5. Configure Redis for `RATELIMIT_STORAGE_URI` (e.g., `redis://127.0.0.1:6379/0`) instead of `memory://`.
6. Run `flask db upgrade` during deployments and back up both MySQL and `instance/private_uploads/`.
