from flask import (
    Blueprint,
    request,
    session,
    redirect,
    url_for,
    render_template,
    flash
)

from werkzeug.security import generate_password_hash, check_password_hash
from database import get_db_connection

auth_bp = Blueprint("auth", __name__)


# USER REGISTRATION
@auth_bp.route("/register", methods=["GET", "POST"])
def register():

    if request.method == "POST":

        full_name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        if not full_name or not email or not password or not confirm_password:
            flash("Please fill in all required fields.", "error")
            return render_template("register.html")

        if password != confirm_password:
            flash("Passwords do not match.", "error")
            return render_template("register.html")

        if len(password) < 8:
            flash("Password must contain at least 8 characters.", "error")
            return render_template("register.html")

        connection = get_db_connection()

        try:
            existing_user = connection.execute(
                "SELECT id FROM users WHERE email = ?",
                (email,)
            ).fetchone()

            if existing_user:
                flash("An account with this email already exists.", "error")
                return render_template("register.html")

            password_hash = generate_password_hash(password)

            cursor = connection.execute(
                """
                INSERT INTO users (full_name, email, password_hash)
                VALUES (?, ?, ?)
                """,
                (full_name, email, password_hash)
            )

            connection.commit()

            session.clear()
            session["user_id"] = cursor.lastrowid
            session["user_name"] = full_name

            flash("Account created successfully. Welcome to CarbonPilot!", "success")
            return redirect(url_for("app_routes.setup"))

        finally:
            connection.close()

    return render_template("register.html")


# USER LOGIN
@auth_bp.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if not email or not password:
            flash("Please enter your email and password.", "error")
            return render_template("login.html")

        connection = get_db_connection()

        try:
            user = connection.execute(
                """
                SELECT id, full_name, password_hash
                FROM users
                WHERE email = ?
                """,
                (email,)
            ).fetchone()

            if not user or not check_password_hash(
                user["password_hash"], password
            ):
                flash("Invalid email or password.", "error")
                return render_template("login.html")

            session.clear()
            session["user_id"] = user["id"]
            session["user_name"] = user["full_name"]

            company = connection.execute(
                "SELECT id FROM companies WHERE user_id = ?",
                (user["id"],)
            ).fetchone()

            flash("Welcome back!", "success")

            if company:
                return redirect(url_for("app_routes.dashboard"))

            return redirect(url_for("app_routes.setup"))

        finally:
            connection.close()

    return render_template("login.html")


# USER LOGOUT
@auth_bp.route("/logout", methods=["POST"])
def logout():

    session.clear()
    flash("You have been logged out.", "success")

    return redirect(url_for("home"))



# LOGIN PROTECTION
def login_required(view_function):

    from functools import wraps
    from flask import make_response

    @wraps(view_function)
    def wrapped_view(*args, **kwargs):

        # Check whether the user has an active login session.
        if "user_id" not in session:
            flash("Please log in to continue.", "error")
            return redirect(url_for("auth.login"))

        # Load the protected page.
        response = make_response(view_function(*args, **kwargs))

        # Prevent browsers from storing private workspace pages.
        response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
        response.headers["Pragma"] = "no-cache"
        response.headers["Expires"] = "0"

        return response

    return wrapped_view
