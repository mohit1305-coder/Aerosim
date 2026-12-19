"""Vehicle management, versioning, duplication, and 3D CAD geometry API endpoints."""

from pathlib import Path
from typing import Optional
import uuid

from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    Query,
    Response,
    UploadFile,
    status,
)
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import AuthContext, get_auth_context, require_roles
from app.core.config import settings
from app.core.database import get_db
from app.core.security import UserRole
from app.core.storage import StorageError, storage
from app.models.vehicle import Vehicle, VehicleGeometry, VehicleSpec, VehicleVersion
from app.schemas.vehicle import (
    VehicleCreate,
    VehicleGeometryOut,
    VehicleListResponse,
    VehicleOut,
    VehicleUpdate,
    VehicleVersionCreate,
    VehicleVersionOut,
)
from app.services.geometry import GeometryValidationError, validate_and_inspect_geometry

router = APIRouter(prefix="/vehicles", tags=["Vehicles & 3D Geometry"])


def _get_org_vehicle(db: Session, vehicle_id: uuid.UUID, org_id: uuid.UUID) -> Vehicle:
    vehicle = db.scalar(
        select(Vehicle)
        .options(
            selectinload(Vehicle.specs),
            selectinload(Vehicle.geometries),
            selectinload(Vehicle.versions),
        )
        .where(Vehicle.id == vehicle_id, Vehicle.organization_id == org_id)
    )
    if not vehicle:
        raise HTTPException(status_code=404, detail="Vehicle not found in organization.")
    return vehicle


def _create_version_snapshot(
    db: Session,
    vehicle: Vehicle,
    label: str,
    geometry_id: Optional[uuid.UUID] = None,
    notes: Optional[str] = None,
) -> VehicleVersion:
    current_max = db.scalar(
        select(func.max(VehicleVersion.version_number)).where(
            VehicleVersion.vehicle_id == vehicle.id
        )
    )
    next_num = (current_max or 0) + 1
    specs = vehicle.specs
    snapshot = {
        "manufacturer": vehicle.manufacturer,
        "model": vehicle.model,
        "year": vehicle.year,
        "category": vehicle.category,
        "specs": {
            "mass_kg": specs.mass_kg if specs else None,
            "length_m": specs.length_m if specs else None,
            "width_m": specs.width_m if specs else None,
            "height_m": specs.height_m if specs else None,
            "frontal_area_m2": specs.frontal_area_m2 if specs else None,
            "reference_cd": specs.reference_cd if specs else None,
            "ground_clearance_m": specs.ground_clearance_m if specs else None,
            "wheel_diameter_m": specs.wheel_diameter_m if specs else None,
            "tire_width_m": specs.tire_width_m if specs else None,
            "underbody_config": specs.underbody_config if specs else None,
        },
    }
    version = VehicleVersion(
        vehicle_id=vehicle.id,
        geometry_id=geometry_id,
        version_number=next_num,
        version_label=label,
        snapshot_json=snapshot,
        notes=notes,
    )
    db.add(version)
    return version


@router.get("", response_model=VehicleListResponse)
def list_vehicles(
    q: Optional[str] = Query(default=None, max_length=120),
    category: Optional[str] = Query(default=None, max_length=64),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
):
    """Search and filter vehicles within the active organization."""
    stmt = (
        select(Vehicle)
        .options(
            selectinload(Vehicle.specs),
            selectinload(Vehicle.geometries),
            selectinload(Vehicle.versions),
        )
        .where(Vehicle.organization_id == ctx.organization_id)
    )
    count_stmt = select(func.count(Vehicle.id)).where(
        Vehicle.organization_id == ctx.organization_id
    )

    if category:
        stmt = stmt.where(Vehicle.category == category)
        count_stmt = count_stmt.where(Vehicle.category == category)
    if q:
        pattern = f"%{q.strip()}%"
        cond = or_(
            Vehicle.manufacturer.ilike(pattern),
            Vehicle.model.ilike(pattern),
            Vehicle.description.ilike(pattern),
        )
        stmt = stmt.where(cond)
        count_stmt = count_stmt.where(cond)

    total = db.scalar(count_stmt) or 0
    items = db.scalars(
        stmt.order_by(Vehicle.updated_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    return VehicleListResponse(items=items, total=total, page=page, page_size=page_size)


@router.post("", response_model=VehicleOut, status_code=status.HTTP_201_CREATED)
def create_vehicle(
    payload: VehicleCreate,
    ctx: AuthContext = Depends(
        require_roles(UserRole.ENGINEER, UserRole.RESEARCHER, UserRole.STUDENT)
    ),
    db: Session = Depends(get_db),
):
    """Register a new vehicle and create its initial v1 design snapshot."""
    vehicle = Vehicle(
        organization_id=ctx.organization_id,
        created_by=ctx.user.id,
        manufacturer=payload.manufacturer.strip(),
        model=payload.model.strip(),
        year=payload.year,
        category=payload.category.value,
        description=payload.description,
    )
    db.add(vehicle)
    db.flush()

    spec = VehicleSpec(vehicle_id=vehicle.id, **payload.specs.model_dump())
    db.add(spec)
    db.flush()
    vehicle.specs = spec

    _create_version_snapshot(db, vehicle, label="v1.0-baseline", notes="Initial vehicle baseline")
    db.commit()
    return _get_org_vehicle(db, vehicle.id, ctx.organization_id)


@router.get("/{vehicle_id}", response_model=VehicleOut)
def get_vehicle(
    vehicle_id: uuid.UUID,
    ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
):
    """Fetch complete details, specs, geometries, and versions for a vehicle."""
    return _get_org_vehicle(db, vehicle_id, ctx.organization_id)


@router.put("/{vehicle_id}", response_model=VehicleOut)
def update_vehicle(
    vehicle_id: uuid.UUID,
    payload: VehicleUpdate,
    ctx: AuthContext = Depends(
        require_roles(UserRole.ENGINEER, UserRole.RESEARCHER, UserRole.STUDENT)
    ),
    db: Session = Depends(get_db),
):
    """Update vehicle metadata and physical specifications."""
    vehicle = _get_org_vehicle(db, vehicle_id, ctx.organization_id)
    if payload.manufacturer is not None:
        vehicle.manufacturer = payload.manufacturer.strip()
    if payload.model is not None:
        vehicle.model = payload.model.strip()
    if payload.year is not None:
        vehicle.year = payload.year
    if payload.category is not None:
        vehicle.category = payload.category.value
    if payload.description is not None:
        vehicle.description = payload.description

    if payload.specs is not None:
        if vehicle.specs is None:
            vehicle.specs = VehicleSpec(vehicle_id=vehicle.id, **payload.specs.model_dump())
            db.add(vehicle.specs)
        else:
            for field, val in payload.specs.model_dump().items():
                setattr(vehicle.specs, field, val)

    db.commit()
    return _get_org_vehicle(db, vehicle.id, ctx.organization_id)


@router.delete("/{vehicle_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_vehicle(
    vehicle_id: uuid.UUID,
    ctx: AuthContext = Depends(require_roles(UserRole.ENGINEER, UserRole.RESEARCHER)),
    db: Session = Depends(get_db),
):
    """Delete a vehicle and remove its stored 3D geometries."""
    vehicle = _get_org_vehicle(db, vehicle_id, ctx.organization_id)
    for geo in vehicle.geometries:
        storage.delete(geo.storage_key)
        if geo.preview_storage_key:
            storage.delete(geo.preview_storage_key)
    db.delete(vehicle)
    db.commit()


@router.post("/{vehicle_id}/duplicate", response_model=VehicleOut, status_code=status.HTTP_201_CREATED)
def duplicate_vehicle(
    vehicle_id: uuid.UUID,
    ctx: AuthContext = Depends(
        require_roles(UserRole.ENGINEER, UserRole.RESEARCHER, UserRole.STUDENT)
    ),
    db: Session = Depends(get_db),
):
    """Duplicate an existing vehicle configuration for A/B aerodynamic design studies."""
    src = _get_org_vehicle(db, vehicle_id, ctx.organization_id)
    clone = Vehicle(
        organization_id=ctx.organization_id,
        created_by=ctx.user.id,
        manufacturer=src.manufacturer,
        model=f"{src.model} (Copy)",
        year=src.year,
        category=src.category,
        description=src.description,
    )
    db.add(clone)
    db.flush()

    if src.specs:
        clone_spec = VehicleSpec(
            vehicle_id=clone.id,
            mass_kg=src.specs.mass_kg,
            length_m=src.specs.length_m,
            width_m=src.specs.width_m,
            height_m=src.specs.height_m,
            frontal_area_m2=src.specs.frontal_area_m2,
            reference_cd=src.specs.reference_cd,
            ground_clearance_m=src.specs.ground_clearance_m,
            wheel_diameter_m=src.specs.wheel_diameter_m,
            tire_width_m=src.specs.tire_width_m,
            underbody_config=src.specs.underbody_config,
            metadata_json=src.specs.metadata_json,
        )
        db.add(clone_spec)
        db.flush()
        clone.specs = clone_spec

    _create_version_snapshot(
        db, clone, label="v1.0-cloned", notes=f"Duplicated from vehicle {src.id}"
    )
    db.commit()
    return _get_org_vehicle(db, clone.id, ctx.organization_id)


@router.post("/{vehicle_id}/versions", response_model=VehicleVersionOut, status_code=status.HTTP_201_CREATED)
def create_vehicle_version(
    vehicle_id: uuid.UUID,
    payload: VehicleVersionCreate,
    ctx: AuthContext = Depends(
        require_roles(UserRole.ENGINEER, UserRole.RESEARCHER, UserRole.STUDENT)
    ),
    db: Session = Depends(get_db),
):
    """Save a reproducible immutable vehicle design version."""
    vehicle = _get_org_vehicle(db, vehicle_id, ctx.organization_id)
    version = _create_version_snapshot(
        db,
        vehicle,
        label=payload.version_label.strip(),
        geometry_id=payload.geometry_id,
        notes=payload.notes,
    )
    db.commit()
    db.refresh(version)
    return version


@router.post("/{vehicle_id}/geometry", response_model=VehicleGeometryOut, status_code=status.HTTP_201_CREATED)
async def upload_vehicle_geometry(
    vehicle_id: uuid.UUID,
    file: UploadFile = File(...),
    ctx: AuthContext = Depends(
        require_roles(UserRole.ENGINEER, UserRole.RESEARCHER, UserRole.STUDENT)
    ),
    db: Session = Depends(get_db),
):
    """Upload, validate, and persist a 3D vehicle CAD/mesh file in object storage."""
    vehicle = _get_org_vehicle(db, vehicle_id, ctx.organization_id)
    raw_bytes = await file.read()
    safe_name = Path(file.filename or "model.stl").name

    try:
        inspection = validate_and_inspect_geometry(
            safe_name, raw_bytes, max_size_mb=settings.MAX_GEOMETRY_UPLOAD_MB
        )
    except GeometryValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    geo_id = uuid.uuid4()
    storage_key = f"org/{ctx.organization_id}/vehicles/{vehicle.id}/geometries/{geo_id}_{safe_name}"
    storage.put_bytes(storage_key, raw_bytes)

    preview_key = None
    if inspection.preview_stl_bytes:
        preview_key = f"org/{ctx.organization_id}/vehicles/{vehicle.id}/geometries/{geo_id}_preview.stl"
        storage.put_bytes(preview_key, inspection.preview_stl_bytes)

    geo = VehicleGeometry(
        id=geo_id,
        vehicle_id=vehicle.id,
        file_name=safe_name,
        file_format=inspection.file_format,
        storage_key=storage_key,
        preview_storage_key=preview_key,
        file_size_bytes=inspection.file_size_bytes,
        sha256_hash=inspection.sha256_hash,
        bbox_min_json=inspection.bbox_min,
        bbox_max_json=inspection.bbox_max,
        triangle_count=inspection.triangle_count,
        validation_status=inspection.validation_status,
        validation_notes=inspection.validation_notes,
    )
    db.add(geo)
    db.commit()
    db.refresh(geo)
    return geo


@router.get("/{vehicle_id}/geometries/{geometry_id}/download")
def download_vehicle_geometry(
    vehicle_id: uuid.UUID,
    geometry_id: uuid.UUID,
    preview: bool = Query(default=False),
    ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
):
    """Stream stored 3D geometry bytes for Three.js viewer or CFD export."""
    vehicle = _get_org_vehicle(db, vehicle_id, ctx.organization_id)
    geo = next((g for g in vehicle.geometries if g.id == geometry_id), None)
    if not geo:
        raise HTTPException(status_code=404, detail="Geometry file not found.")

    target_key = geo.preview_storage_key if (preview and geo.preview_storage_key) else geo.storage_key
    try:
        payload = storage.get_bytes(target_key)
    except StorageError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    return Response(
        content=payload,
        media_type="application/octet-stream",
        headers={"Content-Disposition": f'inline; filename="{geo.file_name}"'},
    )
