from flask import (
    Blueprint,
    request,
    session,
    redirect,
    url_for,
    render_template,
    flash
)

from database import get_db_connection
from auth_routes import login_required

app_bp = Blueprint("app_routes", __name__)


# COMPANY SETUP
@app_bp.route("/setup", methods=["GET", "POST"])
@login_required
def setup():

    user_id = session["user_id"]

    connection = get_db_connection()

    try:
        existing_company = connection.execute(
            "SELECT id FROM companies WHERE user_id = ?",
            (user_id,)
        ).fetchone()

        if existing_company:
            return redirect(url_for("app_routes.dashboard"))

        if request.method == "POST":

            company_name = request.form.get("company_name", "").strip()
            industry = request.form.get("industry", "").strip()
            city = request.form.get("city", "").strip()
            state = request.form.get("state", "").strip()

            if not company_name or not industry or not city or not state:
                flash("Please complete all company details.", "error")
                return render_template("setup.html")

            connection.execute(
                """
                INSERT INTO companies
                (user_id, company_name, industry, city, state)
                VALUES (?, ?, ?, ?, ?)
                """,
                (user_id, company_name, industry, city, state)
            )

            connection.commit()

            flash("Company profile created successfully!", "success")
            return redirect(url_for("app_routes.dashboard"))

        return render_template("setup.html")

    finally:
        connection.close()


# DASHBOARD
@app_bp.route("/dashboard")
@login_required
def dashboard():

    user_id = session["user_id"]

    connection = get_db_connection()

    try:
        company = connection.execute(
            "SELECT id FROM companies WHERE user_id = ?",
            (user_id,)
        ).fetchone()

        if not company:
            return redirect(url_for("app_routes.setup"))

        company_id = company["id"]

        dashboard_data = connection.execute(
            """
            SELECT
                COALESCE(
                    SUM(
                        electricity_kwh * electricity_factor
                        + diesel_litres * diesel_factor
                    ), 0
                ) AS total_emissions,
                COUNT(*) AS emission_count
            FROM reporting_periods
            WHERE company_id = ?
            """,
            (company_id,)
        ).fetchone()

        product_data = connection.execute(
            """
            SELECT COUNT(*) AS product_count
            FROM products
            WHERE company_id = ?
            """,
            (company_id,)
        ).fetchone()

        return render_template(
            "dashboard.html",
            total_emissions=round(dashboard_data["total_emissions"], 2),
            products=product_data["product_count"],
            emission_count=dashboard_data["emission_count"]
        )

    finally:
        connection.close()


# DATA ENTRY PAGE
@app_bp.route("/data-entry", methods=["GET", "POST"])
@login_required
def data_entry():
    return render_template("data_entry.html")


# RECORDS PAGE
@app_bp.route("/records")
@login_required
def records():
    return render_template("records.html")


# SIMULATOR PAGE
@app_bp.route("/simulator", methods=["GET", "POST"])
@login_required
def simulator():
    return render_template("simulator.html")


# CARBON PASSPORT PAGE
@app_bp.route("/passport")
@login_required
def passport():
    return render_template("passport.html")