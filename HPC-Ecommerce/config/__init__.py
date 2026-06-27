# Make the Celery app available as soon as Django starts so that shared_task
# decorators across the project register against it.
from .celery import app as celery_app

__all__ = ("celery_app",)
