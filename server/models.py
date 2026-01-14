from sqlalchemy import Column, Integer, Float, String, DateTime, Index
from sqlalchemy.sql import func
from server.database import Base

class SensorData(Base):
    __tablename__ = "sensor_data"
    id = Column(Integer, primary_key=True, index=True)
    temperature = Column(Float, nullable=True)
    humidity = Column(Float, nullable=True)
    source_url = Column(String(255), nullable=False)
    created_at = Column(DateTime, nullable=False, server_default=func.now())

class AlertLog(Base):
    __tablename__ = "alert_logs"
    id = Column(Integer, primary_key=True, index=True)
    created_at = Column(DateTime, nullable=False, server_default=func.now())
    temperature = Column(Float, nullable=True)
    humidity = Column(Float, nullable=True)
    threshold_temp = Column(Float, nullable=True)
    threshold_humid = Column(Float, nullable=True)
    # 0: pending, 1: success, 2: failed
    sent_status = Column(Integer, default=0)
    error_msg = Column(String(500), nullable=True)

Index("ix_alert_logs_created_at", AlertLog.created_at)

Index("ix_sensor_data_created_at", SensorData.created_at)

class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(64), unique=True, nullable=False, index=True)
    password_hash = Column(String(255), nullable=False)
    created_at = Column(DateTime, nullable=False, server_default=func.now())
