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
from .admin_routes import router as admin_router
from .audit import router as audit_router
from .auth.routes import router as auth_router
from .clinical_routes import router as clinical_router
from .config import AppSettings
from .dates import now_hour
from .db import make_session_factory
from .governance import ReferenceData
from .holdout import HoldoutStore
from .manual_routes import router as manual_router
from .meta_routes import router as meta_router
from .metrics import Baseline
from .models import ReferenceRun
from .oversight_routes import router as oversight_router
from .overview_routes import router as overview_router
from .scoring.artifacts import check_versions, load_bundle
from .scoring.reference import metrics_for, tradeoff_curve
from .scoring.scorer import Scorer
from .seed import seed_database
from .sim.engine import SimulationEngine
from .sim.routes import router as sim_router
from .sim.runner import SimRunner

log = logging.getLogger("rsim")

# Let route results carry numpy scalars (from pandas and scikit-learn) without hand conversion
import numpy as _np  # noqa: E402
from fastapi import encoders as _encoders  # noqa: E402

for _t, _f in ((_np.bool_, bool), (_np.int64, int), (_np.int32, int), (_np.float32, float), (_np.float64, float)):
    _encoders.ENCODERS_BY_TYPE[_t] = _f


def _ensure_reference_run(db, scorer: Scorer, holdout: HoldoutStore, proba) -> None:
    """Score the whole held-out file once per model version (parity check and trade-off curve)."""
    version = scorer.bundle.model_version
    if db.scalars(select(ReferenceRun).where(ReferenceRun.model_version == version)).first():
        return
    weights = scorer.bundle.decision_weights
    pred = scorer.classify(proba, weights)
    metrics = metrics_for(holdout.labels, proba, pred)
    db.add(ReferenceRun(model_version=version, weights=list(weights), metrics=metrics.as_dict(),
                        tradeoff=tradeoff_curve(proba, holdout.labels)))
    db.commit()


def _baseline(settings: AppSettings, bundle, defaults: dict) -> Baseline:
    import pandas as pd

    path = settings.baseline_path
    if path.exists():
        frame = pd.read_csv(path, keep_default_na=False, na_values=[""])
    else:
        log.warning("Training baseline %s not found. Drift is measured against the held-out file.", path.name)
        frame = HoldoutStore(settings.holdout_path).features
    fields = sorted(set(defaults["rules"]["psi_key_predictors"]) | set(bundle.raw_columns))
    return Baseline.from_frame(frame, fields)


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
    proba = scorer.predict_proba(holdout.features)
    with session_factory() as db:
        defaults = settings_svc.get_active(db).data
        seed_database(db, defaults, settings.seed)
        _ensure_reference_run(db, scorer, holdout, proba)
    engine = SimulationEngine(session_factory, scorer, holdout)
    engine.limit_hour = now_hour
    baseline = _baseline(settings, bundle, defaults)
    engine.baseline = baseline
    runner = SimRunner(engine)

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        if settings.start_runner:
            runner.start()
        yield
        await runner.stop()

    app = FastAPI(title="Readmission Risk", lifespan=lifespan)
    app.state.settings = settings
    app.state.session_factory = session_factory
    app.state.bundle = bundle
    app.state.scorer = scorer
    app.state.holdout = holdout
    app.state.engine = engine
    app.state.runner = runner
    app.state.reference = ReferenceData(proba, holdout.labels, holdout.features, bundle.is_standin)
    app.state.baseline = baseline
    app.state.load_test = None

    for router in (auth_router, audit_router, meta_router, sim_router, clinical_router, oversight_router,
                   admin_router, overview_router, manual_router):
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
            # The page must always be checked again, or a browser keeps running an old build after an update.
            # Files under /assets have a new name on every build, so they can be cached.
            return FileResponse(dist / "index.html", headers={"Cache-Control": "no-cache"})

    if bundle.is_standin:
        log.warning("Running on the DEVELOPMENT STAND-IN model, not the team's model.")
    return app
