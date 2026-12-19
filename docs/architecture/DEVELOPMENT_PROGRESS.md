# AeroSim Development Progress & Engineering Log

## Completed Phases
- [x] **Phase 1 — Foundation & Auth**: Monorepo (`AeroSim/`), `.env.example`, `.gitignore`, `docker-compose.yml`, normalized 29-table UUID PostgreSQL schema + Alembic migration `0001_initial_schema`, Argon2id + HS256 JWT + refresh rotation + RBAC + audit logging, React/TypeScript/Tailwind collapsible 15-route workstation shell.
- [x] **Phase 2 — Vehicle Management & 3D Studio**: Vehicle CRUD, search/filter, duplication, immutable design versions, STL/OBJ/GLB/GLTF/STEP validation & object storage, Three.js interactive 3D studio with camera presets.
- [x] **Phase 3 — Physics & Wind Simulator**: Drag force, power, dynamic pressure, energy, inverse $C_d$, moist-air density, vector relative wind & yaw adjustments, Drag Calculator & Three.js Wind Vector Simulator.
- [x] **Phase 4 — Experiments, Analytics, Comparison & Reports**: Versioned experiments, DB-backed KPI overview with honest empty state, Three-Way Comparison Studio, ReportLab PDF + CSV exporter with provenance labels.
- [x] **Phase 5 — Professional CFD Module**: OpenFOAM v2312 case dictionary builder (`simpleFoam`/`pimpleFoam`, `blockMesh`, `snappyHexMesh`, moving ground, rotating wheels, `forceCoeffs`), blockage-ratio validator, `checkMesh`/residual/convergence validator, Celery/Redis worker + isolated Docker CFD container, Ahmed body benchmark, VTK field extractor, CFD Workspace & Mesh Inspector UI.
- [x] **Phase 6 — Real-World Testing & IoT**: Sensor registration, calibration, Mosquitto MQTT bridge, missing-sample & anomaly detection, coast-down road-load $C_d$ extraction, Live Testing dashboard.
- [x] **Phase 7 — AI & Machine Learning Lab**: Drag predictor with uncertainty & OOD applicability warnings, explicit `SYNTHETIC_DEV` dataset labeling, Optuna/coordinate aerodynamic optimizer (`REQUIRES_CFD_OR_EXPERIMENTAL_VALIDATION`), data-grounded engineering assistant.
- [x] **Phase 8 — Hardening & Documentation**: TLS Nginx config, API reference, engineering validation guide, and full `README.md`.

## Verified Tests (Offline Sandbox)
- Executed `python -m compileall -q app tests` (exit code 0 across all Python files).
- Executed `python -m unittest discover -s tests -v`: 32 unit tests passed (`test_security`, `test_storage`, `test_geometry`, `test_physics`, `test_reporting` CSV, `test_cfd`, `test_iot`, `test_ai`); 2 optional-library integration tests (`test_auth_api` needing FastAPI/SQLAlchemy and `test_pdf_generation` needing ReportLab) were cleanly skipped because PyPI/npm network installation is unavailable in the offline sandbox.

## Pending Host/Online Execution Steps
- Install backend packages (`pip install -r backend/requirements.txt`) and run `alembic upgrade head` + full `pytest` suite.
- Install frontend packages (`cd frontend && npm install && npm run build`).
- Launch Docker services (`docker compose up -d --build`) and optional CFD container (`docker compose --profile cfd up -d --build`).
