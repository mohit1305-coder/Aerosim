# AeroSim REST & WebSocket API Reference (`/api/v1`)

## Health
- `GET /api/v1/health` — Database status, storage backend, and OpenFOAM/Gmsh/ParaView/Docker runtime capability flags.

## Authentication & RBAC
- `POST /api/v1/auth/register` — Register account, provision organization, return JWT access + refresh pair.
- `POST /api/v1/auth/login` — Authenticate with Argon2id verification and audit log.
- `POST /api/v1/auth/refresh` — Rotate refresh token (with reuse detection).
- `POST /api/v1/auth/logout` — Revoke refresh token(s).
- `GET /api/v1/auth/me`, `PUT /api/v1/auth/me` — Profile and organizations.
- `GET /api/v1/auth/sessions`, `DELETE /api/v1/auth/sessions/{id}` — Session management.
- `POST /api/v1/auth/password-reset/request`, `POST /api/v1/auth/password-reset/confirm`
- `GET /api/v1/organizations`, `POST /api/v1/organizations`
- `GET /api/v1/admin/users`, `PUT /api/v1/admin/users/{id}/role`, `GET /api/v1/admin/audit-logs`

## Vehicles & 3D Geometry
- `GET /api/v1/vehicles`, `POST /api/v1/vehicles`
- `GET /api/v1/vehicles/{id}`, `PUT /api/v1/vehicles/{id}`, `DELETE /api/v1/vehicles/{id}`
- `POST /api/v1/vehicles/{id}/duplicate`, `POST /api/v1/vehicles/{id}/versions`
- `POST /api/v1/vehicles/{id}/geometry` — Validate & store STL/OBJ/GLB/GLTF/STEP in object storage.
- `GET /api/v1/vehicles/{id}/geometries/{geo_id}/download`

## Physics Engine
- `POST /api/v1/physics/calculate` — Analytical drag, power, dynamic pressure, yaw-adjusted Cd, and speed sweep.
- `POST /api/v1/physics/wind-analysis` — Constant, dynamic gust, and custom wind profiles.
- `POST /api/v1/physics/air-density` — Moist-air density & viscosity from temperature, pressure, humidity, altitude.
- `POST /api/v1/physics/estimate-cd` — Empirical Cd estimation from validated measured/CFD forces.

## Experiments, Analytics & Reports
- `GET /api/v1/experiments`, `POST /api/v1/experiments`, `GET /api/v1/experiments/{id}`, `PUT /api/v1/experiments/{id}`
- `POST /api/v1/experiments/{id}/scenarios`, `POST /api/v1/experiments/{id}/versions`
- `GET /api/v1/analytics/overview`, `GET /api/v1/analytics/compare`
- `GET /api/v1/reports`, `POST /api/v1/reports`, `GET /api/v1/reports/{id}`, `GET /api/v1/reports/{id}/download`

## OpenFOAM CFD
- `POST /api/v1/simulations`, `GET /api/v1/simulations`, `GET /api/v1/simulations/{id}`
- `GET /api/v1/simulations/{id}/results`, `GET /api/v1/simulations/{id}/case-bundle`, `POST /api/v1/simulations/{id}/cancel`
- `WS /api/v1/ws/simulations/{id}`

## IoT Sensors & Telemetry
- `GET /api/v1/sensors/devices`, `POST /api/v1/sensors/devices`, `POST /api/v1/sensors/devices/{id}/connect`, `disconnect`, `calibrate`
- `GET /api/v1/sensors/sessions`, `POST /api/v1/sensors/sessions`, `POST /api/v1/sensors/sessions/{id}/state`, `coast-down`
- `POST /api/v1/telemetry`, `GET /api/v1/telemetry/{session_id}`, `GET /api/v1/telemetry/{session_id}/export-csv`

## AI & Machine Learning
- `GET /api/v1/ai/models`, `POST /api/v1/ai/predict`, `POST /api/v1/ai/evaluate`, `POST /api/v1/ai/optimize`, `POST /api/v1/ai/assistant`
