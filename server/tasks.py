import asyncio
import httpx
from sqlalchemy.orm import Session
from server.config import BASE_URL, SAMPLING_INTERVAL_SECONDS, MAX_TEMPERATURE, MAX_HUMIDITY, ALERT_EMAIL, EMAIL_ENABLE
import server.config as cfg
from server.scraper import parse_values
from .storage import save_reading
from server.logger import setup_logger
from server.database import SessionLocal
from typing import Optional, Dict, Any
from urllib.parse import urlparse
from datetime import datetime, timedelta
from server.notify import send_email

logger = setup_logger()
collector_task: Optional[asyncio.Task] = None
_health: Dict[str, Any] = {
    "running": False,
    "status_code": None,
    "last_fetch": None,
    "parse_ok": False,
    "last_error": None,
    "last_temperature": None,
    "last_humidity": None,
}
_base_url = BASE_URL
try:
    if cfg.LOCAL_ADDRESS:
        p = urlparse(BASE_URL)
        host = cfg.LOCAL_ADDRESS.strip()
        netloc = f"{host}:{p.port}" if p.port else host
        scheme = p.scheme or "http"
        path = p.path or "/"
        _base_url = f"{scheme}://{netloc}{path}"
except Exception:
    pass
_interval = SAMPLING_INTERVAL_SECONDS
_max_t: Optional[float] = MAX_TEMPERATURE
_max_h: Optional[float] = MAX_HUMIDITY
_alert_email: str = ALERT_EMAIL
_email_enable: bool = EMAIL_ENABLE
_last_alert_at: Optional[datetime] = None
_cooldown_seconds: int = 600

async def collector_loop():
    # Force socket-based fetch for known HTTP/0.9 devices
    while True:
        try:
            h: Optional[float] = None
            t: Optional[float] = None
            _health["last_fetch"] = datetime.now().isoformat()
            
            # Try raw socket fetch first (most reliable for this device)
            raw = await _fetch_http09(_base_url)
            if raw:
                _health["status_code"] = 200
                h, t = parse_values(raw)
            else:
                # Fallback to standard client if raw failed (maybe it's a standard server?)
                async with httpx.AsyncClient(timeout=10) as client:
                    try:
                        r = await client.get(_base_url)
                        if r.status_code == 200:
                            _health["status_code"] = 200
                            h, t = parse_values(r.text)
                        else:
                            _health["status_code"] = r.status_code
                            _health["last_error"] = f"HTTP {r.status_code}"
                    except Exception as e:
                         # Log but don't overwrite last_error if we already have one from raw fetch
                         logger.error(f"Standard fetch failed: {e}")
            
            if t is None and h is None:
                _health["parse_ok"] = False
                _health["last_error"] = "All fetch methods failed or parse error"
                logger.error("parse failed")
            else:
                _health["parse_ok"] = (t is not None and h is not None)
                _health["last_temperature"] = t
                _health["last_humidity"] = h
                db: Session = SessionLocal()
                try:
                    save_reading(db, t, h, _base_url)
                    check_alerts(t, h)
                finally:
                    db.close()
        except asyncio.CancelledError:
            break
        except Exception as e:
            _health["last_error"] = str(e)
            logger.error(str(e))
        await asyncio.sleep(_interval)

from server.models import AlertLog

def check_alerts(t, h):
    now = datetime.now()
    # global _last_alert_at # Removed in favor of DB persistence
    need_alert = False
    reasons = []
    
    # Debug log for threshold check
    logger.info(f"Checking alerts: T={t} (Max={_max_t}), H={h} (Max={_max_h}), Email={_email_enable}")
    
    if _email_enable and _alert_email:
        if (_max_t is not None and t is not None and t > _max_t):
            need_alert = True
            reasons.append(f"Temperature {t} > {_max_t}")
        if (_max_h is not None and h is not None and h > _max_h):
            need_alert = True
            reasons.append(f"Humidity {h} > {_max_h}")

    if need_alert:
        db: Session = SessionLocal()
        try:
            # 1. Check cooldown from DB
            last_alert = db.query(AlertLog).order_by(AlertLog.created_at.desc()).first()
            if last_alert:
                delta = (now - last_alert.created_at).total_seconds()
                if delta < _cooldown_seconds:
                    logger.info(f"Alert met but in cooldown. Last alert: {last_alert.created_at}, Cooldown: {_cooldown_seconds}s")
                    return

            # 2. Insert new alert record
            logger.info(f"Alert condition met: {reasons}. Creating DB record...")
            new_log = AlertLog(
                temperature=t,
                humidity=h,
                threshold_temp=_max_t,
                threshold_humid=_max_h,
                sent_status=0 # Pending
            )
            db.add(new_log)
            db.commit()
            db.refresh(new_log)
            
            # 3. Try to send email
            try:
                cfg_dict = get_config()
                send_email(_alert_email, "温湿度报警", "\n".join(reasons), config=cfg_dict)
                new_log.sent_status = 1
                logger.info(f"Alert email sent (Log ID: {new_log.id})")
            except Exception as e:
                new_log.sent_status = 2
                new_log.error_msg = str(e)
                logger.error(f"Failed to send alert email: {e}")
            
            db.commit()
            
        except Exception as e:
            logger.error(f"DB Error in check_alerts: {e}")
        finally:
            db.close()
    else:
        pass # No alert needed

async def start_collector() -> bool:
    global collector_task
    if collector_task and not collector_task.done():
        return False
    collector_task = asyncio.create_task(collector_loop())
    _health["running"] = True
    return True

def stop_collector() -> bool:
    global collector_task
    if collector_task and not collector_task.done():
        collector_task.cancel()
        _health["running"] = False
        return True
    return False

def collector_status() -> bool:
    return collector_task is not None and not collector_task.done()

def collector_health() -> Dict[str, Any]:
    _health["running"] = collector_status()
    return _health.copy()

def set_base_url(url: str):
    global _base_url
    _base_url = url

def set_interval(seconds: int):
    global _interval
    _interval = max(1, int(seconds))

def get_config() -> Dict[str, Any]:
    return {
        "base_url": _base_url,
        "sampling_interval_seconds": _interval,
        "max_temperature": _max_t,
        "max_humidity": _max_h,
        "email_enable": _email_enable,
        "alert_email": _alert_email,
        "smtp_host": cfg.SMTP_HOST,
        "smtp_port": cfg.SMTP_PORT,
        "smtp_tls": cfg.SMTP_TLS,
        "smtp_user": cfg.SMTP_USER,
        "smtp_pass": cfg.SMTP_PASS,
    }

def set_thresholds(max_t: Optional[float], max_h: Optional[float]):
    global _max_t, _max_h
    _max_t = max_t if max_t is None else float(max_t)
    _max_h = max_h if max_h is None else float(max_h)

def set_email(enable: Optional[bool], email: Optional[str]):
    global _email_enable, _alert_email
    if enable is not None:
        _email_enable = bool(enable)
    if email is not None:
        _alert_email = email

def set_smtp(host: Optional[str], port: Optional[int], tls: Optional[bool], user: Optional[str], password: Optional[str]):
    if host is not None:
        cfg.SMTP_HOST = host
    if port is not None:
        try:
            cfg.SMTP_PORT = int(port)
        except Exception as e:
            logger.warning(f"Invalid SMTP port: {port}, error: {e}")
    if tls is not None:
        cfg.SMTP_TLS = bool(tls)
    if user is not None:
        cfg.SMTP_USER = user
    if password is not None:
        cfg.SMTP_PASS = password

import socket

async def _fetch_http09(url: str) -> Optional[str]:
    try:
        p = urlparse(url)
        host = p.hostname
        port = p.port or 80
        path = p.path or "/"
        
        def _sync_fetch():
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            s.settimeout(5)
            try:
                s.connect((host, port))
                req = f"GET {path}\r\n\r\n"
                s.sendall(req.encode("ascii"))
                data = s.recv(16384)
                return data.decode("utf-8", errors="ignore")
            finally:
                s.close()

        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, _sync_fetch)
    except Exception as e:
        logger.error(f"http0.9 fetch error: {e}")
        return None
