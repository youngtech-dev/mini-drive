# ---------- IMPORTS ---------- #

import time
import os

from sqlalchemy import select
from flask import current_app

from app.models import db, DeletionTask

# ---------- TASKS ---------- #

def db_queue_consumer(app):
    """Loops infinitely, polling the database for pending deletion jobs."""

    with app.app_context():
        app.logger.info("Database background deletion consumer thread started.")

        while True:
            try:
                stmt = (
                    select(DeletionTask)
                    .where(DeletionTask.status == "pending")
                    .order_by(DeletionTask.id)
                )
                task = db.session.scalars(stmt).first()

                if task:
                    task.status = "processing"
                    db.session.commit()

                    app.logger.info(f"Found pending DeletionTask ID: {task.id} for file: {task.file}")

                    UPLOAD_DIR = current_app.config["UPLOAD_FOLDER"]
                    target_path = UPLOAD_DIR / task.file

                    if os.path.exists(target_path):
                        os.remove(target_path)
                        app.logger.info(f"Successfully deleted disk file: {target_path}")
                    else:
                        app.logger.warning(f"File not found on disk during deletion task: {target_path}")

                    db.session.delete(task)
                    db.session.commit()
                    app.logger.info(f"Successfully completed and cleared DeletionTask ID: {task.id}")

                else:
                    time.sleep(2)

            except Exception as e:
                db.session.rollback()
                app.logger.error(f"Error encountered in background deletion consumer: {str(e)}", exc_info=True)
                time.sleep(5)
