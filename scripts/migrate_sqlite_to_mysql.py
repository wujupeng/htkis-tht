import os
import sqlite3
import pymysql

SQLITE_PATH = os.getenv("SQLITE_PATH", "./data.db")
MYSQL_HOST = os.getenv("MYSQL_HOST", "localhost")
MYSQL_USER = os.getenv("MYSQL_USER", "root")
MYSQL_PASSWORD = os.getenv("MYSQL_PASSWORD", "Htkis&0011")
MYSQL_DB = os.getenv("MYSQL_DB", "tht")

def migrate():
    if not os.path.exists(SQLITE_PATH):
        print("No sqlite data.db found, skip.")
        return
    sconn = sqlite3.connect(SQLITE_PATH)
    scur = sconn.cursor()
    scur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name in ('sensor_data','users')")
    tables = [row[0] for row in scur.fetchall()]
    mconn = pymysql.connect(host=MYSQL_HOST, user=MYSQL_USER, password=MYSQL_PASSWORD, database=MYSQL_DB, autocommit=True)
    mcur = mconn.cursor()
    mcur.execute("""
    CREATE TABLE IF NOT EXISTS sensor_data (
      id INT AUTO_INCREMENT PRIMARY KEY,
      temperature FLOAT NULL,
      humidity FLOAT NULL,
      source_url VARCHAR(255) NOT NULL,
      created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
      INDEX ix_sensor_data_created_at (created_at)
    )""")
    mcur.execute("""
    CREATE TABLE IF NOT EXISTS users (
      id INT AUTO_INCREMENT PRIMARY KEY,
      username VARCHAR(64) NOT NULL UNIQUE,
      password_hash VARCHAR(255) NOT NULL,
      created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
      INDEX ix_users_username (username)
    )""")
    if "sensor_data" in tables:
        print("Migrating sensor_data...")
        for row in scur.execute("SELECT id, temperature, humidity, source_url, created_at FROM sensor_data"):
            id_, t, h, url, created = row
            mcur.execute(
                "INSERT INTO sensor_data (id, temperature, humidity, source_url, created_at) VALUES (%s,%s,%s,%s,%s) ON DUPLICATE KEY UPDATE id=id",
                (id_, t, h, url, created),
            )
        print("sensor_data done")
    if "users" in tables:
        print("Migrating users...")
        for row in scur.execute("SELECT id, username, password_hash, created_at FROM users"):
            id_, u, ph, created = row
            mcur.execute(
                "INSERT INTO users (id, username, password_hash, created_at) VALUES (%s,%s,%s,%s) ON DUPLICATE KEY UPDATE id=id",
                (id_, u, ph, created),
            )
        print("users done")
    scur.close()
    sconn.close()
    mcur.close()
    mconn.close()
    print("Migration completed.")

if __name__ == "__main__":
    migrate()
