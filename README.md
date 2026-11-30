# Agentic System for Intelligent Retail Operations

**CMPE 295A Master's Project — San José State University**  
Department of Computer Engineering  

- **Team Members:** Sriram Lakumarapu, Vignesh Jetty Ravi, Abdul Muqtadir Mohammed  
- **Project Advisor:** Prof. Chandrasekar Vuppalapati  

---

## 📌 Project Overview

**Agentic System for Intelligent Retail Operations** is an autonomous, multi-agent decision support system designed to modernize retail supply chains and inventory operations. By combining machine learning time-series demand forecasting with market basket association mining, the system generates automated replenishment orders, adjusts for supplier lead-time disruptions, and prevents costly stockout and overstock conditions.

### Central Research Question
> *"Does incorporating product-association information from Market Basket Analysis (MBA) improve SKU-level time-series demand forecasting and downstream inventory replenishment decisions compared with time-series forecasting alone?"*

### Pipeline Architecture
```
UCI Online Retail II Data
   ├── Time-Series Branch ──> Daily SKU Demand (Calendar-Complete) ──> DemandForecastAgent (Prophet)
   └── Basket Mining Branch ──> Invoice Baskets (Apriori Mining)  ──> CustomerAgent (Association Rules)
                                                                             │
                                                                             ▼
                                                                  InventoryAgent (ROP & Order Policy)
                                                                             │
                                                                             ▼
                                                                SupplyAgent (What-If Disruptions)
                                                                             │
                                                                             ▼
                                                         Retail Command Center Dashboard & Evaluation UI
```

---

## 🚀 Key Features & Research Rigor

- **Autonomous Multi-Agent Architecture:**
  - `CustomerAgent`: Analyzes purchase baskets, mines frequent itemsets via Apriori (support, confidence, lift), and isolates time-bounded product relationships.
  - `DemandForecastAgent`: Fits baseline Prophet models and association-aware models with additive regressors and UK Bank Holiday calendar flags.
  - `InventoryAgent`: Computes Reorder Points ($ROP$), dynamic safety stock, and non-double-counting order quantities ($Order = \max(BaseQty, Deficit) + DisruptionBuffer$).
  - `SupplyAgent`: Models supplier lead times, disruption stress scenarios, and capacity caps.
- **Scientific Leakage Prevention:**
  - **Zero Future Regressor Leakage:** Test-period demand of related SKUs is strictly prohibited from entering backtest folds. Future regressors use trailing historical means ($t \le T$).
  - **Zero Temporal MBA Leakage:** Association rules evaluated in historical backtest folds are mined strictly from transactions occurring *prior* to each fold's cutoff date ($t < T$).
- **Complete Calendar Continuity:**
  - Raw transaction data is automatically reindexed to a continuous, gap-free daily calendar where quiet days are populated with demand $y = 0$. This eliminates date misalignment between forecasts and ground truth.
- **Intermittent Demand & WAPE Metrics:**
  - Computes Mean Absolute Error (**MAE**), Root Mean Squared Error (**RMSE**), safe pointwise **MAPE**, and volume-weighted **WAPE** ($\sum |y - \hat{y}| / \sum y$).
  - Evaluates multi-SKU cohorts with paired **Wilcoxon signed-rank** non-parametric hypothesis tests.
- **Simulated Walk-Forward Inventory Trajectories:**
  - Models daily stock depletion, lead-time arrival delays, order triggers, and stockout occurrences driven independently by each forecast model.
- **Retail Command Center UI:**
  - Real-time React dashboard with **Store Manager** and **Research Scientist** perspective toggles.
  - Interactive association graphs, What-If simulation playground, and multi-SKU evaluation leaderboards.
- **Role-Based Access Control (RBAC):**
  - JWT-secured authentication supporting `admin` and `store_manager` roles.

---

## 🛠 Technology Stack

| Layer | Technologies |
|---|---|
| **Backend** | Python 3.11+, FastAPI, Uvicorn, SQLAlchemy, Pydantic v2 |
| **Machine Learning** | Prophet, CmdStanPy, NumPy, Pandas, PyTorch |
| **Data Mining** | Apriori Algorithm (Market Basket Analysis) |
| **Database** | SQLite locally (`dev.db`), PostgreSQL 16 via Docker Compose |
| **Frontend** | React 18, Vite, Axios, Recharts, React Router v6 |
| **Authentication** | Direct `bcrypt` password hashing, python-jose (JWT) |
| **Testing** | Standalone Python test runner (31 automated unit & math validation tests) |

---

## 📋 Prerequisites

Before running the project locally, ensure you have:
- **Python:** Version 3.11 or newer (Python 3.11 – 3.13 supported)
- **Node.js:** Version 18.0 or newer and `npm`
- **Git**
- *(Optional)* **Docker & Docker Compose** (only required if running with PostgreSQL)

---

## ⚡ Quick Start Guide (Local Development)

### 1. Clone the Repository
```bash
git clone https://github.com/Crimsonbeetle/cmpe-295a-masters-project.git
cd cmpe-295a-masters-project
```

---

### 2. Backend Setup

1. **Navigate to the backend directory and create a virtual environment:**
   ```bash
   cd backend
   python3 -m venv .venv
   source .venv/bin/activate
   ```
   *(On Windows PowerShell: `.venv\Scripts\Activate.ps1`)*

2. **Install dependencies:**
   ```bash
   pip install --upgrade pip
   pip install -r requirements.txt
   ```

3. **Configure environment variables:**
   ```bash
   cp .env.example .env
   ```
   *(The default `.env` works out-of-the-box with local SQLite `dev.db`. If you want to use PostgreSQL, update `DATABASE_URL` in `.env`.)*

4. **Load the Online Retail II Dataset & Initialize Database:**
   Ensure `online_retail_II.xlsx` is placed under `backend/data/` (or use existing initialized `backend/dev.db`). Run the data loader script:
   ```bash
   PYTHONPATH=. python scripts/load_online_retail_ii.py --replace --mine-associations
   ```
   *This script parses the transactions, creates tables, loads SKU sales history, populates invoice baskets, and mines the initial association rules.*

5. **Start the FastAPI Backend Server:**
   ```bash
   export MPLCONFIGDIR=/tmp
   PYTHONPATH=. uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
   ```
   The API will be live at:
   - **Base API & Health Check:** [http://127.0.0.1:8000/health](http://127.0.0.1:8000/health)
   - **Interactive Swagger Docs:** [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)
   - **ReDoc Documentation:** [http://127.0.0.1:8000/redoc](http://127.0.0.1:8000/redoc)

---

### 3. Frontend Setup

In a **separate terminal window**:

1. **Navigate to the frontend directory:**
   ```bash
   cd frontend
   ```

2. **Install Node dependencies:**
   ```bash
   npm install
   ```

3. **Start the Vite development server:**
   ```bash
   npm run dev
   ```

4. **Open the Dashboard in your browser:**
   Navigate to: **[http://localhost:5173](http://localhost:5173)**

---

### 4. Account Access & Role Initialization

Navigate to [http://localhost:5173/register](http://localhost:5173/register) to create your initial account.

> **Bootstrap Security Note:** In a fresh database, the first registered user is automatically provisioned with the **Administrator** role (`admin`). Subsequent user accounts receive standard role assignments governed by RBAC.

---

## 🧪 Running Automated Tests

The repository includes a comprehensive, zero-dependency test runner validating forecasting leakage constraints, calendar completion, inventory policies, and statistical math:

```bash
cd backend
export MPLCONFIGDIR=/tmp
PYTHONPATH=. .venv/bin/python tests/run_tests.py
```

### What the Test Suite Verifies (31/31 Passing):
- **`test_market_basket.py`:** Transaction grouping, support, confidence, lift, candidate threshold filtering.
- **`test_inventory_agent_logic.py`:** Reorder trigger points, deficit non-double-counting, supplier disruption expansion, order caps.
- **`test_evaluation_metrics_math.py`:** MAE, RMSE, WAPE known-value math, zero-demand day inclusion, $\text{MAE} / \bar{y} \equiv \text{WAPE}$ equivalence proofs, and date-alignment verification.
- **`test_association_backtest_no_leakage.py`:** Verifies that future test-window demand cannot leak into future regressors, and time-bounded MBA rules strictly exclude future transactions.
- **`test_auth_and_roles.py`:** Password hashing, JWT token validation, role normalization, and RBAC endpoint guards.

To build the frontend production distribution:
```bash
cd frontend
npm run build
```

---

## 🐳 Running with Docker Compose (PostgreSQL Alternative)

To run the full stack with a dedicated PostgreSQL 16 database:

```bash
# Build and start services
docker-compose up --build

# In a separate terminal, run dataset ingestion inside the container:
docker-compose exec api python scripts/load_online_retail_ii.py --replace --mine-associations
```

The database container will persist data in the `retail_pg_data` Docker volume.

---

## 📁 Repository Directory Structure

```
cmpe-295a-masters-project/
├── backend/
│   ├── app/
│   │   ├── agents/            # DemandForecastAgent, InventoryAgent, CustomerAgent, SupplyAgent
│   │   ├── core/              # Security, JWT helpers, password hashing
│   │   ├── deps/              # FastAPI auth dependencies and role guards
│   │   ├── models/            # SQLAlchemy database models
│   │   ├── routes/            # FastAPI API routers (auth, forecast, inventory, evaluation, etc.)
│   │   ├── schemas/           # Pydantic request/response schemas
│   │   ├── services/          # Backtesting, sales timeseries, evaluation, market basket mining
│   │   ├── config.py          # App settings and environment configuration
│   │   ├── database.py        # SQLAlchemy engine and session management
│   │   └── main.py            # FastAPI application entrypoint
│   ├── data/                  # Local data storage (raw dataset files gitignored)
│   ├── scripts/               # Data loaders (load_online_retail_ii.py, seed scripts)
│   ├── tests/                 # Unit and integration test suites + run_tests.py
│   ├── .env.example           # Environment template
│   └── requirements.txt       # Python dependencies
├── frontend/
│   ├── src/
│   │   ├── components/        # Reusable UI widgets (cards, tables, charts, alerts)
│   │   ├── context/           # AuthContext, ViewModeContext (Manager vs Research)
│   │   ├── hooks/             # Custom React hooks (useForecastDimensions)
│   │   ├── pages/             # Dashboard, Products, Sales, Associations, Evaluation, Simulation, Users
│   │   ├── services/          # Axios API client bindings
│   │   └── utils/             # Formatters, inventory math, forecastQuality heuristics
│   ├── index.html             # Application HTML shell
│   ├── package.json           # Node.js dependencies and scripts
│   └── vite.config.js         # Vite configuration with API proxy
├── meetings/                  # Official weekly team and advisor meeting records
├── docker-compose.yml         # Container definitions for Postgres and API
├── .gitignore                 # Enforced exclusions (no secrets, databases, or raw data)
└── README.md                  # Comprehensive project documentation
```

---

## 🗂 Project Meeting Logs

All official project meeting notes, weekly agendas, advisor reviews, and action items are tracked in the [`/meetings/`](file:///Users/muqtadir/Desktop/cmpe-295a-masters-project/meetings) folder.

---

## 👥 Master's Project Team

- **Sriram Lakumarapu**
- **Vignesh Jetty Ravi**
- **Abdul Muqtadir Mohammed**

**Faculty Advisor:** Prof. Chandrasekar Vuppalapati  
*San José State University — CMPE 295A Master's Project*
