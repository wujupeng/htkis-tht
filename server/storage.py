import time
from typing import Optional
from sqlalchemy.orm import Session
from server.models import SensorData

def save_reading(db: Session, temperature: Optional[float], humidity: Optional[float], source_url: str, retries: int = 3, delay: float = 0.5):
    last_err = None
    for _ in range(retries):
        try:
            obj = SensorData(temperature=temperature, humidity=humidity, source_url=source_url)
            db.add(obj)
            db.commit()
            db.refresh(obj)
            return obj
        except Exception as e:
            last_err = e
            db.rollback()
            time.sleep(delay)
    raise RuntimeError(f"DB write failed after {retries} retries: {last_err}")
