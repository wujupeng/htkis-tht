from datetime import datetime
from typing import Optional
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import select, func
from server.database import get_db
from server.models import SensorData
from server.schemas import SensorDataList, SensorDataOut, ChartSeries, ChartPoint, ConfigOut, ConfigIn, SensorDataCreate, NotifyTestIn
from server.auth import get_current_user
from server.notify import send_email
from server.config import update_env_file
from server.notify import send_email
from server.config import update_env_file

router = APIRouter(prefix="/api", tags=["data"])

@router.get("/latest", response_model=SensorDataOut)
def latest(db: Session = Depends(get_db)):
    item = db.query(SensorData)\
        .order_by(SensorData.created_at.desc())\
        .first()
    if not item:
        return SensorDataOut(id=0, temperature=None, humidity=None, source_url="", created_at=datetime.utcnow())
    return SensorDataOut(
        id=item.id,
        temperature=item.temperature,
        humidity=item.humidity,
        source_url=item.source_url,
        created_at=item.created_at,
    )

@router.get("/data", response_model=SensorDataList)
def list_data(
    page: int = 1,
    page_size: int = 20,
    start: Optional[datetime] = None,
    end: Optional[datetime] = None,
    min_humidity: Optional[float] = None,
    max_humidity: Optional[float] = None,
    min_temperature: Optional[float] = None,
    max_temperature: Optional[float] = None,
    db: Session = Depends(get_db),
):
    if start and start.tzinfo is not None:
        start = start.astimezone().replace(tzinfo=None)
    if end and end.tzinfo is not None:
        end = end.astimezone().replace(tzinfo=None)
    q = db.query(SensorData).filter(SensorData.temperature != None, SensorData.humidity != None)
    if start:
        q = q.filter(SensorData.created_at >= start)
    if end:
        q = q.filter(SensorData.created_at <= end)
    if min_humidity is not None:
        q = q.filter(SensorData.humidity >= min_humidity)
    if max_humidity is not None:
        q = q.filter(SensorData.humidity <= max_humidity)
    if min_temperature is not None:
        q = q.filter(SensorData.temperature >= min_temperature)
    if max_temperature is not None:
        q = q.filter(SensorData.temperature <= max_temperature)
    total = q.count()
    items = q.order_by(SensorData.created_at.desc()).offset((page - 1) * page_size).limit(page_size).all()
    out_items = [
        SensorDataOut(
            id=i.id,
            temperature=i.temperature,
            humidity=i.humidity,
            source_url=i.source_url,
            created_at=i.created_at,
        )
        for i in items
    ]
    return {"total": total, "items": out_items}

@router.get("/chart", response_model=ChartSeries)
def chart(
    start: Optional[datetime] = None,
    end: Optional[datetime] = None,
    limit: int = 500,
    db: Session = Depends(get_db),
):
    if start and start.tzinfo is not None:
        start = start.astimezone().replace(tzinfo=None)
    if end and end.tzinfo is not None:
        end = end.astimezone().replace(tzinfo=None)
    q = db.query(SensorData).filter(SensorData.temperature != None, SensorData.humidity != None)
    if start:
        q = q.filter(SensorData.created_at >= start)
    if end:
        q = q.filter(SensorData.created_at <= end)
    items = q.order_by(SensorData.created_at.asc()).limit(limit).all()
    points = [
        ChartPoint(timestamp=i.created_at, temperature=i.temperature, humidity=i.humidity) for i in items
    ]
    return {"points": points}

@router.post("/ingest", response_model=SensorDataOut)
def ingest(body: SensorDataCreate, db: Session = Depends(get_db), _user=Depends(get_current_user)):
    from server import storage
    obj = storage.save_reading(db, body.temperature, body.humidity, body.source_url)
    return SensorDataOut(
        id=obj.id,
        temperature=obj.temperature,
        humidity=obj.humidity,
        source_url=obj.source_url,
        created_at=obj.created_at,
    )

@router.post("/collector/start")
async def collector_start(_user=Depends(get_current_user)):
    from server import tasks
    ok = await tasks.start_collector()
    return {"running": tasks.collector_status(), "changed": ok}

@router.post("/collector/stop")
def collector_stop(_user=Depends(get_current_user)):
    from server import tasks
    ok = tasks.stop_collector()
    return {"running": tasks.collector_status(), "changed": ok}

@router.get("/collector/status")
def collector_status_api(_user=Depends(get_current_user)):
    from server import tasks
    return {"running": tasks.collector_status()}

@router.get("/collector/health")
def collector_health_api(_user=Depends(get_current_user)):
    from server import tasks
    return tasks.collector_health()

@router.get("/config", response_model=ConfigOut)
def get_config_api(_user=Depends(get_current_user)):
    from server import tasks
    c = tasks.get_config()
    return ConfigOut(
        base_url=c["base_url"],
        sampling_interval_seconds=c["sampling_interval_seconds"],
        max_temperature=c.get("max_temperature"),
        max_humidity=c.get("max_humidity"),
        email_enable=c.get("email_enable", False),
        alert_email=c.get("alert_email"),
        smtp_host=c.get("smtp_host"),
        smtp_port=c.get("smtp_port"),
        smtp_tls=c.get("smtp_tls", True),
        smtp_user=c.get("smtp_user"),
    )

@router.post("/config", response_model=ConfigOut)
def set_config_api(body: ConfigIn, _user=Depends(get_current_user)):
    from server import tasks
    if body.base_url:
        tasks.set_base_url(body.base_url)
    if body.sampling_interval_seconds:
        tasks.set_interval(body.sampling_interval_seconds)
    if body.max_temperature is not None or body.max_humidity is not None:
        tasks.set_thresholds(body.max_temperature, body.max_humidity)
    if body.email_enable is not None or body.alert_email is not None:
        tasks.set_email(body.email_enable, body.alert_email)
    if body.smtp_host is not None or body.smtp_port is not None or body.smtp_tls is not None or body.smtp_user is not None or body.smtp_pass is not None:
        tasks.set_smtp(body.smtp_host, body.smtp_port, body.smtp_tls, body.smtp_user, body.smtp_pass)
    updates = {}
    if body.base_url:
        updates["BASE_URL"] = body.base_url
    if body.sampling_interval_seconds:
        updates["SAMPLING_INTERVAL_SECONDS"] = int(body.sampling_interval_seconds)
    if body.max_temperature is not None:
        updates["MAX_TEMPERATURE"] = body.max_temperature
    if body.max_humidity is not None:
        updates["MAX_HUMIDITY"] = body.max_humidity
    if body.email_enable is not None:
        updates["EMAIL_ENABLE"] = bool(body.email_enable)
    if body.alert_email is not None:
        updates["ALERT_EMAIL"] = body.alert_email
    if body.smtp_host is not None:
        updates["SMTP_HOST"] = body.smtp_host
    if body.smtp_port is not None:
        updates["SMTP_PORT"] = int(body.smtp_port)
    if body.smtp_tls is not None:
        updates["SMTP_TLS"] = bool(body.smtp_tls)
    if body.smtp_user is not None:
        updates["SMTP_USER"] = body.smtp_user
    if body.smtp_pass is not None:
        updates["SMTP_PASS"] = body.smtp_pass
    if updates:
        update_env_file(updates)
    c = tasks.get_config()
    return ConfigOut(
        base_url=c["base_url"],
        sampling_interval_seconds=c["sampling_interval_seconds"],
        max_temperature=c.get("max_temperature"),
        max_humidity=c.get("max_humidity"),
        email_enable=c.get("email_enable", False),
        alert_email=c.get("alert_email"),
        smtp_host=c.get("smtp_host"),
        smtp_port=c.get("smtp_port"),
        smtp_tls=c.get("smtp_tls", True),
        smtp_user=c.get("smtp_user"),
    )

@router.post("/notify/test")
def notify_test(body: NotifyTestIn, _user=Depends(get_current_user)):
    from server import tasks
    c = tasks.get_config()
    
    # Overlay request body config on top of existing config
    test_config = c.copy()
    if body.smtp_host: test_config["smtp_host"] = body.smtp_host
    if body.smtp_port: test_config["smtp_port"] = body.smtp_port
    if body.smtp_tls is not None: test_config["smtp_tls"] = body.smtp_tls
    if body.smtp_user: test_config["smtp_user"] = body.smtp_user
    if body.smtp_pass: test_config["smtp_pass"] = body.smtp_pass
    
    to = body.to or test_config.get("alert_email")
    subj = body.subject or "测试邮件"
    b = body.body or "这是一封测试邮件"
    
    if not to:
        return {"ok": False, "error": "no recipient"}
        
    try:
        # Pass merged config to send_email
        send_email(to, subj, b, config=test_config)
        return {"ok": True}
    except Exception as e:
        return {"ok": False, "error": str(e)}
