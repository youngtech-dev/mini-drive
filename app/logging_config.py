# ---------- IMPORTS ---------- #

from logging.handlers import RotatingFileHandler
from pathlib import Path
import logging

# ---------- SETUP LOGGING ---------- #

def setup_app_logging(app):
    """Configures file and console logging for the Flask application."""

    log_dir = Path(app.root_path).parent / "logs"
    log_dir.mkdir(exist_ok=True)
    log_file = log_dir / "app.log"

    log_formatter = logging.Formatter(
        '[%(asctime)s] %(levelname)s in %(module)s: %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )

    file_handler = RotatingFileHandler(
        log_file, maxBytes=5 * 1024 * 1024, backupCount=5, encoding="utf-8"
    )
    app.logger.propagate = False
    file_handler.setFormatter(log_formatter)

    if app.config.get("DEBUG"):
        file_handler.setLevel(logging.DEBUG)
        app.logger.setLevel(logging.DEBUG)
    else:
        file_handler.setLevel(logging.INFO)
        app.logger.setLevel(logging.INFO)

    app.logger.addHandler(file_handler)

    app.logger.info("Logging initialized successfully.")
