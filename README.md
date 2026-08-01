# mini-drive

mini-drive is a lightweight Flask web application for managing files and folders with user authentication, admin controls, and upload support.

## Features

- User login and session-based authentication
- File and folder creation
- File upload and download access
- Admin dashboard for managing users
- Background deletion task handling for file cleanup

## Tech Stack

- Python 3
- Flask
- Flask-SQLAlchemy
- Flask-JWT-Extended
- Jinja2 templates

## Project Structure

- `app/` – application package with routes, models, CRUD logic, configuration, and templates
- `run.py` – application entry point
- `uploads/` – uploaded files are stored here
- `instance/` – local database and runtime files

## Getting Started

### 1. Clone the repository

```bash
git clone https://github.com/youngtech-dev/mini-drive.git
cd mini-drive
```

### 2. Create and activate a virtual environment

```bash
python -m venv .venv
source .venv/bin/activate
```

On Windows PowerShell:

```powershell
.venv\Scripts\Activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Run the app (development)

```bash
python run.py
```

The app will start on:

```text
http://127.0.0.1:5000
```

## Running with a WSGI server (Production)

For production deployments it's recommended to run the Flask app behind a WSGI server rather than the built-in development server. The application exposes a WSGI "app" object in `run.py` (module-level variable `app`), so WSGI servers can load it as `run:app`.

Below are common options for Linux and Windows environments.

Important notes before deploying:

- Always run inside a virtual environment and install the same requirements used in development.
- Set appropriate environment variables (SECRET_KEY, database path/URL, configuration flags). Do not enable debug mode in production.
- Put a reverse proxy (nginx, Apache, or IIS) in front of the WSGI server if you need TLS/HTTPS, request buffering, or static file serving.

1) Gunicorn (Linux, recommended for many Linux deployments)

Install:

```bash
pip install gunicorn
```

Run (example):

```bash
# from the project root, with virtualenv activated
gunicorn -w 4 -b 0.0.0.0:8000 "run:app"
```

Example systemd service (create `/etc/systemd/system/mini-drive.service`):

```ini
[Unit]
Description=mini-drive Gunicorn service
After=network.target

[Service]
User=www-data
Group=www-data
WorkingDirectory=/path/to/mini-drive
Environment="PATH=/path/to/mini-drive/.venv/bin"
ExecStart=/path/to/mini-drive/.venv/bin/gunicorn -w 4 -b 0.0.0.0:8000 run:app
Restart=always

[Install]
WantedBy=multi-user.target
```

Enable and start:

```bash
sudo systemctl daemon-reload
sudo systemctl enable mini-drive
sudo systemctl start mini-drive
```


2) Waitress (Windows and Linux, pure-Python WSGI server)

Waitress is simple and works well on Windows.

Install:

```bash
pip install waitress
```

Run:

```bash
# from project root, with venv activated
waitress-serve --listen=*:8000 run:app
```


## Default Admin Account

On first launch, the application creates a default admin user:

- Email: `admin@example.com`
- Password: `12345`

> It is recommended to change this account after initial setup.

## License

This project is provided as-is for educational and development purposes.
