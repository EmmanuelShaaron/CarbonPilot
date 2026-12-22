from flask import Flask, jsonify, render_template
from config import Config
from database import init_db
from auth_routes import auth_bp
from app_routes import app_bp


def create_app():

    app = Flask(__name__)
    app.config.from_object(Config)

    # Initialize database
    init_db()

    # Register blueprints
    app.register_blueprint(auth_bp)
    app.register_blueprint(app_bp)

    # Homepage
    @app.route("/")
    def home():
        return render_template("index.html")

    # Backend health check
    @app.route("/health")
    def health():
        return jsonify({
            "status": "success",
            "message": "CarbonPilot backend is running"
        })

    return app


app = create_app()


if __name__ == "__main__":
    app.run(debug=True)