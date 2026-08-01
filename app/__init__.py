# ---------- IMPORTS ---------- #

from datetime import datetime, timezone, timedelta
import os

from flask_jwt_extended import get_jwt, get_jwt_identity, create_access_token, set_access_cookies
from werkzeug.exceptions import RequestEntityTooLarge, HTTPException
from flask import Flask, jsonify, request
from dotenv import load_dotenv
from sqlalchemy import select

from concurrent.futures import ThreadPoolExecutor
from app.logging_config import setup_app_logging
from app.exceptions import CRUDError
from app.extensions import db, jwt
from app.crud import create_user
from app.models import User

# Import the .env file.
load_dotenv()

# ---------- CREATE APP FUNCTION ---------- #

def create_app():
    app = Flask(__name__)

    setup_app_logging(app)

    env_setting = os.getenv('APP_SETTINGS', 'development')

    if env_setting == "production":
        app.config.from_object('app.config.ProductionConfig')
        app.logger.info("Flask server starting in Production Config...")
    elif env_setting == "development":
        app.config.from_object('app.config.DevelopmentConfig')
        app.logger.info("Flask server starting in Development Config...")

    db.init_app(app)
    jwt.init_app(app)

    app.executor = ThreadPoolExecutor(max_workers=2)

    with app.app_context():
        os.makedirs(app.instance_path, exist_ok=True)

        db.create_all()

        stmt = select(User)
        first_user = db.session.scalars(stmt).first()

        if not first_user:
            create_user(
                email="admin@example.com",
                password="12345",
                is_admin=True
            )
            app.logger.info("Creating the admin account. Email: 'admin@example.com', Password: '12345'.")

    # ---------- INTERCEPTORS ---------- #

    @app.errorhandler(CRUDError)
    def handle_crud_error(error):
        """Catches CRUDError and all subclasses, returning uniform JSON."""

        response = {
            "error": error.__class__.__name__,  # e.g., "EmailTakenError"
            "message": error.message,  # The specific error message
        }

        try:
            user_id = get_jwt_identity()
        except Exception as e:
            user_id = "Anonymous"

        app.logger.warning(
            f"Error: {error.__class__.__name__} |"
            f"message: {error.message} |"
            f"User: {user_id} | "
            f"Method: {request.method} | "
            f"Path: {request.path} | "
            f"Status code: {error.status_code} |"
            f"IP: {request.remote_addr}"
        )
        return jsonify(response), error.status_code

    @app.errorhandler(RequestEntityTooLarge)
    def handle_file_too_large(error):
        """Gracefully catches 413 Payload Too Large errors."""

        try:
            user_id = get_jwt_identity()
        except Exception as e:
            user_id = "Anonymous"

        app.logger.warning(
            f"Error: FileTooLarge | "
            f"message: The uploaded file exceeds the maximum allowed limit of 1GB. | "
            f"User: {user_id} | "
            f"Method: {request.method} | "
            f"Path: {request.path} | "
            f"Status code: {error.status_code} |"
            f"IP: {request.remote_addr}"
        )

        return jsonify({
            "error": "FileTooLarge",
            "message": "The uploaded file exceeds the maximum allowed limit of 1GB."
        }), 413

    @app.errorhandler(Exception)
    def handle_unexpected_error(error):
        """Catches all unhandled exceptions and hides internal tracebacks from users."""

        if isinstance(error, HTTPException):
            return error

        response = {
            "error": "InternalServerError",
            "message": "An unexpected error occurred on the server. Please try again later."
        }

        try:
            user_id = get_jwt_identity()
        except Exception as e:
            user_id = "Anonymous"

        app.logger.warning(
            f"Error: UnexpectedError |"
            f"message: {error} |"
            f"User: {user_id} | "
            f"Method: {request.method} | "
            f"Path: {request.path} | "
            f"Status code: 500 |"
            f"IP: {request.remote_addr}",
            exc_info=True
        )

        return jsonify(response), 500

    @app.after_request
    def refresh_expiring_jwts_and_log(response):
        """Refreshes close-to-expiry JWT tokens and automatically logs request information."""

        if request.path.startswith('/static'):
            return response

        try:
            # If this succeeds, it means the user has a valid JWT session active
            target_timestamp = get_jwt()["exp"]
            user_id = get_jwt_identity()

            now = datetime.now(timezone.utc)
            token_expiry = datetime.fromtimestamp(target_timestamp, timezone.utc)

            # Check if the token needs a refresh
            if token_expiry - now < timedelta(days=3.5):
                access_token = create_access_token(identity=user_id)
                set_access_cookies(response, access_token)
                app.logger.info(f"Refreshed JWT token for User ID: {user_id}")

        except (RuntimeError, KeyError):
            # get_jwt() throws a RuntimeError if the request doesn't have a JWT cookie
            user_id = "Anonymous"

        app.logger.info(
            f"User: {user_id} | "
            f"Method: {request.method} | "
            f"Path: {request.path} | "
            f"Status: {response.status_code} | "
            f"IP: {request.remote_addr}"
        )

        return response

    # ---------- BLUEPRINTS & TASKS ---------- #

    from app.routes import main
    app.register_blueprint(main)

    from app.tasks import db_queue_consumer
    app.executor.submit(db_queue_consumer, app)

    return app
