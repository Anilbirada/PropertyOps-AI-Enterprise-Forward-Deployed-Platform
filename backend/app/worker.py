"""
PropertyOps AI — Production Background Worker & Scheduled Job Runner.
Handles queued/scheduled workflow executions and approval expiration sweeps
with bounded concurrency, retry handling, and graceful SIGTERM/SIGINT shutdown.
"""
import argparse
import logging
import signal
import sys
import time
from datetime import datetime, timezone

from .database.session import SessionLocal
from .models import ApprovalRequest, User, Workflow, WorkflowExecution
from .services.workflow_engine.runner import execute_workflow_sync

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("propertyops.worker")

_SHUTDOWN = False


def _handle_signal(signum, _frame):
    global _SHUTDOWN
    logger.info("Received signal %s — initiating graceful worker shutdown.", signum)
    _SHUTDOWN = True


def process_due_workflows_once() -> int:
    """Processes queued or due scheduled workflow executions with bounded batch size."""
    db = SessionLocal()
    processed = 0
    try:
        now = datetime.now(timezone.utc)
        due = (
            db.query(WorkflowExecution)
            .filter(
                (WorkflowExecution.status == "queued")
                | ((WorkflowExecution.status == "scheduled") & (WorkflowExecution.scheduled_for <= now))
            )
            .order_by(WorkflowExecution.id.asc())
            .limit(10)
            .all()
        )
        for ex in due:
            wf = db.query(Workflow).filter(Workflow.id == ex.workflow_id).first()
            user = (
                db.query(User)
                .filter(User.organization_id == ex.organization_id, User.is_active.is_(True))
                .order_by(User.id.asc())
                .first()
            )
            if wf and user:
                try:
                    execute_workflow_sync(db, wf, user, input_data=ex.input_json or {}, existing_execution=ex)
                    processed += 1
                except Exception as exc:
                    logger.error("Worker execution #%s failed: %s", ex.id, exc)
                    ex.status = "failed"
                    ex.error_message = str(exc)
                    db.commit()
    finally:
        db.close()
    return processed


def sweep_expired_approvals_once() -> int:
    """Marks overdue pending approvals as expired."""
    db = SessionLocal()
    expired_count = 0
    try:
        now = datetime.now(timezone.utc)
        overdue = (
            db.query(ApprovalRequest)
            .filter(
                ApprovalRequest.status.in_(["pending", "info_requested"]),
                ApprovalRequest.expires_at.isnot(None),
                ApprovalRequest.expires_at < now,
            )
            .all()
        )
        for req in overdue:
            req.status = "expired"
            expired_count += 1
        if expired_count:
            db.commit()
    finally:
        db.close()
    return expired_count


def main() -> int:
    parser = argparse.ArgumentParser(description="PropertyOps AI Worker / Scheduler")
    parser.add_argument("--mode", choices=["worker", "scheduler"], default="worker")
    parser.add_argument("--interval", type=int, default=15)
    parser.add_argument("--once", action="store_true", help="Run one cycle and exit (for testing/cron)")
    args = parser.parse_args()

    signal.signal(signal.SIGTERM, _handle_signal)
    signal.signal(signal.SIGINT, _handle_signal)

    logger.info("Starting PropertyOps AI %s (interval=%ss)", args.mode, args.interval)
    while not _SHUTDOWN:
        if args.mode == "worker":
            n = process_due_workflows_once()
            if n:
                logger.info("Processed %s queued/scheduled workflow execution(s).", n)
        else:
            exp = sweep_expired_approvals_once()
            due = process_due_workflows_once()
            if exp or due:
                logger.info("Scheduler tick: expired_approvals=%s, due_workflows=%s", exp, due)
        if args.once:
            break
        time.sleep(args.interval)

    logger.info("PropertyOps AI %s stopped cleanly.", args.mode)
    return 0


if __name__ == "__main__":
    sys.exit(main())
