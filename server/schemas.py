from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime

class Token(BaseModel):
    access_token: str
    token_type: str

class LoginRequest(BaseModel):
    username: str
    password: str

class SensorDataCreate(BaseModel):
    temperature: Optional[float] = None
    humidity: Optional[float] = None
    source_url: str

class SensorDataOut(BaseModel):
    id: int
    temperature: Optional[float]
    humidity: Optional[float]
    source_url: str
    created_at: datetime

class SensorDataList(BaseModel):
    total: int
    items: List[SensorDataOut]

class ChartPoint(BaseModel):
    timestamp: datetime
    temperature: Optional[float]
    humidity: Optional[float]

class ChartSeries(BaseModel):
    points: List[ChartPoint]

class ConfigOut(BaseModel):
    base_url: str
    sampling_interval_seconds: int
    max_temperature: Optional[float] = None
    max_humidity: Optional[float] = None
    email_enable: bool
    alert_email: Optional[str] = None
    smtp_host: str
    smtp_port: int
    smtp_tls: bool
    smtp_user: Optional[str] = None

class ConfigIn(BaseModel):
    base_url: Optional[str] = None
    sampling_interval_seconds: Optional[int] = None
    max_temperature: Optional[float] = None
    max_humidity: Optional[float] = None
    email_enable: Optional[bool] = None
    alert_email: Optional[str] = None
    smtp_host: Optional[str] = None
    smtp_port: Optional[int] = None
    smtp_tls: Optional[bool] = None
    smtp_user: Optional[str] = None
    smtp_pass: Optional[str] = None

class NotifyTestIn(BaseModel):
    to: Optional[str] = None
    subject: Optional[str] = None
    body: Optional[str] = None
    smtp_host: Optional[str] = None
    smtp_port: Optional[int] = None
    smtp_tls: Optional[bool] = None
    smtp_user: Optional[str] = None
    smtp_pass: Optional[str] = None
