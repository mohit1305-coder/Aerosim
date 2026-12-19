# OpenFOAM, Gmsh & ParaView CFD Setup Guide (Linux / WSL2 / Docker)

AeroSim **never** fakes CFD simulations. Genuine Navier-Stokes solutions require **OpenFOAM (v2312+)**, **Gmsh**, and **VTK/ParaView**.

## Option 1: Docker CFD Profile (Recommended on Windows & Linux)
1. Enable WSL2 and start Docker Desktop.
2. Build and start the CFD runner container alongside the AeroSim stack:
   ```bash
   docker compose --profile cfd up -d --build
   ```
3. Set `CFD_EXECUTION_MODE=docker` in `.env`.

## Option 2: Native WSL2 / Ubuntu Installation
```bash
sudo apt-get update
sudo apt-get install -y openfoam2312-default gmsh paraview python3-vtk9
source /usr/lib/openfoam/openfoam2312/etc/bashrc
```
Verify binaries are on `PATH`:
```bash
which simpleFoam pimpleFoam blockMesh snappyHexMesh checkMesh gmsh pvpython
```
Set `CFD_EXECUTION_MODE=native` in `.env`.

## Offline Case Generation Mode
When OpenFOAM is unavailable on the host, AeroSim validates the domain blockage ratio, computes turbulence boundary conditions, and produces a complete downloadable `.tar.gz` OpenFOAM case archive via `GET /api/v1/simulations/{id}/case-bundle`.
