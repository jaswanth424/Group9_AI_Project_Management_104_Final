"""Application factory. Run with:  uvicorn app.main:create_app --factory --reload"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select

from . import settings_svc
from .audit import router as audit_router
from .auth.routes import router as auth_router
from .config import AppSettings
from .db import make_session_factory
from .holdout import HoldoutStore
from .meta_routes import router as meta_router
from .models import ReferenceRun
from .scoring.artifacts import check_versions, load_bundle
from .scoring.reference import run_reference, tradeoff_curve
from .scoring.scorer import Scorer
from .seed import seed_database
from .sim.engine import SimulationEngine
from .sim.routes import router as sim_router
from .sim.runner import SimRunner

log = logging.getLogger("rsim")


def _ensure_reference_run(db, scorer: Scorer, holdout: HoldoutStore) -> None:
    """Score the whole held-out file once per model version (parity check and trade-off curve)."""
    version = scorer.bundle.model_version
    if db.scalars(select(ReferenceRun).where(ReferenceRun.model_version == version)).first():
        return
    weights = scorer.bundle.decision_weights
    proba = scorer.predict_proba(holdout.features)
    metrics = run_reference(scorer, holdout, weights)
    db.add(ReferenceRun(model_version=version, weights=list(weights), metrics=metrics.as_dict(),
                        tradeoff=tradeoff_curve(proba, holdout.labels)))
    db.commit()


def create_app(settings: AppSettings | None = None) -> FastAPI:
    settings = settings or AppSettings()
    check_versions(settings.versions_path if settings.versions_path.exists() else None)
    bundle = load_bundle(settings.model_path)
    holdout = HoldoutStore(settings.holdout_path)
    missing = [c for c in bundle.raw_columns if c not in holdout.features.columns]
    if missing:
        raise RuntimeError(f"Held-out file lacks model fields: {missing}")
    scorer = Scorer(bundle)

    if settings.db_url.startswith("sqlite:///"):
        Path(settings.db_url.removeprefix("sqlite:///")).parent.mkdir(parents=True, exist_ok=True)
    session_factory = make_session_factory(settings.db_url)
    with session_factory() as db:
        defaults = settings_svc.get_active(db).data
        seed_database(db, defaults, settings.seed)
        _ensure_reference_run(db, scorer, holdout)
    engine = SimulationEngine(session_factory, scorer, holdout)
    runner = SimRunner(engine)

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        if settings.start_runner:
            runner.start()
        yield
        await runner.stop()

    app = FastAPI(title="Readmission Risk Simulation", lifespan=lifespan)
    app.state.settings = settings
    app.state.session_factory = session_factory
    app.state.bundle = bundle
    app.state.scorer = scorer
    app.state.holdout = holdout
    app.state.engine = engine
    app.state.runner = runner

    for router in (auth_router, audit_router, meta_router, sim_router):
        app.include_router(router)

    @app.get("/api/health")
    def health():
        return {"ok": True, "model_version": bundle.model_version, "is_standin": bundle.is_standin}

    # Serve the built front end when it exists (for hosting the app as one program)
    dist = settings.frontend_dist
    if (dist / "index.html").exists():
        app.mount("/assets", StaticFiles(directory=dist / "assets"), name="assets")

        @app.get("/{path:path}", include_in_schema=False)
        def spa(path: str):
            target = dist / path
            if path and target.is_file() and dist in target.resolve().parents:
                return FileResponse(target)
            return FileResponse(dist / "index.html")

    if bundle.is_standin:
        log.warning("Running on the DEVELOPMENT STAND-IN model, not the team's model.")
    return app
