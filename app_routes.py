
from io import BytesIO
from datetime import datetime

from flask import (
    Blueprint,
    request,
    session,
    redirect,
    url_for,
    render_template,
    flash,
    send_file
)

from database import get_db_connection
from auth_routes import login_required
from calculations import calculate_emissions, allocate_product_emissions
import pandas as pd

from analytics_dashboard.analytics import (
    prepare_product_allocations,
    monthly_summary,
    source_summary,
    product_summary,
    reduction_scenarios,
    build_insights
)

from analytics_dashboard.charts import (
    emissions_trend,
    consumption_chart,
    source_donut,
    source_stacked,
    product_bar,
    scenario_bar
)

from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.pdfgen import canvas
from reportlab.pdfbase.pdfmetrics import stringWidth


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


# MONTHLY FACTORY DATA ENTRY
@app_bp.route("/data-entry", methods=["GET", "POST"])
@login_required
def data_entry():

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

        if request.method == "POST":

            report_month = request.form.get("report_month", type=int)
            report_year = request.form.get("report_year", type=int)
            electricity_kwh = request.form.get("electricity_kwh", type=float)
            diesel_litres = request.form.get("diesel_litres", type=float)

            if (
                report_month is None
                or report_year is None
                or electricity_kwh is None
                or diesel_litres is None
            ):
                flash("Please enter valid values in all fields.", "error")
                return render_template("data_entry.html")

            if not 1 <= report_month <= 12:
                flash("Please select a valid reporting month.", "error")
                return render_template("data_entry.html")

            if not 2020 <= report_year <= 2100:
                flash("Please enter a valid reporting year.", "error")
                return render_template("data_entry.html")

            if electricity_kwh < 0 or diesel_litres < 0:
                flash("Energy consumption cannot be negative.", "error")
                return render_template("data_entry.html")

            existing_record = connection.execute(
                """
                SELECT id FROM reporting_periods
                WHERE company_id = ?
                AND report_month = ?
                AND report_year = ?
                """,
                (company_id, report_month, report_year)
            ).fetchone()

            if existing_record:
                flash("Data for this reporting month already exists.", "error")
                return render_template("data_entry.html")

            emissions = calculate_emissions(
                electricity_kwh,
                diesel_litres,
                0.675,
                2.68
            )

            connection.execute(
                """
                INSERT INTO reporting_periods (
                    company_id,
                    report_month,
                    report_year,
                    electricity_kwh,
                    diesel_litres,
                    electricity_factor,
                    diesel_factor,
                    methodology_note
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    company_id,
                    report_month,
                    report_year,
                    electricity_kwh,
                    diesel_litres,
                    0.675,
                    2.68,
                    "Estimated operational emissions using prototype emission factors."
                )
            )

            connection.commit()

            flash(
                f"Monthly data saved! Estimated emissions: "
                f"{emissions['total_emissions']:.2f} kg CO2.",
                "success"
            )

            return redirect(url_for("app_routes.dashboard"))

        return render_template("data_entry.html")

    finally:
        connection.close()


# PRODUCT MANAGEMENT + PRODUCTION + PRODUCT CARBON FOOTPRINT
@app_bp.route("/products", methods=["GET", "POST"])
@login_required
def products():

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

        # ADD PRODUCT
        if request.method == "POST" and request.form.get("action") == "add_product":

            product_name = request.form.get("product_name", "").strip()
            unit = request.form.get("unit", "").strip()

            if not product_name or not unit:
                flash("Please enter product name and unit.", "error")

            else:
                existing = connection.execute(
                    """
                    SELECT id FROM products
                    WHERE company_id = ? AND product_name = ?
                    """,
                    (company_id, product_name)
                ).fetchone()

                if existing:
                    flash("Product already exists.", "error")

                else:
                    connection.execute(
                        """
                        INSERT INTO products
                        (company_id, product_name, unit)
                        VALUES (?, ?, ?)
                        """,
                        (company_id, product_name, unit)
                    )

                    connection.commit()
                    flash("Product added successfully!", "success")

        # GET REPORTING PERIODS
        periods = connection.execute(
            """
            SELECT id, report_month, report_year
            FROM reporting_periods
            WHERE company_id = ?
            ORDER BY report_year DESC, report_month DESC
            """,
            (company_id,)
        ).fetchall()

        selected_period_id = request.values.get("period_id", type=int)

        if not selected_period_id and periods:
            selected_period_id = periods[0]["id"]

        selected_period = None

        if selected_period_id:
            selected_period = connection.execute(
                """
                SELECT *
                FROM reporting_periods
                WHERE id = ? AND company_id = ?
                """,
                (selected_period_id, company_id)
            ).fetchone()

        # SAVE PRODUCTION RECORDS
        if request.method == "POST" and request.form.get("action") == "save_production":

            if not selected_period:
                flash("Please select a valid reporting period.", "error")
                return redirect(url_for("app_routes.products"))

            product_list = connection.execute(
                """
                SELECT id, product_name
                FROM products
                WHERE company_id = ?
                """,
                (company_id,)
            ).fetchall()

            production_values = []

            # VALIDATE EACH PRODUCT
            for product in product_list:

                quantity = request.form.get(
                    f"quantity_{product['id']}", type=float
                )

                machine_hours = request.form.get(
                    f"hours_{product['id']}", type=float
                )

                if quantity is None or machine_hours is None:
                    flash("Enter quantity and machine hours for every product.", "error")
                    return redirect(
                        url_for("app_routes.products", period_id=selected_period_id)
                    )

                if quantity <= 0 or machine_hours < 0:
                    flash("Quantity must be positive and machine hours cannot be negative.", "error")
                    return redirect(
                        url_for("app_routes.products", period_id=selected_period_id)
                    )

                production_values.append(
                    (
                        selected_period_id,
                        product["id"],
                        quantity,
                        machine_hours
                    )
                )

            # VALIDATE TOTAL MACHINE HOURS
            total_machine_hours = sum(
                values[3] for values in production_values
            )

            if total_machine_hours <= 0:
                flash(
                    "At least one product must have positive machine hours.",
                    "error"
                )
                return redirect(
                    url_for(
                        "app_routes.products",
                        period_id=selected_period_id
                    )
                )

            # SAVE PRODUCTION RECORDS
            for values in production_values:

                existing_record = connection.execute(
                    """
                    SELECT id FROM product_records
                    WHERE reporting_period_id = ?
                    AND product_id = ?
                    """,
                    (values[0], values[1])
                ).fetchone()

                if existing_record:
                    connection.execute(
                        """
                        UPDATE product_records
                        SET production_quantity = ?,
                            machine_hours = ?
                        WHERE id = ?
                        """,
                        (
                            values[2],
                            values[3],
                            existing_record["id"]
                        )
                    )

                else:
                    connection.execute(
                        """
                        INSERT INTO product_records (
                            reporting_period_id,
                            product_id,
                            production_quantity,
                            machine_hours
                        )
                        VALUES (?, ?, ?, ?)
                        """,
                        values
                    )

            connection.commit()

            flash("Production records saved successfully!", "success")

            return redirect(
                url_for("app_routes.products", period_id=selected_period_id)
            )

        # LOAD PRODUCT PRODUCTION DATA
        production_records = connection.execute(
            """
            SELECT
                p.id AS product_id,
                p.product_name,
                p.unit,
                pr.production_quantity,
                pr.machine_hours
            FROM products p
            LEFT JOIN product_records pr
                ON p.id = pr.product_id
                AND pr.reporting_period_id = ?
            WHERE p.company_id = ?
            ORDER BY p.product_name
            """,
            (selected_period_id, company_id)
        ).fetchall()

        # CALCULATE CARBON FOOTPRINT
        results = []

        if selected_period:

            emissions = calculate_emissions(
                selected_period["electricity_kwh"],
                selected_period["diesel_litres"],
                selected_period["electricity_factor"],
                selected_period["diesel_factor"]
            )

            saved_records = [
                dict(record)
                for record in production_records
                if record["production_quantity"] is not None
            ]

            if saved_records:
                results = allocate_product_emissions(
                    emissions["total_emissions"],
                    saved_records
                )

        return render_template(
            "products.html",
            products=production_records,
            periods=periods,
            selected_period_id=selected_period_id,
            results=results
        )

    finally:
        connection.close()


# EMISSIONS RECORDS PAGE
@app_bp.route("/records")
@login_required
def records():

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

        records_list = connection.execute(
            """
            SELECT
                id,
                report_month,
                report_year,
                electricity_kwh,
                diesel_litres,
                (
                    electricity_kwh * electricity_factor
                    + diesel_litres * diesel_factor
                ) AS total_emissions
            FROM reporting_periods
            WHERE company_id = ?
            ORDER BY report_year DESC, report_month DESC
            """,
            (company_id,)
        ).fetchall()

        return render_template(
            "records.html",
            records=records_list
        )

    finally:
        connection.close()


# CARBON REDUCTION SIMULATOR
@app_bp.route("/simulator", methods=["GET", "POST"])
@login_required
def simulator():

    user_id = session["user_id"]
    connection = get_db_connection()

    try:

        # FIND THE LOGGED-IN USER'S COMPANY
        company = connection.execute(
            """
            SELECT id
            FROM companies
            WHERE user_id = ?
            """,
            (user_id,)
        ).fetchone()

        if not company:
            return redirect(url_for("app_routes.setup"))

        company_id = company["id"]

        result = None

        # DEFAULT VALUES
        electricity_reduction = 0
        diesel_reduction = 0

        if request.method == "POST":

            electricity_reduction = request.form.get(
                "electricity_reduction", type=float
            )

            diesel_reduction = request.form.get(
                "diesel_reduction", type=float
            )

            # VALIDATE INPUTS
            if (
                electricity_reduction is None
                or diesel_reduction is None
            ):
                flash("Please enter valid reduction percentages.", "error")

                return render_template(
                    "simulator.html",
                    result=None
                )

            if not (
                0 <= electricity_reduction <= 100
                and 0 <= diesel_reduction <= 100
            ):
                flash(
                    "Reduction percentages must be between 0 and 100.",
                    "error"
                )

                return render_template(
                    "simulator.html",
                    result=None
                )

            # LOAD ACTUAL SAVED EMISSIONS BASELINE
            baseline = connection.execute(
                """
                SELECT
                    COALESCE(
                        SUM(electricity_kwh * electricity_factor),
                        0
                    ) AS electricity_emissions,

                    COALESCE(
                        SUM(diesel_litres * diesel_factor),
                        0
                    ) AS diesel_emissions

                FROM reporting_periods

                WHERE company_id = ?
                """,
                (company_id,)
            ).fetchone()

            electricity_emissions = baseline["electricity_emissions"]
            diesel_emissions = baseline["diesel_emissions"]

            # ORIGINAL EMISSIONS
            original_emissions = (
                electricity_emissions
                + diesel_emissions
            )

            # APPLY THE SELECTED REDUCTIONS
            reduced_electricity_emissions = (
                electricity_emissions
                * (1 - electricity_reduction / 100)
            )

            reduced_diesel_emissions = (
                diesel_emissions
                * (1 - diesel_reduction / 100)
            )

            # PROJECTED EMISSIONS
            projected_emissions = (
                reduced_electricity_emissions
                + reduced_diesel_emissions
            )

            # POTENTIAL SAVINGS
            potential_savings = (
                original_emissions
                - projected_emissions
            )

            # REDUCTION PERCENTAGE OVERALL
            if original_emissions > 0:

                overall_reduction = (
                    potential_savings
                    / original_emissions
                ) * 100

            else:
                overall_reduction = 0

            # SEND RESULTS TO THE TEMPLATE
            result = {
                "original": round(original_emissions, 2),
                "reduced": round(projected_emissions, 2),
                "saved": round(potential_savings, 2),
                "reduction_percent": round(overall_reduction, 2)
            }

            # KEEP USER INPUTS AFTER CALCULATION
            return render_template(
                "simulator.html",
                result=result,
                electricity_reduction=electricity_reduction,
                diesel_reduction=diesel_reduction
            )

        # GET REQUEST - SHOW SIMULATOR
        return render_template(
            "simulator.html",
            result=result,
            electricity_reduction=electricity_reduction,
            diesel_reduction=diesel_reduction
        )

    finally:
        connection.close()


# CARBON PASSPORT PAGE
@app_bp.route("/passport")
@login_required
def passport():

    user_id = session["user_id"]
    connection = get_db_connection()

    try:
        company = connection.execute(
            """
            SELECT
                id,
                company_name,
                industry,
                city,
                state
            FROM companies
            WHERE user_id = ?
            """,
            (user_id,)
        ).fetchone()

        if not company:
            return redirect(url_for("app_routes.setup"))

        company_id = company["id"]

        emission_data = connection.execute(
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

        return render_template(
            "passport.html",
            company=company,
            total=round(emission_data["total_emissions"], 2),
            emission_count=emission_data["emission_count"]
        )

    finally:
        connection.close()


# DOWNLOAD CARBON PASSPORT PDF - PROFESSIONAL LAYOUT
@app_bp.route("/passport/download")
@login_required
def download_passport():

    user_id = session["user_id"]
    connection = get_db_connection()

    try:
        company = connection.execute(
            """
            SELECT
                id,
                company_name,
                industry,
                city,
                state
            FROM companies
            WHERE user_id = ?
            """,
            (user_id,)
        ).fetchone()

        if not company:
            return redirect(url_for("app_routes.setup"))

        company_id = company["id"]

        emission_data = connection.execute(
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

        total_emissions = round(emission_data["total_emissions"], 2)
        emission_count = emission_data["emission_count"]

        factor_data = connection.execute(
            """
            SELECT
                electricity_factor,
                diesel_factor
            FROM reporting_periods
            WHERE company_id = ?
            ORDER BY report_year DESC, report_month DESC
            LIMIT 1
            """,
            (company_id,)
        ).fetchone()

    finally:
        connection.close()

    electricity_factor = (
        factor_data["electricity_factor"] if factor_data else 0.675
    )

    diesel_factor = (
        factor_data["diesel_factor"] if factor_data else 2.68
    )

    # CREATE PDF IN MEMORY
    pdf_buffer = BytesIO()

    pdf = canvas.Canvas(pdf_buffer, pagesize=A4)
    pdf.setTitle("CarbonPilot Carbon Passport")
    pdf.setAuthor("CarbonPilot")
    pdf.setSubject("Estimated operational carbon emissions report")

    page_width, page_height = A4

    left_margin = 42
    right_margin = 42
    content_width = page_width - left_margin - right_margin

    # PROFESSIONAL COLOR PALETTE
    dark_green = colors.HexColor("#123D32")
    green = colors.HexColor("#27845C")
    light_green = colors.HexColor("#E8F3EC")
    pale_green = colors.HexColor("#F4F8F5")
    grey = colors.HexColor("#64748B")
    dark_text = colors.HexColor("#1E293B")
    light_line = colors.HexColor("#DCE5E0")
    white = colors.white

    # PAGE POSITIONS
    footer_y = 30
    content_bottom = 60

    def draw_header():

        # Main banner
        pdf.setFillColor(dark_green)
        pdf.rect(
            0,
            page_height - 118,
            page_width,
            118,
            fill=1,
            stroke=0
        )

        # Decorative green accent
        pdf.setFillColor(green)
        pdf.rect(
            0,
            page_height - 118,
            7,
            118,
            fill=1,
            stroke=0
        )

        pdf.setFillColor(white)
        pdf.setFont("Helvetica-Bold", 25)
        pdf.drawString(
            left_margin,
            page_height - 48,
            "CarbonPilot"
        )

        pdf.setFont("Helvetica-Bold", 10)
        pdf.drawString(
            left_margin,
            page_height - 69,
            "CARBON PASSPORT"
        )

        pdf.setFillColor(colors.HexColor("#D3E6DB"))
        pdf.setFont("Helvetica", 8.5)
        pdf.drawString(
            left_margin,
            page_height - 88,
            "Estimated operational carbon emissions report"
        )

        # Report date
        pdf.setFillColor(white)
        pdf.setFont("Helvetica", 8.5)
        pdf.drawRightString(
            page_width - right_margin,
            page_height - 48,
            "Generated: " + datetime.now().strftime("%d %b %Y")
        )

        # Status badge
        badge_width = 100
        badge_height = 21
        badge_x = page_width - right_margin - badge_width
        badge_y = page_height - 80

        pdf.setFillColor(green)
        pdf.roundRect(
            badge_x,
            badge_y,
            badge_width,
            badge_height,
            7,
            fill=1,
            stroke=0
        )

        pdf.setFillColor(white)
        pdf.setFont("Helvetica-Bold", 7.5)
        pdf.drawCentredString(
            badge_x + badge_width / 2,
            badge_y + 7,
            "ESTIMATED DATA"
        )

    def draw_footer(page_number):

        pdf.setStrokeColor(light_line)
        pdf.setLineWidth(0.7)

        pdf.line(
            left_margin,
            46,
            page_width - right_margin,
            46
        )

        pdf.setFillColor(grey)
        pdf.setFont("Helvetica", 7.5)

        pdf.drawString(
            left_margin,
            footer_y,
            "Generated by CarbonPilot | Carbon Management Platform"
        )

        pdf.drawRightString(
            page_width - right_margin,
            footer_y,
            f"Page {page_number}"
        )

    def draw_section_heading(text, y):

        pdf.setFillColor(dark_green)
        pdf.setFont("Helvetica-Bold", 11)
        pdf.drawString(left_margin, y, text)

        # Short decorative line
        pdf.setStrokeColor(green)
        pdf.setLineWidth(1.4)
        pdf.line(
            left_margin,
            y - 5,
            left_margin + 30,
            y - 5
        )

        return y - 20

    def wrap_text(text, font, size, max_width):

        words = str(text).split()
        lines = []
        current_line = ""

        for word in words:

            test_line = (
                current_line + " " + word
                if current_line
                else word
            )

            if stringWidth(test_line, font, size) <= max_width:
                current_line = test_line

            else:
                if current_line:
                    lines.append(current_line)

                current_line = word

        if current_line:
            lines.append(current_line)

        return lines

    def draw_paragraph(text, x, y, max_width, font="Helvetica", size=8.2):

        lines = wrap_text(text, font, size, max_width)

        pdf.setFillColor(dark_text)
        pdf.setFont(font, size)

        line_height = size + 3.2

        for line in lines:

            pdf.drawString(x, y, line)
            y -= line_height

        return y

    # DRAW HEADER
    draw_header()

    # CONTENT STARTS BELOW HEADER
    y = page_height - 140

    # COMPANY PROFILE SECTION
    y = draw_section_heading("Company Profile", y)

    profile_box_height = 54
    profile_box_y = y - profile_box_height

    pdf.setFillColor(pale_green)
    pdf.roundRect(
        left_margin,
        profile_box_y,
        content_width,
        profile_box_height,
        8,
        fill=1,
        stroke=0
    )

    gap = 15
    column_width = (content_width - gap) / 2

    # Company name - first column
    pdf.setFillColor(grey)
    pdf.setFont("Helvetica", 7.5)
    pdf.drawString(
        left_margin + 13,
        profile_box_y + 37,
        "COMPANY NAME"
    )

    pdf.setFillColor(dark_text)
    pdf.setFont("Helvetica-Bold", 9.5)

    company_name = str(company["company_name"])
    company_name_lines = wrap_text(
        company_name,
        "Helvetica-Bold",
        9.5,
        column_width - 25
    )

    pdf.drawString(
        left_margin + 13,
        profile_box_y + 20,
        company_name_lines[0] if company_name_lines else ""
    )

    # Industry - second column
    second_column_x = left_margin + column_width + gap

    pdf.setFillColor(grey)
    pdf.setFont("Helvetica", 7.5)
    pdf.drawString(
        second_column_x,
        profile_box_y + 37,
        "INDUSTRY"
    )

    pdf.setFillColor(dark_text)
    pdf.setFont("Helvetica-Bold", 9.5)

    industry_lines = wrap_text(
        str(company["industry"]),
        "Helvetica-Bold",
        9.5,
        column_width - 25
    )

    pdf.drawString(
        second_column_x,
        profile_box_y + 20,
        industry_lines[0] if industry_lines else ""
    )

    # Location across bottom
    pdf.setFillColor(grey)
    pdf.setFont("Helvetica", 7.5)
    pdf.drawString(
        left_margin + 13,
        profile_box_y + 7,
        "LOCATION"
    )

    pdf.setFillColor(dark_text)
    pdf.setFont("Helvetica", 8.5)
    pdf.drawString(
        left_margin + 70,
        profile_box_y + 7,
        f"{company['city']}, {company['state']}"
    )

    y = profile_box_y - 18

    # EMISSIONS SUMMARY CARD
    card_height = 82
    card_y = y - card_height

    pdf.setFillColor(light_green)
    pdf.roundRect(
        left_margin,
        card_y,
        content_width,
        card_height,
        10,
        fill=1,
        stroke=0
    )

    # Accent strip
    pdf.setFillColor(green)
    pdf.roundRect(
        left_margin,
        card_y,
        5,
        card_height,
        2,
        fill=1,
        stroke=0
    )

    pdf.setFillColor(green)
    pdf.setFont("Helvetica-Bold", 8)
    pdf.drawString(
        left_margin + 18,
        card_y + 61,
        "TOTAL ESTIMATED OPERATIONAL EMISSIONS"
    )

    pdf.setFillColor(dark_green)
    pdf.setFont("Helvetica-Bold", 23)
    pdf.drawString(
        left_margin + 18,
        card_y + 31,
        f"{total_emissions:,.2f}"
    )

    pdf.setFillColor(dark_text)
    pdf.setFont("Helvetica-Bold", 10)
    pdf.drawString(
        left_margin + 18 + stringWidth(
            f"{total_emissions:,.2f}",
            "Helvetica-Bold",
            23
        ) + 8,
        card_y + 37,
        "kg CO2e"
    )

    pdf.setFillColor(grey)
    pdf.setFont("Helvetica", 8)
    pdf.drawString(
        left_margin + 18,
        card_y + 13,
        f"{emission_count} monthly reporting record(s)"
    )

    # Right side mini label
    pdf.setFillColor(green)
    pdf.setFont("Helvetica-Bold", 7.5)
    pdf.drawRightString(
        page_width - right_margin - 15,
        card_y + 15,
        "CARBON FOOTPRINT"
    )

    y = card_y - 20

    # REPORT OVERVIEW
    y = draw_section_heading("Report Overview", y)

    overview_text = (
        "This report summarizes estimated operational emissions calculated "
        "from saved monthly energy data. Sources include purchased electricity "
        "and diesel fuel. Calculations use the emission factors stored with "
        "the reporting records."
    )

    y = draw_paragraph(
        overview_text,
        left_margin,
        y,
        content_width,
        size=8.2
    )

    y -= 12

    # CALCULATION METHODOLOGY
    y = draw_section_heading("Calculation Methodology", y)

    methodology_text = (
        "Electricity emissions = Electricity consumption (kWh) multiplied "
        "by the electricity emission factor. Diesel emissions = Diesel "
        "consumption (litres) multiplied by the diesel emission factor. "
        "Total emissions = Electricity emissions + Diesel emissions."
    )

    y = draw_paragraph(
        methodology_text,
        left_margin,
        y,
        content_width,
        size=8.2
    )

    y -= 12

    # EMISSION FACTOR PANEL
    factor_box_height = 58
    factor_box_y = y - factor_box_height

    pdf.setFillColor(pale_green)
    pdf.roundRect(
        left_margin,
        factor_box_y,
        content_width,
        factor_box_height,
        8,
        fill=1,
        stroke=0
    )

    pdf.setFillColor(dark_green)
    pdf.setFont("Helvetica-Bold", 9)
    pdf.drawString(
        left_margin + 13,
        factor_box_y + 41,
        "CONFIGURED EMISSION FACTORS"
    )

    # Factor columns
    factor_column_width = content_width / 2

    pdf.setFillColor(grey)
    pdf.setFont("Helvetica", 7.5)
    pdf.drawString(
        left_margin + 13,
        factor_box_y + 25,
        "ELECTRICITY"
    )

    pdf.setFillColor(dark_text)
    pdf.setFont("Helvetica-Bold", 9)
    pdf.drawString(
        left_margin + 13,
        factor_box_y + 11,
        f"{electricity_factor:.3f} kg CO2e / kWh"
    )

    pdf.setFillColor(grey)
    pdf.setFont("Helvetica", 7.5)
    pdf.drawString(
        left_margin + factor_column_width,
        factor_box_y + 25,
        "DIESEL"
    )

    pdf.setFillColor(dark_text)
    pdf.setFont("Helvetica-Bold", 9)
    pdf.drawString(
        left_margin + factor_column_width,
        factor_box_y + 11,
        f"{diesel_factor:.2f} kg CO2e / litre"
    )

    y = factor_box_y - 17

    # IMPORTANT DISCLOSURE
    y = draw_section_heading("Important Disclosure", y)

    disclosure_text = (
        "This document is an automatically generated estimate based on "
        "user-entered data and configured emission factors. It is not a "
        "verified carbon audit, regulatory certificate, or independently "
        "assured greenhouse gas inventory. Actual emissions may vary based "
        "on site-specific conditions and applicable calculation standards."
    )

    disclosure_lines = wrap_text(
        disclosure_text,
        "Helvetica",
        7.8,
        content_width - 24
    )

    disclosure_line_height = 10.5
    disclosure_box_height = len(disclosure_lines) * disclosure_line_height + 20

    disclosure_box_y = y - disclosure_box_height

    pdf.setFillColor(colors.HexColor("#F8FAF9"))
    pdf.roundRect(
        left_margin,
        disclosure_box_y,
        content_width,
        disclosure_box_height,
        7,
        fill=1,
        stroke=0
    )

    pdf.setStrokeColor(light_line)
    pdf.setLineWidth(0.6)
    pdf.roundRect(
        left_margin,
        disclosure_box_y,
        content_width,
        disclosure_box_height,
        7,
        fill=0,
        stroke=1
    )

    pdf.setFillColor(grey)
    pdf.setFont("Helvetica", 7.8)

    text_y = disclosure_box_y + disclosure_box_height - 14

    for line in disclosure_lines:
        pdf.drawString(
            left_margin + 12,
            text_y,
            line
        )
        text_y -= disclosure_line_height

    # FOOTER
    draw_footer(pdf.getPageNumber())

    # FINALIZE PDF
    pdf.save()

    pdf_buffer.seek(0)

    return send_file(
        pdf_buffer,
        as_attachment=True,
        download_name="CarbonPilot_Carbon_Passport.pdf",
        mimetype="application/pdf"
    )


# =========================================================
# CARBON ANALYTICS
# Integrated analytics feature inside the existing Flask app
# =========================================================

@app_bp.route("/analytics", methods=["GET", "POST"])
@login_required
def analytics():

    user_id = session["user_id"]
    connection = get_db_connection()

    try:
        # 1. Identify the logged-in user's company
        company = connection.execute(
            "SELECT id, company_name FROM companies WHERE user_id = ?",
            (user_id,)
        ).fetchone()

        if not company:
            return redirect(url_for("app_routes.setup"))

        company_id = company["id"]

        # 2. Read only this company's reporting periods
        period_rows = connection.execute(
            """
            SELECT
                id AS reporting_period_id,
                report_month,
                report_year,
                electricity_kwh,
                diesel_litres,
                electricity_factor,
                diesel_factor,
                electricity_kwh * electricity_factor
                    AS electricity_emissions_kg,
                diesel_litres * diesel_factor
                    AS diesel_emissions_kg,
                (
                    electricity_kwh * electricity_factor
                    + diesel_litres * diesel_factor
                ) AS total_emissions_kg
            FROM reporting_periods
            WHERE company_id = ?
            ORDER BY report_year, report_month
            """,
            (company_id,)
        ).fetchall()

        periods = pd.DataFrame([dict(row) for row in period_rows])

        # 3. Read product records belonging to this company
        product_rows = connection.execute(
            """
            SELECT
                p.id AS product_id,
                p.product_name,
                p.unit,
                pr.reporting_period_id,
                rp.report_year,
                rp.report_month,
                pr.production_quantity,
                pr.machine_hours,
                (
                    rp.electricity_kwh * rp.electricity_factor
                    + rp.diesel_litres * rp.diesel_factor
                ) AS period_emissions_kg
            FROM products p
            JOIN product_records pr
                ON pr.product_id = p.id
            JOIN reporting_periods rp
                ON rp.id = pr.reporting_period_id
            WHERE p.company_id = ?
              AND rp.company_id = ?
            ORDER BY rp.report_year, rp.report_month
            """,
            (company_id, company_id)
        ).fetchall()

        product_rows = pd.DataFrame(
            [dict(row) for row in product_rows]
        )

        # 4. Prepare analytics
        allocations = prepare_product_allocations(product_rows)
        monthly = monthly_summary(periods)
        sources = source_summary(periods)
        products = product_summary(allocations)

        # 5. User-controlled reduction scenarios
        try:
            electricity_pct = float(
                request.values.get("electricity_pct", 10)
            )
            diesel_pct = float(
                request.values.get("diesel_pct", 10)
            )

            if not 0 <= electricity_pct <= 100:
                raise ValueError()

            if not 0 <= diesel_pct <= 100:
                raise ValueError()

        except (ValueError, TypeError):
            electricity_pct = 10
            diesel_pct = 10

            flash(
                "Please enter reduction values between 0 and 100.",
                "error"
            )

        scenarios = reduction_scenarios(
            periods,
            electricity_pct,
            diesel_pct
        )

        insights = build_insights(periods, allocations)

        # 6. Create interactive Plotly charts
        chart_functions = {
            "trend_chart": emissions_trend(monthly),
            "electricity_chart": consumption_chart(
                monthly,
                "electricity_kwh",
                "Monthly electricity consumption",
                "kWh"
            ),
            "diesel_chart": consumption_chart(
                monthly,
                "diesel_litres",
                "Monthly diesel consumption",
                "Litres"
            ),
            "source_chart": source_donut(sources),
            "stacked_chart": source_stacked(monthly),
            "product_chart": product_bar(products),
            "scenario_chart": scenario_bar(scenarios)
        }

        charts = {}

        for name, figure in chart_functions.items():
            charts[name] = (
                figure.to_html(
                    full_html=False,
                    include_plotlyjs="cdn",
                    config={"responsive": True}
                )
                if figure is not None else None
            )

        # 7. Summary metrics
        total_emissions = (
            float(periods["total_emissions_kg"].sum())
            if not periods.empty else 0
        )

        electricity_emissions = (
            float(periods["electricity_emissions_kg"].sum())
            if not periods.empty else 0
        )

        diesel_emissions = (
            float(periods["diesel_emissions_kg"].sum())
            if not periods.empty else 0
        )

        return render_template(
            "analytics.html",
            company_name=company["company_name"],
            total_emissions=round(total_emissions, 2),
            electricity_emissions=round(electricity_emissions, 2),
            diesel_emissions=round(diesel_emissions, 2),
            reporting_count=len(periods),
            product_count=len(products),
            monthly=monthly.to_dict("records"),
            sources=sources.to_dict("records"),
            products=products.to_dict("records"),
            scenarios=scenarios.to_dict("records"),
            insights=insights,
            charts=charts,
            electricity_pct=electricity_pct,
            diesel_pct=diesel_pct
        )

    finally:
        connection.close()
