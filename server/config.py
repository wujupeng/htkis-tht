import os

BASE_URL = os.getenv("BASE_URL", "http://192.168.65.201/data/th")
SAMPLING_INTERVAL_SECONDS = int(os.getenv("SAMPLING_INTERVAL_SECONDS", "10"))
SECRET_KEY = os.getenv("SECRET_KEY", "change-this")
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "120"))
DATABASE_URL = os.getenv("DATABASE_URL", "mysql+pymysql://admin:admin888@localhost:3306/tht")
STRICT_DB = os.getenv("STRICT_DB", "1") == "1"
LOCAL_ADDRESS = os.getenv("LOCAL_ADDRESS", "")
def _env_float(name: str, default=None):
    v = os.getenv(name)
    try:
        return float(v) if v is not None and v != "" else default
    except Exception:
        return default
MAX_TEMPERATURE = _env_float("MAX_TEMPERATURE", None)
MAX_HUMIDITY = _env_float("MAX_HUMIDITY", None)
ALERT_EMAIL = os.getenv("ALERT_EMAIL", "")
EMAIL_ENABLE = os.getenv("EMAIL_ENABLE", "0") == "1"
SMTP_HOST = os.getenv("SMTP_HOST", "localhost")
SMTP_PORT = int(os.getenv("SMTP_PORT", "25"))
SMTP_USER = os.getenv("SMTP_USER", "")
SMTP_PASS = os.getenv("SMTP_PASS", "")
SMTP_TLS = os.getenv("SMTP_TLS", "1") == "1"
ENV_FILE = os.getenv("ENV_FILE", os.path.join(os.getcwd(), "temperature.env"))
def update_env_file(values: dict):
    path = ENV_FILE
    try:
        existing = {}
        if os.path.exists(path):
            with open(path, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if not line or "=" not in line:
                        continue
                    k, v = line.split("=", 1)
                    existing[k] = v
        for k, v in values.items():
            if v is None:
                continue
            existing[k] = "1" if isinstance(v, bool) and v else "0" if isinstance(v, bool) else str(v)
        with open(path, "w", encoding="utf-8") as f:
            for k, v in existing.items():
                f.write(f"{k}={v}\n")
    except Exception as e:
        print(f"Failed to update env file: {e}")
        raise e
