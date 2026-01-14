from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base
from server.config import DATABASE_URL, STRICT_DB
from time import sleep
from sqlalchemy.engine.url import make_url
import pymysql

def _make_engine(url: str):
    return create_engine(url, pool_pre_ping=True)

engine = _make_engine(DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()

def init_db(retries: int = 10, delay: float = 1.0):
    global engine, SessionLocal
    from server.logger import setup_logger
    logger = setup_logger()
    url = DATABASE_URL
    for i in range(retries):
        try:
            Base.metadata.create_all(bind=engine)
            return
        except Exception:
            if i < retries - 1:
                sleep(delay)
                continue
            try:
                u = make_url(url)
                if u.drivername.startswith("mysql"):
                    conn = pymysql.connect(host=u.host or "localhost", user=u.username or "", password=u.password or "", port=u.port or 3306, autocommit=True)
                    cur = conn.cursor()
                    cur.execute(f"CREATE DATABASE IF NOT EXISTS {u.database} CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;")
                    cur.close()
                    conn.close()
                    engine = _make_engine(url)
                    SessionLocal.configure(bind=engine)
                    Base.metadata.create_all(bind=engine)
                    return
            except Exception:
                pass
            if STRICT_DB:
                raise
            # Strict MySQL enforcement requested by user. 
            # We raise error instead of falling back to sqlite.
            raise Exception(f"Failed to connect to MySQL database at {url}. Please ensure MySQL is running and accessible.")
            # logger.error(f"DB connect failed: {url}, using sqlite fallback")
            # fallback = _make_engine("sqlite:///./data.db")
            # engine = fallback
            # SessionLocal.configure(bind=engine)
            # Base.metadata.create_all(bind=engine)
            # return

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
