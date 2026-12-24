
# CarbonPilot 🌱
### Carbon Intelligence & Sustainability Management Platform for MSMEs

<p align="center">
  <b>Measure. Analyze. Reduce. Lead the Way to a Greener Future.</b>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.10%2B-blue?logo=python" />
  <img src="https://img.shields.io/badge/Flask-Web%20Framework-black?logo=flask" />
  <img src="https://img.shields.io/badge/Domain-Carbon%20Intelligence-green" />
  <img src="https://img.shields.io/badge/Status-Active%20Development-success" />
  <img src="https://img.shields.io/badge/Testing-16%20Unit%20Tests-brightgreen" />
</p>

---

## 🌍 Overview

**CarbonPilot** is a carbon intelligence and sustainability management platform designed to help Micro, Small, and Medium Enterprises (MSMEs) understand, measure, and reduce their environmental impact.

Many small manufacturing businesses lack accessible tools to calculate their carbon footprint, identify emission-intensive operations, and evaluate the impact of sustainability initiatives.

CarbonPilot bridges this gap by transforming factory operational data into actionable carbon insights.

The platform enables businesses to calculate emissions, analyze product-level carbon footprints, simulate emission reduction strategies, and generate professional carbon reports.

Our mission is to make carbon intelligence accessible, actionable, and practical for businesses of every size.

---

## 🚨 Problem Statement

Small and medium manufacturing enterprises face several challenges in sustainability management:

- Limited access to affordable carbon accounting solutions.
- Difficulty calculating emissions from factory operations.
- Lack of visibility into product-level carbon footprints.
- No simple way to estimate the impact of emission reduction initiatives.
- Challenges in preparing structured carbon reports.
- Limited data-driven support for sustainability decisions.

CarbonPilot provides a unified platform to address these challenges through operational data, automated calculations, and sustainability analytics.

---

## 💡 Solution

CarbonPilot converts factory energy consumption and production data into meaningful carbon intelligence.

The platform provides:

- Factory-level carbon emission calculations.
- Product-level emission allocation.
- Operational data validation.
- Historical production and emission records.
- Interactive carbon reduction simulations.
- Carbon Passport generation.
- Downloadable sustainability reports in PDF format.

Instead of relying on guesswork, businesses can use calculated emission data to understand their environmental performance and explore improvement opportunities.

---

## ✨ Key Features

### 1. Factory Carbon Footprint Calculation

Calculate operational carbon emissions using factory energy consumption data.

Supported emission sources include:

- Electricity consumption.
- Diesel consumption.

The system calculates emissions using configurable emission factors and displays the resulting carbon footprint in kg CO₂e.

### 2. Product-Level Carbon Allocation

Understand the environmental impact of individual products.

CarbonPilot allocates factory emissions to products based on machine-hour usage, helping businesses estimate product-level carbon footprints.

Features include:

- Product record management.
- Machine-hour-based allocation.
- Input validation.
- Product emission summaries.
- Product-level footprint analysis.

### 3. Factory Data Management

Maintain operational records for carbon accounting and analysis.

Businesses can manage:

- Monthly factory energy consumption.
- Production-related operational data.
- Product records.
- Machine-hour information.
- Historical emission calculations.

### 4. Carbon Reduction Simulator

Explore potential sustainability improvements before implementing them.

Users can simulate reductions in electricity and diesel consumption and evaluate:

- Projected carbon emissions.
- Total emission savings.
- Percentage reduction in carbon footprint.
- Impact of different reduction strategies.

The simulator supports data-driven sustainability planning.

### 5. Carbon Passport

Generate a structured carbon summary for factory and product emission information.

The Carbon Passport helps organize carbon footprint results into a clear, report-friendly format.

### 6. PDF Sustainability Reporting

Generate a professional, downloadable, one-page A4 PDF report.

The report provides a convenient way to document and share carbon footprint information.

### 7. Validation and Reliability

The platform incorporates input validation and automated tests to improve calculation accuracy and reliability.

Examples include:

- Machine-hour validation.
- Invalid input handling.
- Carbon calculation verification.
- Product emission allocation testing.
- Application health checks.

---

## 🏗️ System Architecture

```text
                 ┌──────────────────────────┐
                 │        User              │
                 └────────────┬─────────────┘
                              │
                              ▼
                 ┌──────────────────────────┐
                 │    Web Interface         │
                 │ HTML / CSS / JavaScript  │
                 │ Jinja2 Templates         │
                 └────────────┬─────────────┘
                              │
                              ▼
                 ┌──────────────────────────┐
                 │      Flask Backend       │
                 │ Routes & Application     │
                 │ Business Logic           │
                 └────────────┬─────────────┘
                              │
             ┌────────────────┼────────────────┐
             ▼                ▼                ▼
   ┌────────────────┐ ┌───────────────┐ ┌────────────────┐
   │ Carbon Engine  │ │ Data Records  │ │ PDF Reporting  │
   │ Calculations   │ │ & Management  │ │ Carbon Passport│
   └────────┬───────┘ └───────┬───────┘ └───────┬────────┘
            │                 │                 │
            └─────────────────┼─────────────────┘
                              ▼
                 ┌──────────────────────────┐
                 │ Carbon Intelligence      │
                 │ Results & Insights       │
                 └──────────────────────────┘
```

---

## 🧮 Carbon Calculation Methodology

CarbonPilot estimates operational emissions using activity data and corresponding emission factors.

### Electricity Emissions

```text
Electricity Emissions (kg CO₂e)
    = Electricity Consumption (kWh)
      × Electricity Emission Factor (kg CO₂e/kWh)
```

### Diesel Emissions

```text
Diesel Emissions (kg CO₂e)
    = Diesel Consumption (litres)
      × Diesel Emission Factor (kg CO₂e/litre)
```

### Total Operational Emissions

```text
Total Emissions
    = Electricity Emissions
      + Diesel Emissions
```

### Product-Level Emission Allocation

Product emissions are allocated proportionally based on machine-hour usage.

```text
Product Emissions
    = Total Allocatable Factory Emissions
      × (Product Machine Hours / Total Machine Hours)
```

> Emission factors and allocation assumptions should be documented and validated for the applicable reporting boundary. CarbonPilot provides operational carbon estimates and is not automatically a certified carbon audit or regulatory disclosure.

---

## 📊 Example: Carbon Reduction Simulation

A sample factory baseline:

| Metric | Value |
|---|---:|
| Baseline Emissions | 8,090 kg CO₂e |
| Electricity Reduction | 20% |
| Diesel Reduction | 10% |
| Projected Emissions | 6,606 kg CO₂e |
| Emission Savings | 1,484 kg CO₂e |
| Overall Reduction | 18.34% |

This demonstrates how CarbonPilot helps users evaluate operational improvement scenarios.

*Illustrative calculation output; actual results depend on the factory's activity data and emission factors.*

---

## 🛠️ Technology Stack

| Technology | Purpose |
|---|---|
| Python | Core programming language and calculation logic |
| Flask | Web application framework and backend routing |
| HTML5 | Web page structure |
| CSS3 | User interface styling and responsive layouts |
| JavaScript | Client-side interactions |
| Jinja2 | Dynamic template rendering |
| ReportLab | PDF report generation |
| unittest | Automated unit testing |
| Git & GitHub | Version control and team collaboration |

---

## 📂 Project Structure

```text
CarbonPilot/
│
├── app.py
├── app_routes.py
├── calculations.py
├── calculations_backup.py
├── requirements.txt
│
├── templates/
│   ├── base.html
│   ├── index.html
│   ├── login.html
│   ├── register.html
│   ├── dashboard.html
│   ├── data_entry.html
│   ├── products.html
│   ├── records.html
│   ├── simulator.html
│   └── passport.html
│
├── tests/
│   └── test_calculations.py
│
└── README.md
```

*The tree above represents the main application components; additional files and data-storage modules may exist in the repository.*

---

## 🚀 Getting Started

Follow these instructions to run CarbonPilot locally.

### Prerequisites

Make sure you have installed:

- Python 3.10 or newer.
- Git.
- Visual Studio Code (recommended).
- A modern web browser.

### 1. Clone the Repository

```bash
git clone https://github.com/EmmanuelShaaron/CarbonPilot.git
```

### 2. Navigate to the Project Directory

```bash
cd CarbonPilot
```

### 3. Create a Virtual Environment

```bash
py -m venv .venv
```

### 4. Activate the Virtual Environment

For Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

If PowerShell blocks activation, use:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### 5. Install Dependencies

```powershell
py -m pip install -r requirements.txt
```

### 6. Run the Application

```powershell
py app.py
```

If your project uses another Flask entry-point file, run the appropriate application startup command instead.

### 7. Open CarbonPilot

Visit:

```text
http://127.0.0.1:5000/
```

The application should now be available in your browser.

---

## 🧪 Testing

CarbonPilot includes automated unit tests for core carbon calculation and allocation logic.

Run the complete test suite:

```powershell
py -m unittest discover -s tests -v
```

The test suite covers areas such as:

- Electricity emission calculations.
- Diesel emission calculations.
- Product emission allocation.
- Calculation validation.
- Edge cases in carbon accounting logic.

**Current development milestone:** 16 unit tests passed during implementation and integration testing.

---

## 🔐 Application Health Check

CarbonPilot provides a health endpoint for basic backend availability verification.

```text
http://127.0.0.1:5000/health
```

A successful response indicates that the backend health check is functioning.

---

## 🎯 Project Objectives

CarbonPilot aims to:

- Make carbon accounting accessible to MSMEs.
- Improve operational emission visibility.
- Support product-level footprint estimation.
- Encourage data-driven sustainability decisions.
- Enable practical carbon reduction planning.
- Simplify carbon reporting.
- Promote environmentally responsible manufacturing.

---

## 🔮 Future Enhancements

Potential future improvements include:

- Automated emission factor updates from verified sources.
- Advanced sustainability analytics and visual dashboards.
- Machine-level emission monitoring.
- AI-powered carbon reduction recommendations.
- Industry benchmarking.
- Supply-chain carbon footprint analysis.
- Scope 1, Scope 2, and selected Scope 3 reporting support.
- Exportable reports for sustainability documentation.
- Integration with IoT-based factory monitoring systems.

---

## 👥 Team & Contributions

CarbonPilot is developed collaboratively, with team members contributing to application development, backend functionality, carbon calculations, user interface design, testing, and integration.

| Team Member | Contribution |
|---|---|
| Emmanuel Shaaron | Project development, backend integration and coordination |
| D. Chandra Sekhar | Carbon Engine, emission calculations, product allocation, simulator integration, reporting and testing |
| Shareef | Frontend development, user interface and integration |

*Update team roles and names if the final project contribution structure changes.*

---

## 🌱 Vision

> Sustainability should not be a privilege reserved for large enterprises.
>
> CarbonPilot empowers smaller manufacturers with the intelligence they need to measure their impact, make informed decisions, and build a more sustainable future.

---

## 📄 License

A license has not yet been specified for this repository.

Before publishing or distributing CarbonPilot for external use, add an appropriate open-source or proprietary license.

---

<p align="center">
  <b>CarbonPilot — Pilot Your Business Toward a Greener Future. 🌍</b>
</p>
