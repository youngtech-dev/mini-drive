# ---------- IMPORTS ---------- #

from app import create_app

# ---------- CREATE APP ---------- #

app = create_app()
app.logger.info("Flask server running.")

# ---------- RUN APP ---------- #

if __name__ == "__main__":
    app.run(debug=False, port=5000)
