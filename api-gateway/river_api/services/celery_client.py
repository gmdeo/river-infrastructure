from celery import Celery

celery_app = Celery(
    "river_gateway",
    broker="redis://localhost:6379/0",
    backend="redis://localhost:6379/1",
)


def enqueue_analysis(job_id: str):
    celery_app.send_task("river_worker.run_analysis", args=[job_id])
