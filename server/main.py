import asyncio
import os
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session
from server.database import Base, engine, SessionLocal, init_db
from server.models import User, SensorData
from server.auth import hash_password, verify_password, create_access_token, get_current_user
from server.schemas import LoginRequest, Token, SensorDataList, SensorDataOut, ChartSeries, ChartPoint, ConfigOut, ConfigIn, SensorDataCreate
from typing import Optional
from datetime import datetime
from sqlalchemy import func
from server.database import get_db
from server.config import update_env_file
from fastapi import Depends, HTTPException
from server.database import get_db
from server.logger import setup_logger
import importlib
from server.version import VERSION, BUILD_TIME

logger = setup_logger()
app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

os.makedirs("web", exist_ok=True)
app.mount("/web", StaticFiles(directory="web", html=True), name="web")

def _include(mod):
    try:
        m = importlib.import_module(mod)
        r = getattr(m, "router", None)
        if r:
            app.include_router(r)
    except Exception as e:
        logger.error(f"include failed {mod}: {e}")

_include("server.routers.auth")
_include("server.routers.data")
_include("server.routers.exports")

@app.post("/api/login", response_model=Token)
def login(body: LoginRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.username == body.username).first()
    if not user:
        raise HTTPException(status_code=401, detail="Invalid credentials")
    if not verify_password(body.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid credentials")
    token = create_access_token(user.username)
    return {"access_token": token, "token_type": "bearer"}

@app.on_event("startup")
async def on_startup():
    init_db(retries=20, delay=1.0)
    db: Session = SessionLocal()
    try:
        user = db.query(User).filter(User.username == "admin").first()
        if not user:
            ph = hash_password("admin123")
            user = User(username="admin", password_hash=ph)
            db.add(user)
            db.commit()
        else:
            try:
                ok = verify_password("admin123", user.password_hash)
            except Exception:
                ok = False
            if not ok:
                user.password_hash = hash_password("admin123")
                db.add(user)
                db.commit()
        try:
            from server.tasks import start_collector
            # Create a background task
            loop = asyncio.get_event_loop()
            loop.create_task(start_collector())
        except Exception as e:
            logger.error(f"Failed to start collector: {e}")
    finally:
        db.close()

@app.get("/api/health")
def health():
    return {"status": "ok"}

@app.get("/api/version")
def version_api():
    return {"version": VERSION, "build_time": BUILD_TIME}
