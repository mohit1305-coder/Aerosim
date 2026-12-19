# AeroSim — Automotive Aerodynamic Drag Testing, CFD & Telemetry Platform

AeroSim is a full-stack automotive engineering platform combining analytical aerodynamic physics, OpenFOAM CFD case orchestration & post-processing, interactive Three.js 3D CAD/CFD visualization, MQTT sensor telemetry & coast-down road-load analysis, AI drag prediction/optimization, and ReportLab PDF/CSV reporting.

## Architecture & Modules
- **Frontend (`frontend/`)**: React 19, TypeScript, Vite, Tailwind CSS, Three.js / React Three Fiber, Recharts, Zustand, Axios, Lucide React.
- **Backend (`backend/`)**: FastAPI, SQLAlchemy 2.0 (UUID PostgreSQL schema), Alembic migrations, Argon2id + HS256 JWT + RBAC (`Administrator`, `Engineer`, `Researcher`, `Student`, `Viewer`), SlowAPI rate limiting, Celery + Redis.
- **CFD (`cfd/`)**: OpenFOAM v2312 (`simpleFoam`, `pimpleFoam`, `blockMesh`, `snappyHexMesh`, `checkMesh`, `forceCoeffs`), Gmsh (`ahmed_body_25deg.geo`), and VTK/ParaView JSON decimation (`extract_vtk_fields.py`).
- **IoT (`iot/`)**: Eclipse Mosquitto MQTT broker configuration and Paho-MQTT bridge (`mqtt_bridge.py`).
- **ML (`ml/`)**: Scikit-learn / XGBoost / Optuna drag surrogate & optimization pipeline (with explicit `SYNTHETIC_DEV` vs validated data provenance).

## Quick Start (Docker Compose)
1. Copy environment variables and replace `JWT_SECRET_KEY` with a secure random secret:
   ```bash
   cp .env.example .env
   ```
2. Start PostgreSQL, Redis, MinIO, Mosquitto, Backend, Celery Worker, and Frontend:
   ```bash
   docker compose up -d --build
   ```
3. Optional: enable the isolated OpenFOAM + Gmsh + VTK container profile:
   ```bash
   docker compose --profile cfd up -d --build
   ```
4. Open the application:
   - Frontend: `http://localhost:5173`
   - Backend API Docs (Swagger/OpenAPI): `http://localhost:8000/docs`

## Local Development (Without Docker)
### Backend
```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate | Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

### Frontend
```bash
cd frontend
npm install
npm run dev
```

## Running Tests
```bash
cd backend
python -m unittest discover -s tests -v
```
When full dependencies (`fastapi`, `sqlalchemy`, `reportlab`) are installed, all API integration and PDF generation tests execute alongside the pure-Python physics, geometry, security, storage, CFD, IoT, and AI suites.
