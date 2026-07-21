from celery import Celery

# Import every model module so SQLAlchemy metadata is complete in worker
# processes (FK targets like notes.workspace_id -> workspaces.id must resolve).
import app.core.models  # noqa: F401, E402
import app.modules.agents.models  # noqa: F401, E402
import app.modules.chat.models  # noqa: F401, E402
import app.modules.enrichment.models  # noqa: F401, E402
import app.modules.identity.models  # noqa: F401, E402
import app.modules.ingestion.models  # noqa: F401, E402
import app.modules.notes.models  # noqa: F401, E402
from app.core.config import get_settings
from app.core.logging import configure_logging

configure_logging()

celery_app = Celery(
    "cortex",
    broker=get_settings().redis_url,
    include=["app.modules.ingestion.pipeline", "app.modules.enrichment.tasks"],
)

celery_app.conf.update(
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    task_reject_on_worker_lost=True,
    broker_connection_retry_on_startup=True,
    task_default_queue="capture",
    # Capture (extract/clean, seconds) and AI (LLM inference, minutes on CPU)
    # run on separate queues so slow enrichment can never starve ingestion —
    # "capture never blocks on AI" needs isolation at the queue level too.
    task_routes={
        "ingestion.*": {"queue": "capture"},
        "enrichment.*": {"queue": "ai"},
    },
)
