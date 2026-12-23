web: sh -c "python -m backend.seed && gunicorn --worker-class eventlet -w 1 --bind 0.0.0.0:${PORT:-5000} backend.app:app"
simulator: python -m backend.workers.simulator_worker
ai_worker: python -m backend.workers.ai_worker
