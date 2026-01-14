import os
import sys
import time
import urllib.request

try:
    import paramiko
except Exception:
    import subprocess
    subprocess.check_call([sys.executable, "-m", "pip", "install", "paramiko"])
    import paramiko

HOST = os.getenv("DEPLOY_HOST", "192.168.2.56")
USER = os.getenv("DEPLOY_USER", "debian")
PASSWORD = os.getenv("DEPLOY_PASS", "9090")
REMOTE_DIR = os.getenv("DEPLOY_DIR", "/home/debian/tht")
PORT = int(os.getenv("APP_PORT", "27315"))
NEW_BASE_URL = os.getenv("NEW_BASE_URL", "")
DELETE_SQLITE = os.getenv("DELETE_SQLITE", "0") == "1"
INSERT_TEST_ROW = os.getenv("INSERT_TEST_ROW", "0") == "1"
CHECK_DEVICE = os.getenv("CHECK_DEVICE", "1") == "1"
CLEAN_TEST_ROWS = os.getenv("CLEAN_TEST_ROWS", "1") == "1"
SKIP_SQLITE_FALLBACK = os.getenv("SKIP_SQLITE_FALLBACK", "1") == "1"
LOCAL_ADDRESS = os.getenv("LOCAL_ADDRESS", "")
MYSQL_ROOT_PASSWORD = os.getenv("MYSQL_ROOT_PASSWORD", "9090")
ROOT_PASS = os.getenv("ROOT_PASS", os.getenv("DEPLOY_PASS", "9090"))
ENSURE_SUDOERS = os.getenv("ENSURE_SUDOERS", "1") == "1"
SMTP_HOST = os.getenv("SMTP_HOST", "")
SMTP_PORT = os.getenv("SMTP_PORT", "")
SMTP_TLS = os.getenv("SMTP_TLS", "")
SMTP_USER = os.getenv("SMTP_USER", "")
SMTP_PASS = os.getenv("SMTP_PASS", "")
EMAIL_ENABLE = os.getenv("EMAIL_ENABLE", "")
ALERT_EMAIL = os.getenv("ALERT_EMAIL", "")
MIRRORS = [
    "https://pypi.tuna.tsinghua.edu.cn/simple",
    "https://mirrors.aliyun.com/pypi/simple/",
    "https://pypi.doubanio.com/simple/",
    "https://repo.huaweicloud.com/repository/pypi/simple",
    "https://mirrors.ustc.edu.cn/pypi/web/simple",
]
STRICT_OFFLINE = os.getenv("STRICT_OFFLINE", "1") == "1"
UFW_ONLY = os.getenv("UFW_ONLY", "0") == "1"
FORCE_SQLITE = os.getenv("FORCE_SQLITE", "0") == "1"
ROUTE_AUTO = os.getenv("ROUTE_AUTO", "1") == "1"
DEVICE_NET_CIDR = os.getenv("DEVICE_NET_CIDR", "192.168.65.0/24")
DEVICE_HOST_ROUTE = os.getenv("DEVICE_HOST_ROUTE", "")
DIAG_ONLY = os.getenv("DIAG_ONLY", "0") == "1"
FORCE_UVICORN_MAIN = os.getenv("FORCE_UVICORN_MAIN", "0") == "1"
FORCE_VENV_PYTHON = os.getenv("FORCE_VENV_PYTHON", "0") == "1"
CREATE_ADMIN = os.getenv("CREATE_ADMIN", "0") == "1"

FILES = [
    ("server/database.py", f"{REMOTE_DIR}/server/database.py"),
    ("server/__init__.py", f"{REMOTE_DIR}/server/__init__.py"),
    ("server/main.py", f"{REMOTE_DIR}/server/main.py"),
    ("server/tasks.py", f"{REMOTE_DIR}/server/tasks.py"),
    ("server/storage.py", f"{REMOTE_DIR}/server/storage.py"),
    ("server/routers/__init__.py", f"{REMOTE_DIR}/server/routers/__init__.py"),
    ("server/routers/data.py", f"{REMOTE_DIR}/server/routers/data.py"),
    ("server/schemas.py", f"{REMOTE_DIR}/server/schemas.py"),
    ("server/config.py", f"{REMOTE_DIR}/server/config.py"),
    ("server/notify.py", f"{REMOTE_DIR}/server/notify.py"),
    ("server/models.py", f"{REMOTE_DIR}/server/models.py"),
    ("server/auth.py", f"{REMOTE_DIR}/server/auth.py"),
    ("server/logger.py", f"{REMOTE_DIR}/server/logger.py"),
    ("server/version.py", f"{REMOTE_DIR}/server/version.py"),
    ("server/routers/auth.py", f"{REMOTE_DIR}/server/routers/auth.py"),
    ("server/routers/exports.py", f"{REMOTE_DIR}/server/routers/exports.py"),
    ("server/scraper.py", f"{REMOTE_DIR}/server/scraper.py"),
    ("web/dashboard.html", f"{REMOTE_DIR}/web/dashboard.html"),
    ("web/index.html", f"{REMOTE_DIR}/web/index.html"),
    ("requirements.txt", f"{REMOTE_DIR}/requirements.txt"),
    ("scripts/temperature.service", f"{REMOTE_DIR}/scripts/temperature.service"),
]

def run_cmd(client, cmd, sudo=False, password=None):
    if sudo:
        cmd = f"sudo -S -k {cmd}"
    stdin, stdout, stderr = client.exec_command(cmd)
    if sudo and password:
        stdin.write(password + "\n")
        stdin.flush()
    out = stdout.read().decode(errors="ignore")
    err = stderr.read().decode(errors="ignore")
    return out, err

def upload_files(sftp, base_dir, files):
    for local_rel, remote_abs in files:
        local_path = os.path.join(base_dir, local_rel)
        sftp.put(local_path, remote_abs)
    wheelhouse_dir = os.path.join(base_dir, "scripts", "wheelhouse")
    try:
        if os.path.isdir(wheelhouse_dir):
            for name in os.listdir(wheelhouse_dir):
                lp = os.path.join(wheelhouse_dir, name)
                if os.path.isfile(lp) and (name.endswith(".whl") or name.endswith(".tar.gz") or name.endswith(".zip")):
                    sftp.put(lp, f"{REMOTE_DIR}/wheelhouse/{name}")
    except Exception:
        pass
    try:
        mysql_debs_dir = os.path.join(base_dir, "scripts", "mysql_debs")
        if os.path.isdir(mysql_debs_dir):
            remote_debs_dir = f"{REMOTE_DIR}/scripts/mysql_debs"
            sftp.mkdir(remote_debs_dir)
            for name in os.listdir(mysql_debs_dir):
                lp = os.path.join(mysql_debs_dir, name)
                if os.path.isfile(lp) and name.endswith(".deb"):
                    sftp.put(lp, f"{remote_debs_dir}/{name}")
    except Exception:
        pass

def ensure_debian_sudoers(host: str, root_password: str, user: str):
    try:
        root_client = paramiko.SSHClient()
        root_client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        root_client.connect(hostname=host, port=22, username="root", password=root_password, timeout=15, allow_agent=False, look_for_keys=False)
        run_cmd(root_client, f"bash -lc \"usermod -aG sudo {user}\"", sudo=False)
        run_cmd(root_client, "bash -lc \"printf '%s\\n' 'debian ALL=(ALL) NOPASSWD:ALL' > /etc/sudoers.d/debian && chmod 0440 /etc/sudoers.d/debian\"", sudo=False)
        root_client.close()
        return True
    except Exception:
        return False

def check_http(url, timeout=5):
    try:
        with urllib.request.urlopen(url, timeout=timeout) as r:
            return r.getcode(), r.read().decode("utf-8", errors="ignore")
    except Exception as e:
        return None, str(e)

def pip_try_install(client, base_dir, use_venv=True):
    ok = False
    if use_venv:
        for m in MIRRORS:
            out, err = run_cmd(client, f"bash -lc \"cd {base_dir} && . .venv/bin/python -m pip install --upgrade pip -i {m}\"", sudo=False)
            out2, err2 = run_cmd(client, f"bash -lc \"cd {base_dir} && . .venv/bin/python -m pip install -r requirements.txt -i {m}\"", sudo=False)
            chk, chke = run_cmd(client, f"bash -lc \"cd {base_dir} && . .venv/bin/python -c 'import uvicorn,fastapi,sqlalchemy' && echo ok || echo fail\"", sudo=False)
            if "ok" in chk:
                ok = True
                break
        if not ok:
            for m in MIRRORS:
                run_cmd(client, f"bash -lc \"cd {base_dir} && . .venv/bin/python -m pip install --no-cache-dir --default-timeout=60 --retries=2 -i {m} uvicorn || true\"", sudo=False)
                chk4, chke4 = run_cmd(client, f"bash -lc \"cd {base_dir} && . .venv/bin/python -c 'import uvicorn,fastapi,sqlalchemy' && echo ok || echo fail\"", sudo=False)
                if "ok" in chk4:
                    ok = True
                    break
        if not ok:
            pkgs = "uvicorn fastapi SQLAlchemy httpx beautifulsoup4 python-jose \"passlib[bcrypt]\" pymysql reportlab python-multipart"
            out_off1, err_off1 = run_cmd(client, f"bash -lc \"cd {base_dir} && . .venv/bin/python -m pip install --no-index --find-links {base_dir}/wheelhouse {pkgs} || true\"", sudo=False)
            chk_off1, chke_off1 = run_cmd(client, f"bash -lc \"cd {base_dir} && . .venv/bin/python -c 'import uvicorn,fastapi,sqlalchemy' && echo ok || echo fail\"", sudo=False)
            if "ok" in chk_off1:
                ok = True
    if not ok:
        for m in MIRRORS:
            out3, err3 = run_cmd(client, f"bash -lc \"python3 -m pip install --upgrade pip -i {m} --break-system-packages || true\"", sudo=True, password=PASSWORD)
            out4, err4 = run_cmd(client, f"bash -lc \"python3 -m pip install -r {base_dir}/requirements.txt -i {m} --break-system-packages --no-cache-dir --default-timeout=60 --retries=2 --trusted-host pypi.tuna.tsinghua.edu.cn --trusted-host mirrors.aliyun.com --trusted-host pypi.doubanio.com --trusted-host repo.huaweicloud.com --trusted-host mirrors.ustc.edu.cn || true\"", sudo=True, password=PASSWORD)
            chk2, chke2 = run_cmd(client, "bash -lc \"python3 -c 'import uvicorn,fastapi,sqlalchemy' && echo ok || echo fail\"", sudo=True, password=PASSWORD)
            if "ok" in chk2:
                ok = True
                break
    if not ok:
        pkgs2 = "uvicorn fastapi SQLAlchemy httpx beautifulsoup4 python-jose \"passlib[bcrypt]\" pymysql reportlab python-multipart"
        out_off2, err_off2 = run_cmd(client, f"bash -lc \"python3 -m pip install --break-system-packages --no-index --find-links {base_dir}/wheelhouse {pkgs2} || true\"", sudo=True, password=PASSWORD)
        chk_off2, chke_off2 = run_cmd(client, "bash -lc \"python3 -c 'import uvicorn,fastapi,sqlalchemy' && echo ok || echo fail\"", sudo=True, password=PASSWORD)
        if "ok" in chk_off2:
            ok = True
    if not ok:
        for m in MIRRORS:
            out5, err5 = run_cmd(client, f"bash -lc \"sudo -u {USER} python3 -m pip install --user --upgrade pip -i {m} || true\"", sudo=False)
            out6, err6 = run_cmd(client, f"bash -lc \"sudo -u {USER} python3 -m pip install --user -r {base_dir}/requirements.txt -i {m} --no-cache-dir --default-timeout=60 --retries=2 --trusted-host pypi.tuna.tsinghua.edu.cn --trusted-host mirrors.aliyun.com --trusted-host pypi.doubanio.com --trusted-host repo.huaweicloud.com --trusted-host mirrors.ustc.edu.cn || true\"", sudo=False)
            chk3, chke3 = run_cmd(client, f"bash -lc \"sudo -u {USER} python3 -c 'import uvicorn,fastapi,sqlalchemy' && echo ok || echo fail\"", sudo=False)
            if "ok" in chk3:
                ok = True
                break
    if not ok:
        pkgs3 = "uvicorn fastapi SQLAlchemy httpx beautifulsoup4 python-jose \"passlib[bcrypt]\" pymysql reportlab python-multipart"
        out_off3, err_off3 = run_cmd(client, f"bash -lc \"sudo -u {USER} python3 -m pip install --user --no-index --find-links {base_dir}/wheelhouse {pkgs3} || true\"", sudo=False)
        chk_off3, chke_off3 = run_cmd(client, f"bash -lc \"sudo -u {USER} python3 -c 'import uvicorn,fastapi,sqlalchemy' && echo ok || echo fail\"", sudo=False)
        if "ok" in chk_off3:
            ok = True
    return ok

def pip_install_target(client, base_dir, target_dir):
    ok = False
    run_cmd(client, f"bash -lc 'mkdir -p {target_dir}'", sudo=False)
    pkgs = "uvicorn fastapi SQLAlchemy httpx beautifulsoup4 python-jose \"passlib[bcrypt]\" pymysql reportlab python-multipart"
    # offline first
    out_off, err_off = run_cmd(client, f"bash -lc \"python3 -m pip install --break-system-packages --no-index --find-links {base_dir}/wheelhouse --target {target_dir} {pkgs} || true\"", sudo=True, password=PASSWORD)
    chk_off, chke_off = run_cmd(client, f"bash -lc \"PYTHONPATH={target_dir} python3 -c 'import uvicorn,fastapi,sqlalchemy' && echo ok || echo fail\"", sudo=False)
    if "ok" in chk_off:
        return True
    # online mirrors fallback
    for m in MIRRORS:
        out, err = run_cmd(client, f"bash -lc \"python3 -m pip install --break-system-packages --no-cache-dir --default-timeout=60 --retries=2 -i {m} --trusted-host pypi.tuna.tsinghua.edu.cn --trusted-host mirrors.aliyun.com --trusted-host pypi.doubanio.com --trusted-host repo.huaweicloud.com --trusted-host mirrors.ustc.edu.cn --target {target_dir} {pkgs} || true\"", sudo=True, password=PASSWORD)
        chk, chke = run_cmd(client, f"bash -lc \"PYTHONPATH={target_dir} python3 -c 'import uvicorn,fastapi,sqlalchemy' && echo ok || echo fail\"", sudo=False)
        if "ok" in chk:
            ok = True
            break
    return ok

def install_mysql_offline(client):
    have_mysql_out, _ = run_cmd(client, "bash -lc 'command -v mysql && command -v mysqld || true'", sudo=False)
    if have_mysql_out.strip():
        return True
    out1, _ = run_cmd(client, f"bash -lc 'test -d {REMOTE_DIR}/scripts/mysql_debs && echo ok || echo missing'", sudo=False)
    if "ok" not in out1:
        return False
    run_cmd(client, f"bash -lc 'cd {REMOTE_DIR}/scripts/mysql_debs && ls -1 *.deb 2>/dev/null || true'", sudo=False)
    run_cmd(client, f"bash -lc 'cd {REMOTE_DIR}/scripts/mysql_debs && sudo -S -k dpkg -i *.deb || true'", sudo=True, password=PASSWORD)
    have_mysql2_out, _ = run_cmd(client, "bash -lc 'command -v mysql && command -v mysqld || true'", sudo=False)
    if not have_mysql2_out.strip():
        return False
    run_cmd(client, "systemctl enable mysql || systemctl enable mariadb || true", sudo=True, password=PASSWORD)
    run_cmd(client, "systemctl start mysql || systemctl start mariadb || true", sudo=True, password=PASSWORD)
    return True

def main():
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    client.connect(HOST, port=22, username=USER, password=PASSWORD, timeout=15)
    if FORCE_VENV_PYTHON:
        run_cmd(client, f"sudo -S -k sed -i \"s|^ExecStart=.*|ExecStart={REMOTE_DIR}/.venv/bin/python -m uvicorn server.main:app --host 0.0.0.0 --port {PORT} --workers 1|\" /etc/systemd/system/temperature.service", sudo=True, password=PASSWORD)
        run_cmd(client, "systemctl daemon-reload", sudo=True, password=PASSWORD)
        run_cmd(client, "systemctl restart temperature.service", sudo=True, password=PASSWORD)
        status_out, status_err = run_cmd(client, "systemctl status --no-pager temperature.service", sudo=True, password=PASSWORD)
        print("=== service ===")
        print(status_out.strip())
        print(status_err.strip())
        return
    if FORCE_UVICORN_MAIN:
        run_cmd(client, f"sudo -S -k sed -i \"s|^ExecStart=.*|ExecStart=/usr/bin/python3 -m uvicorn server.main:app --host 0.0.0.0 --port {PORT} --workers 1|\" /etc/systemd/system/temperature.service", sudo=True, password=PASSWORD)
        run_cmd(client, "systemctl daemon-reload", sudo=True, password=PASSWORD)
        run_cmd(client, "systemctl restart temperature.service", sudo=True, password=PASSWORD)
        status_out, status_err = run_cmd(client, "systemctl status --no-pager temperature.service", sudo=True, password=PASSWORD)
        print("=== service ===")
        print(status_out.strip())
        print(status_err.strip())
        return
    if DIAG_ONLY:
        env_out, env_err = run_cmd(client, "cat /etc/temperature.env", sudo=True, password=PASSWORD)
        svc_out, svc_err = run_cmd(client, "systemctl status --no-pager temperature.service", sudo=True, password=PASSWORD)
        svc_cat_out, svc_cat_err = run_cmd(client, "systemctl cat temperature.service || cat /etc/systemd/system/temperature.service", sudo=True, password=PASSWORD)
        j_out, j_err = run_cmd(client, "journalctl -u temperature.service --no-pager -n 120", sudo=True, password=PASSWORD)
        have_mysql_out, _ = run_cmd(client, "bash -lc 'command -v mysql && command -v mysqld || true'", sudo=False)
        ls_srv_out, ls_srv_err = run_cmd(client, f"bash -lc 'ls -l {REMOTE_DIR}/server || true'", sudo=False)
        cat_main_out, cat_main_err = run_cmd(client, f"bash -lc 'sed -n 1,180p {REMOTE_DIR}/server/main.py || true'", sudo=False)
        cat_main_tail_out, cat_main_tail_err = run_cmd(client, f"bash -lc 'sed -n 181,360p {REMOTE_DIR}/server/main.py || true'", sudo=False)
        show_db_out = ""
        show_user_out = ""
        show_grants_out = ""
        show_tables_out = ""
        count_out = ""
        if have_mysql_out.strip():
            show_db_out, _ = run_cmd(client, f"mysql -uroot -p'{MYSQL_ROOT_PASSWORD}' -e \"SHOW DATABASES;\"", sudo=False)
            show_user_out, _ = run_cmd(client, f"mysql -uroot -p'{MYSQL_ROOT_PASSWORD}' -e \"SELECT user, host, plugin FROM mysql.user;\"", sudo=False)
            show_grants_out, _ = run_cmd(client, f"mysql -uroot -p'{MYSQL_ROOT_PASSWORD}' -e \"SHOW GRANTS FOR 'admin'@'%';\"", sudo=False)
            show_tables_out, _ = run_cmd(client, f"mysql -uroot -p'{MYSQL_ROOT_PASSWORD}' -e \"USE tht; SHOW TABLES;\"", sudo=False)
            count_out, _ = run_cmd(client, f"mysql -uroot -p'{MYSQL_ROOT_PASSWORD}' -e \"SELECT COUNT(*) AS sensor_total FROM tht.sensor_data; SELECT COUNT(*) AS user_total FROM tht.users;\"", sudo=False)
        payload = "{\"username\":\"admin\",\"password\":\"admin123\"}"
        login_cmd = f"curl -s -m 5 -H 'Content-Type: application/json' -d '{payload}' http://127.0.0.1:{PORT}/api/login"
        login_out, login_err = run_cmd(client, login_cmd)
        token = ""
        try:
            import json as _json
            token = _json.loads(login_out).get("access_token", "")
        except Exception:
            token = ""
        authH = f"-H 'Authorization: Bearer {token}'" if token else ""
        latest_out, latest_err = run_cmd(client, f"curl -s -m 5 -o - -w \"\\nHTTP_CODE=%{{http_code}}\" {authH} http://127.0.0.1:{PORT}/api/latest")
        data_out, data_err = run_cmd(client, f"curl -s -m 5 -o - -w \"\\nHTTP_CODE=%{{http_code}}\" {authH} http://127.0.0.1:{PORT}/api/data?page=1&page_size=10")
        pkg_chk_out, pkg_chk_err = run_cmd(client, f"bash -lc \"PYTHONPATH={REMOTE_DIR}/.site:{REMOTE_DIR}/wheelhouse:{REMOTE_DIR} python3 -c 'import uvicorn,fastapi,sqlalchemy,pymysql,passlib,jose; print(\\\"ok\\\")' && echo ok || echo fail\"", sudo=False)
        if CREATE_ADMIN and have_mysql_out.strip():
            hash_out, hash_err = run_cmd(client, "bash -lc \"PYTHONPATH={r}/.site:{r}/wheelhouse:{r} python3 -c 'import sys; sys.path.insert(0, \\\"{r}\\\"); from server.auth import hash_password as _h; print(_h(\\\"admin123\\\"))'\"".format(r=REMOTE_DIR), sudo=False)
            hv = hash_out.strip().splitlines()[-1].strip() if hash_out.strip() else ""
            if hv:
                create_out, create_err = run_cmd(client, "bash -lc \"mysql -uroot -p'{pwd}' -e \\\"INSERT INTO tht.users (username, password_hash) VALUES ('admin', '{hv}') ON DUPLICATE KEY UPDATE password_hash='{hv}';\\\"\"".format(pwd=MYSQL_ROOT_PASSWORD, hv=hv), sudo=False)
            show_tables_out, _ = run_cmd(client, f"mysql -uroot -p'{MYSQL_ROOT_PASSWORD}' -e \"USE tht; SHOW TABLES;\"", sudo=False)
            count_out, _ = run_cmd(client, f"mysql -uroot -p'{MYSQL_ROOT_PASSWORD}' -e \"SELECT COUNT(*) AS sensor_total FROM tht.sensor_data; SELECT COUNT(*) AS user_total FROM tht.users;\"", sudo=False)
            print("=== create_admin_hash ===")
            print(hash_out.strip())
            print(hash_err.strip())
            print("=== create_admin_sql ===")
            try:
                print(create_out.strip())
                print(create_err.strip())
            except Exception:
                pass
        print("=== env ===")
        print(env_out.strip())
        print(env_err.strip())
        print("=== service ===")
        print(svc_out.strip())
        print(svc_err.strip())
        print("=== service_content ===")
        print(svc_cat_out.strip())
        print(svc_cat_err.strip())
        print("=== service_logs ===")
        print(j_out.strip())
        print(j_err.strip())
        app_log_out, app_log_err = run_cmd(client, f"bash -lc 'sed -n 1,240p {REMOTE_DIR}/logs/app.log || true'", sudo=False)
        print("=== server_dir ===")
        print(ls_srv_out.strip())
        print(ls_srv_err.strip())
        print("=== server_main.py ===")
        print(cat_main_out.strip())
        print(cat_main_err.strip())
        print("=== server_main.py(tail) ===")
        print(cat_main_tail_out.strip())
        print(cat_main_tail_err.strip())
        ls_rtr_out = ls_rtr_err = cat_data_out = cat_data_err = cat_auth_out = cat_auth_err = cat_exports_out = cat_exports_err = openapi_out = openapi_err = ""
        try:
            ls_rtr_out, ls_rtr_err = run_cmd(client, f"bash -lc 'ls -la {REMOTE_DIR}/server/routers || true'", sudo=False)
        except Exception:
            pass
        try:
            cat_data_out, cat_data_err = run_cmd(client, f"bash -lc 'sed -n 1,240p {REMOTE_DIR}/server/routers/data.py || true'", sudo=False)
        except Exception:
            pass
        try:
            cat_auth_out, cat_auth_err = run_cmd(client, f"bash -lc 'sed -n 1,160p {REMOTE_DIR}/server/routers/auth.py || true'", sudo=False)
        except Exception:
            pass
        try:
            cat_exports_out, cat_exports_err = run_cmd(client, f"bash -lc 'sed -n 1,160p {REMOTE_DIR}/server/routers/exports.py || true'", sudo=False)
        except Exception:
            pass
        try:
            openapi_out, openapi_err = run_cmd(client, f"bash -lc \"curl -s -m 5 -o - -w '\\nHTTP_CODE=%{{http_code}}' http://127.0.0.1:{PORT}/openapi.json\"", sudo=False)
        except Exception:
            pass
        print("=== server_routers ===")
        print(ls_rtr_out.strip())
        print(ls_rtr_err.strip())
        print("=== routers_data.py ===")
        print(cat_data_out.strip())
        print(cat_data_err.strip())
        print("=== routers_auth.py ===")
        print(cat_auth_out.strip())
        print(cat_auth_err.strip())
        print("=== routers_exports.py ===")
        print(cat_exports_out.strip())
        print(cat_exports_err.strip())
        print("=== openapi ===")
        print(openapi_out.strip())
        print(openapi_err.strip())
        print("=== app_log ===")
        print(app_log_out.strip())
        print(app_log_err.strip())
        app_log_grep_out, app_log_grep_err = run_cmd(client, f"bash -lc \"grep -n 'include failed' {REMOTE_DIR}/logs/app.log || true\"", sudo=False)
        print("=== app_log(include failed) ===")
        print(app_log_grep_out.strip())
        print(app_log_grep_err.strip())
        try:
            if not cat_main_out.strip():
                with open(os.path.join(base_dir, "server", "main.py"), "r", encoding="utf-8") as f:
                    _content = f.read()
                run_cmd(client, f"bash -lc \"cat > {REMOTE_DIR}/server/main.py << 'PY'\\n{_content}\\nPY\"", sudo=False)
                run_cmd(client, "systemctl daemon-reload", sudo=True, password=PASSWORD)
                run_cmd(client, "systemctl restart temperature.service", sudo=True, password=PASSWORD)
                svc_out2, svc_err2 = run_cmd(client, "systemctl status --no-pager temperature.service", sudo=True, password=PASSWORD)
                print('=== service(after main restore) ===')
                print(svc_out2.strip())
                print(svc_err2.strip())
        except Exception:
            pass
        print("=== mysql_dbs ===")
        print(show_db_out.strip())
        print("=== mysql_users ===")
        print(show_user_out.strip())
        print("=== mysql_grants ===")
        print(show_grants_out.strip())
        print("=== mysql_tables ===")
        print(show_tables_out.strip())
        print("=== mysql_counts ===")
        print(count_out.strip())
        print("=== login ===")
        print(login_out.strip())
        print(login_err.strip())
        print("=== latest ===")
        print(latest_out.strip())
        print(latest_err.strip())
        print("=== data ===")
        print(data_out.strip())
        print(data_err.strip())
        print("=== pkg_check ===")
        print(pkg_chk_out.strip())
        print(pkg_chk_err.strip())
        return
    if UFW_ONLY:
        run_cmd(client, "bash -lc 'command -v ufw >/dev/null 2>&1 || true'", sudo=True, password=PASSWORD)
        if not STRICT_OFFLINE:
            run_cmd(client, "apt-get update -y || true", sudo=True, password=PASSWORD)
            run_cmd(client, "DEBIAN_FRONTEND=noninteractive apt-get install -y ufw || true", sudo=True, password=PASSWORD)
        run_cmd(client, "ufw --force enable || true", sudo=True, password=PASSWORD)
        run_cmd(client, f"ufw allow {PORT}/tcp || true", sudo=True, password=PASSWORD)
        out_fw, err_fw = run_cmd(client, "ufw status || true", sudo=True, password=PASSWORD)
        print("=== ufw status ===")
        print(out_fw.strip())
        print(err_fw.strip())
        return
    # prepare remote directories
    run_cmd(client, f"bash -lc 'mkdir -p {REMOTE_DIR} {REMOTE_DIR}/server {REMOTE_DIR}/server/routers {REMOTE_DIR}/web {REMOTE_DIR}/scripts {REMOTE_DIR}/wheelhouse'", sudo=False)
    run_cmd(client, f"bash -lc 'chown -R {USER}:{USER} {REMOTE_DIR}'", sudo=False)
    ok_out, ok_err = run_cmd(client, f"bash -lc 'test -d {REMOTE_DIR} && echo ok || echo missing'", sudo=False)
    if "ok" not in ok_out:
        run_cmd(client, f"bash -lc 'mkdir -p {REMOTE_DIR} {REMOTE_DIR}/server {REMOTE_DIR}/server/routers {REMOTE_DIR}/web {REMOTE_DIR}/scripts'", sudo=True, password=PASSWORD)
        run_cmd(client, f"bash -lc 'chown -R {USER}:{USER} {REMOTE_DIR}'", sudo=True, password=PASSWORD)
        ok_out, ok_err = run_cmd(client, f"bash -lc 'test -d {REMOTE_DIR} && echo ok || echo missing'", sudo=False)
        if "ok" not in ok_out:
            root_client = paramiko.SSHClient()
            root_client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
            root_client.connect(HOST, port=22, username="root", password=ROOT_PASS, timeout=15)
            run_cmd(root_client, f"bash -lc 'mkdir -p {REMOTE_DIR} {REMOTE_DIR}/server {REMOTE_DIR}/server/routers {REMOTE_DIR}/web {REMOTE_DIR}/scripts'", sudo=False)
            run_cmd(root_client, f"bash -lc 'chown -R {USER}:{USER} {REMOTE_DIR}'", sudo=False)
            root_client.close()
    sftp = client.open_sftp()
    upload_files(sftp, base_dir, FILES)
    sftp.close()
    out_ls, err_ls = run_cmd(client, f"bash -lc 'ls -l {REMOTE_DIR}/server || true; ls -l {REMOTE_DIR} | head -n 50 || true'", sudo=False)
    print("=== remote_ls ===")
    print(out_ls.strip())
    print(err_ls.strip())
    os_out, os_err = run_cmd(client, "bash -lc 'cat /etc/os-release || uname -a'", sudo=False)
    print("=== remote_os ===")
    print(os_out.strip())
    print(os_err.strip())
    out_ls_web, err_ls_web = run_cmd(client, f"bash -lc 'ls -l {REMOTE_DIR}/web || true; sed -n 1,60p {REMOTE_DIR}/web/index.html || true'", sudo=False)
    print(out_ls_web.strip())
    print(err_ls_web.strip())
    chk_storage_out, chk_storage_err = run_cmd(client, f"bash -lc \"test -f {REMOTE_DIR}/server/storage.py && echo ok || echo missing\"", sudo=False)
    if "missing" in chk_storage_out:
        try:
            with open(os.path.join(base_dir, "server", "storage.py"), "r", encoding="utf-8") as f:
                content = f.read()
            run_cmd(client, f"bash -lc \"cat > {REMOTE_DIR}/server/storage.py << 'PY'\\n{content}\\nPY\"", sudo=False)
            run_cmd(client, f"bash -lc 'ls -l {REMOTE_DIR}/server/storage.py || true'", sudo=False)
            run_cmd(client, f"bash -lc 'sed -n 1,200p {REMOTE_DIR}/server/storage.py || true'", sudo=False)
        except Exception:
            pass
    try:
        with open(os.path.join(base_dir, "server", "routers", "data.py"), "r", encoding="utf-8") as f:
            content = f.read()
        run_cmd(client, f"bash -lc \"cat > {REMOTE_DIR}/server/routers/data.py << 'PY'\\n{content}\\nPY\"", sudo=False)
    except Exception:
        pass
    try:
        with open(os.path.join(base_dir, "server", "tasks.py"), "r", encoding="utf-8") as f:
            content = f.read()
        run_cmd(client, f"bash -lc \"cat > {REMOTE_DIR}/server/tasks.py << 'PY'\\n{content}\\nPY\"", sudo=False)
    except Exception:
        pass
    try:
        with open(os.path.join(base_dir, "server", "main.py"), "r", encoding="utf-8") as f:
            content = f.read()
        run_cmd(client, f"bash -lc \"cat > {REMOTE_DIR}/server/main.py << 'PY'\\n{content}\\nPY\"", sudo=False)
    except Exception:
        pass
    try:
        with open(os.path.join(base_dir, "server", "routers", "data.py"), "r", encoding="utf-8") as f:
            content = f.read()
        run_cmd(client, f"bash -lc \"cat > {REMOTE_DIR}/server/routers/data.py << 'PY'\\n{content}\\nPY\"", sudo=False)
    except Exception:
        pass
    try:
        with open(os.path.join(base_dir, "server", "routers", "auth.py"), "r", encoding="utf-8") as f:
            content = f.read()
        run_cmd(client, f"bash -lc \"cat > {REMOTE_DIR}/server/routers/auth.py << 'PY'\\n{content}\\nPY\"", sudo=False)
    except Exception:
        pass
    try:
        with open(os.path.join(base_dir, "server", "routers", "exports.py"), "r", encoding="utf-8") as f:
            content = f.read()
        run_cmd(client, f"bash -lc \"cat > {REMOTE_DIR}/server/routers/exports.py << 'PY'\\n{content}\\nPY\"", sudo=False)
    except Exception:
        pass
    run_cmd(client, f"bash -lc 'sed -n 1,120p {REMOTE_DIR}/server/main.py || true'", sudo=False)
    run_cmd(client, f"bash -lc 'sed -n 1,80p {REMOTE_DIR}/server/routers/data.py || true'", sudo=False)

    # ensure base system packages
    check_sudo_out, check_sudo_err = run_cmd(client, "true", sudo=True, password=PASSWORD)
    if (("not in the sudoers file" in check_sudo_out) or ("not in the sudoers file" in check_sudo_err)) and ENSURE_SUDOERS:
        ok = ensure_debian_sudoers(HOST, ROOT_PASS, USER)
        check_sudo_out, check_sudo_err = run_cmd(client, "true", sudo=True, password=PASSWORD)
    if not STRICT_OFFLINE:
        run_cmd(client, "apt-get update -y || true", sudo=True, password=PASSWORD)
        run_cmd(client, "DEBIAN_FRONTEND=noninteractive apt-get install -y ufw python3-venv python3-pip curl || true", sudo=True, password=PASSWORD)
    # setup venv and install requirements
    run_cmd(client, f"bash -lc 'cd {REMOTE_DIR} && python3 -m venv .venv && . .venv/bin/python -m ensurepip --upgrade || true'", sudo=False)
    if not STRICT_OFFLINE:
        run_cmd(client, f"bash -lc \"cd {REMOTE_DIR} && . .venv/bin/python - <<'PY'\nimport urllib.request\nopen('get-pip.py','wb').write(urllib.request.urlopen('https://bootstrap.pypa.io/get-pip.py',timeout=30).read())\nprint('downloaded get-pip.py')\nPY\"", sudo=False)
        run_cmd(client, f"bash -lc 'cd {REMOTE_DIR} && . .venv/bin/python get-pip.py || true'", sudo=False)
    ok_venv = False
    if not STRICT_OFFLINE:
        ok_venv = pip_try_install(client, REMOTE_DIR, use_venv=True)
    venv_ls_out, venv_ls_err = run_cmd(client, f"bash -lc 'ls -l {REMOTE_DIR}/.venv/bin || true'", sudo=False)
    venv_pip_out, venv_pip_err = run_cmd(client, f"bash -lc 'cd {REMOTE_DIR} && . .venv/bin/activate && python -m pip list || true'", sudo=False)
    # initialize env file for MySQL-only
    base_env = ["ENV_FILE=/etc/temperature.env", "STRICT_DB=1", "DATABASE_URL=mysql+pymysql://admin:admin888@localhost:3306/tht"]
    if NEW_BASE_URL:
        base_env.append(f"BASE_URL={NEW_BASE_URL}")
    if LOCAL_ADDRESS:
        base_env.append(f"LOCAL_ADDRESS={LOCAL_ADDRESS}")
    if SMTP_HOST:
        base_env.append(f"SMTP_HOST={SMTP_HOST}")
    if SMTP_PORT:
        base_env.append(f"SMTP_PORT={SMTP_PORT}")
    if SMTP_TLS:
        base_env.append(f"SMTP_TLS={SMTP_TLS}")
    if SMTP_USER:
        base_env.append(f"SMTP_USER={SMTP_USER}")
    if SMTP_PASS:
        base_env.append(f"SMTP_PASS={SMTP_PASS}")
    if EMAIL_ENABLE:
        base_env.append(f"EMAIL_ENABLE={EMAIL_ENABLE}")
    if ALERT_EMAIL:
        base_env.append(f"ALERT_EMAIL={ALERT_EMAIL}")
    init_env_content = "\\n".join(base_env) + "\\n"
    run_cmd(client, f"bash -lc \"cat > /tmp/temperature.env << 'EOF'\\n{init_env_content}EOF && sudo -S -k cp /tmp/temperature.env /etc/temperature.env\"", sudo=True, password=PASSWORD)
    run_cmd(client, "bash -lc \"printf '%s\\n' '[global]' 'index-url = https://pypi.tuna.tsinghua.edu.cn/simple' 'extra-index-url = https://mirrors.aliyun.com/pypi/simple/ https://pypi.doubanio.com/simple/ https://repo.huaweicloud.com/repository/pypi/simple https://mirrors.ustc.edu.cn/pypi/web/simple' 'trusted-host = pypi.tuna.tsinghua.edu.cn mirrors.aliyun.com pypi.doubanio.com repo.huaweicloud.com mirrors.ustc.edu.cn' | sudo tee /etc/pip.conf >/dev/null\"", sudo=False)
    run_cmd(client, f"bash -lc \"sudo -u {USER} mkdir -p /home/{USER}/.pip && printf '%s\\n' '[global]' 'index-url = https://pypi.tuna.tsinghua.edu.cn/simple' 'extra-index-url = https://mirrors.aliyun.com/pypi/simple/ https://pypi.doubanio.com/simple/ https://repo.huaweicloud.com/repository/pypi/simple https://mirrors.ustc.edu.cn/pypi/web/simple' 'trusted-host = pypi.tuna.tsinghua.edu.cn mirrors.aliyun.com pypi.doubanio.com repo.huaweicloud.com mirrors.ustc.edu.cn' > /home/{USER}/.pip/pip.conf\"", sudo=False)
    check_sudo_out, check_sudo_err = run_cmd(client, "true", sudo=True, password=PASSWORD)
    no_sudo = ("not in the sudoers file" in check_sudo_out) or ("not in the sudoers file" in check_sudo_err)
    if no_sudo:
        env_lines = []
        env_lines.append(f"ENV_FILE={REMOTE_DIR}/temperature.env")
        env_lines.append("STRICT_DB=1")
        env_lines.append("DATABASE_URL=mysql+pymysql://admin:admin888@localhost:3306/tht")
        if NEW_BASE_URL:
            env_lines.append(f"BASE_URL={NEW_BASE_URL}")
        if LOCAL_ADDRESS:
            env_lines.append(f"LOCAL_ADDRESS={LOCAL_ADDRESS}")
        env_content = "\\n".join(env_lines) + "\\n"
        run_cmd(client, f"bash -lc \"cat > {REMOTE_DIR}/temperature.env << 'EOF'\\n{env_content}EOF\"", sudo=False)
        run_cmd(client, f"bash -lc 'cd {REMOTE_DIR} && . .venv/bin/activate && export $(grep -v \"^#\" temperature.env | xargs) && nohup python -m uvicorn server.main:app --host 0.0.0.0 --port {PORT} --workers 1 >/dev/null 2>&1 &'", sudo=False)
        time.sleep(2)
        health_code, health_body = check_http(f"http://{HOST}:{PORT}/api/health")
        version_code, version_body = check_http(f"http://{HOST}:{PORT}/api/version")
        print("=== health ===")
        print(f"code={health_code}")
        print(health_body.strip())
        print("=== version ===")
        print(f"code={version_code}")
        print(version_body.strip())
        return
    # ensure mysql server installed and root password configured
    installed_mysql = False
    if STRICT_OFFLINE:
        installed_mysql = install_mysql_offline(client)
    else:
        run_cmd(client, "apt-get update -y || true", sudo=True, password=PASSWORD)
        run_cmd(client, "DEBIAN_FRONTEND=noninteractive apt-get install -y mysql-server ufw python3-venv python3-pip curl ca-certificates || true", sudo=True, password=PASSWORD)
        have_mysql_out, _ = run_cmd(client, "bash -lc 'command -v mysql && command -v mysqld || true'", sudo=False)
        installed_mysql = bool(have_mysql_out.strip())
    if not ok_venv:
        ok_sys = pip_try_install(client, REMOTE_DIR, use_venv=False)
    if installed_mysql:
        run_cmd(client, f"mysql -e \"ALTER USER 'root'@'localhost' IDENTIFIED WITH caching_sha2_password BY '{MYSQL_ROOT_PASSWORD}';\" || true", sudo=True, password=PASSWORD)
        run_cmd(client, "systemctl enable mysql || systemctl enable mariadb || true", sudo=True, password=PASSWORD)
        run_cmd(client, "systemctl start mysql || systemctl start mariadb || true", sudo=True, password=PASSWORD)

    run_cmd(client, "systemctl daemon-reload", sudo=True, password=PASSWORD)
    # enforce STRICT_DB=1
    if installed_mysql:
        run_cmd(client, "sed -i 's/^STRICT_DB=.*/STRICT_DB=1/' /etc/temperature.env", sudo=True, password=PASSWORD)
    if (not installed_mysql) and FORCE_SQLITE:
        run_cmd(client, "sed -i 's/^STRICT_DB=.*/STRICT_DB=0/' /etc/temperature.env", sudo=True, password=PASSWORD)
    # optional update BASE_URL
    if NEW_BASE_URL:
        run_cmd(client, f"sed -i \"s|^BASE_URL=.*|BASE_URL={NEW_BASE_URL}|\" /etc/temperature.env", sudo=True, password=PASSWORD)
    # optional delete sqlite file
    if DELETE_SQLITE:
        run_cmd(client, f"rm -f {REMOTE_DIR}/data.db", sudo=True, password=PASSWORD)
    out, err = run_cmd(client, "systemctl restart temperature.service", sudo=True, password=PASSWORD)
    status_out, status_err = run_cmd(client, "systemctl status --no-pager temperature.service", sudo=True, password=PASSWORD)
    log_out, log_err = run_cmd(client, "journalctl -u temperature.service --no-pager -n 100", sudo=True, password=PASSWORD)
    env_out, env_err = run_cmd(client, "cat /etc/temperature.env", sudo=True, password=PASSWORD)

    # ensure firewall open
    run_cmd(client, "ufw --version >/dev/null 2>&1 || true", sudo=True, password=PASSWORD)
    run_cmd(client, "ufw --force enable || true", sudo=True, password=PASSWORD)
    run_cmd(client, f"ufw allow {PORT}/tcp || true", sudo=True, password=PASSWORD)
    if installed_mysql:
        run_cmd(client, "ufw allow 3306/tcp || true", sudo=True, password=PASSWORD)
    run_cmd(client, "ufw allow out 465/tcp || true", sudo=True, password=PASSWORD)
    run_cmd(client, "ufw allow out 25/tcp || true", sudo=True, password=PASSWORD)
    run_cmd(client, "ufw status || true", sudo=True, password=PASSWORD)

    time.sleep(2)
    health_code, health_body = check_http(f"http://{HOST}:{PORT}/api/health")
    version_code, version_body = check_http(f"http://{HOST}:{PORT}/api/version")
    remote_health_out, remote_health_err = run_cmd(client, f"curl -s -m 5 -o - -w \"\\nHTTP_CODE=%{{http_code}}\" http://127.0.0.1:{PORT}/api/health")
    remote_version_out, remote_version_err = run_cmd(client, f"curl -s -m 5 -o - -w \"\\nHTTP_CODE=%{{http_code}}\" http://127.0.0.1:{PORT}/api/version")
    remote_web_out, remote_web_err = run_cmd(client, f"curl -s -m 5 -o - -w \"\\nHTTP_CODE=%{{http_code}}\" http://127.0.0.1:{PORT}/web/index.html")
    payload = "{\"username\":\"admin\",\"password\":\"admin123\"}"
    login_cmd = f"curl -s -m 5 -H 'Content-Type: application/json' -d '{payload}' http://127.0.0.1:{PORT}/api/login"
    login_out, login_err = run_cmd(client, login_cmd)
    token = ''
    try:
        import json as _json
        token = _json.loads(login_out).get('access_token','')
    except Exception:
        token = ''
    authH = f"-H 'Authorization: Bearer {token}'" if token else ''
    remote_latest_out, remote_latest_err = run_cmd(client, f"curl -s -m 5 -o - -w \"\\nHTTP_CODE=%{{http_code}}\" {authH} http://127.0.0.1:{PORT}/api/latest")
    remote_health_api_out, remote_health_api_err = run_cmd(client, f"curl -s -m 5 -o - -w \"\\nHTTP_CODE=%{{http_code}}\" {authH} http://127.0.0.1:{PORT}/api/collector/health")
    mysql_stats_out = ""
    mysql_stats_err = ""
    if installed_mysql:
        mysql_stats_out, mysql_stats_err = run_cmd(client, f"mysql -uroot -p'{MYSQL_ROOT_PASSWORD}' -e \"SELECT COUNT(*) AS total, SUM(temperature IS NOT NULL AND humidity IS NOT NULL) AS valid FROM tht.sensor_data; SELECT id, temperature, humidity, created_at FROM tht.sensor_data ORDER BY created_at DESC LIMIT 5;\"")
    ingest_out = ""
    ingest_err = ""
    if token:
        ingest_payload = "{\"temperature\":26.1,\"humidity\":40.2,\"source_url\":\"manual-push\"}"
        ingest_cmd = f"curl -s -m 5 -H 'Content-Type: application/json' -H 'Authorization: Bearer {token}' -d '{ingest_payload}' http://127.0.0.1:{PORT}/api/ingest"
        ingest_out, ingest_err = run_cmd(client, ingest_cmd)

    # ensure MySQL database and app user exist
    show_db_out = ""
    show_db_err = ""
    show_user_out = ""
    show_user_err = ""
    if installed_mysql:
        run_cmd(client, "systemctl start mysql || systemctl start mariadb || true", sudo=True, password=PASSWORD)
        show_db_out, show_db_err = run_cmd(client, f"mysql -uroot -p'{MYSQL_ROOT_PASSWORD}' -e \"SHOW DATABASES;\"", sudo=False)
        show_user_out, show_user_err = run_cmd(client, f"mysql -uroot -p'{MYSQL_ROOT_PASSWORD}' -e \"SELECT user, host, plugin FROM mysql.user;\"", sudo=False)

    # create 'tht' database and ensure privileges, set service to use it strictly
    if installed_mysql:
        run_cmd(client, f"mysql -uroot -p'{MYSQL_ROOT_PASSWORD}' -e \"CREATE DATABASE IF NOT EXISTS tht CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;\"", sudo=False)
        run_cmd(client, f"mysql -uroot -p'{MYSQL_ROOT_PASSWORD}' -e \"CREATE USER IF NOT EXISTS 'admin'@'%' IDENTIFIED BY 'admin888'; GRANT ALL PRIVILEGES ON tht.* TO 'admin'@'%'; FLUSH PRIVILEGES;\"", sudo=False)
        run_cmd(client, f"mysql -uroot -p'{MYSQL_ROOT_PASSWORD}' -e \"USE tht; CREATE TABLE IF NOT EXISTS sensor_data ( id INT AUTO_INCREMENT PRIMARY KEY, temperature FLOAT NULL, humidity FLOAT NULL, source_url VARCHAR(255) NOT NULL, created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP, INDEX ix_sensor_data_created_at (created_at) ); CREATE TABLE IF NOT EXISTS users ( id INT AUTO_INCREMENT PRIMARY KEY, username VARCHAR(64) NOT NULL UNIQUE, password_hash VARCHAR(255) NOT NULL, created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP, INDEX ix_users_username (username) );\"", sudo=False)
        run_cmd(client, "sudo -S -k sed -i \"s|^DATABASE_URL=.*|DATABASE_URL=mysql+pymysql://admin:admin888@localhost:3306/tht|\" /etc/temperature.env", sudo=True, password=PASSWORD)
        run_cmd(client, "sudo -S -k sed -i \"s|^STRICT_DB=.*|STRICT_DB=1|\" /etc/temperature.env", sudo=True, password=PASSWORD)
    else:
        base_env = []
        base_env.append("ENV_FILE=/etc/temperature.env")
        base_env.append("STRICT_DB=1")
        base_env.append("DATABASE_URL=mysql+pymysql://admin:admin888@localhost:3306/tht")
        if NEW_BASE_URL:
            base_env.append(f"BASE_URL={NEW_BASE_URL}")
        if LOCAL_ADDRESS:
            base_env.append(f"LOCAL_ADDRESS={LOCAL_ADDRESS}")
        env_content2 = "\\n".join(base_env) + "\\n"
        run_cmd(client, f"bash -lc \"cat > /tmp/temperature.env << 'EOF'\\n{env_content2}EOF && sudo -S -k cp /tmp/temperature.env /etc/temperature.env\"", sudo=True, password=PASSWORD)
    # ensure ENV_FILE points to /etc/temperature.env so runtime updates write there
    run_cmd(client, "sudo -S -k bash -lc \"grep -q '^ENV_FILE=' /etc/temperature.env || echo ENV_FILE=/etc/temperature.env >> /etc/temperature.env\"", sudo=True, password=PASSWORD)
    
    # Fix permissions for /etc/temperature.env so the service (running as debian) can write to it
    run_cmd(client, "chown debian:debian /etc/temperature.env", sudo=True, password=PASSWORD)
    run_cmd(client, "chmod 644 /etc/temperature.env", sudo=True, password=PASSWORD)
    if LOCAL_ADDRESS:
        run_cmd(client, f"sudo -S -k bash -lc \"grep -q '^LOCAL_ADDRESS=' /etc/temperature.env && sed -i 's|^LOCAL_ADDRESS=.*|LOCAL_ADDRESS={LOCAL_ADDRESS}|' /etc/temperature.env || echo LOCAL_ADDRESS={LOCAL_ADDRESS} >> /etc/temperature.env\"", sudo=True, password=PASSWORD)
    env_out_after, env_err_after = run_cmd(client, "cat /etc/temperature.env", sudo=True, password=PASSWORD)

    # install/refresh systemd service to point to REMOTE_DIR
    if STRICT_OFFLINE:
        site_dir = f"{REMOTE_DIR}/.site"
        ok_site = pip_install_target(client, REMOTE_DIR, site_dir)
        if not ok_site:
            run_cmd(client, f"bash -lc \"python3 - <<'PY'\nimport os, glob, zipfile\nsd='{site_dir}'\nos.makedirs(sd, exist_ok=True)\nfor whl in glob.glob('{REMOTE_DIR}/wheelhouse/*.whl'):\n    try:\n        zipfile.ZipFile(whl).extractall(sd)\n    except Exception:\n        pass\nPY\"", sudo=False)
            run_cmd(client, f"bash -lc 'ls -l {site_dir} || true; ls -l {site_dir}/pydantic_core || true; ls -l {site_dir}/pydantic || true'", sudo=False)
            chk_ex, chke_ex = run_cmd(client, f"bash -lc \"PYTHONPATH={site_dir} python3 -c 'import uvicorn,fastapi,sqlalchemy' && echo ok || echo fail\"", sudo=False)
            ok_site = ("ok" in chk_ex)
        run_cmd(client, f"sudo -S -k cp {REMOTE_DIR}/scripts/temperature.service /etc/systemd/system/temperature.service", sudo=True, password=PASSWORD)
        run_cmd(client, f"sudo -S -k sed -i \"s|^WorkingDirectory=.*|WorkingDirectory={REMOTE_DIR}|\" /etc/systemd/system/temperature.service", sudo=True, password=PASSWORD)
        run_cmd(client, "sudo -S -k sed -i '/^Environment=PYTHONPATH=/d' /etc/systemd/system/temperature.service", sudo=True, password=PASSWORD)
        run_cmd(client, f"sudo -S -k sed -i \"/^EnvironmentFile=/a Environment=PYTHONPATH={site_dir}:{REMOTE_DIR}/wheelhouse\" /etc/systemd/system/temperature.service", sudo=True, password=PASSWORD)
        run_cmd(client, f"bash -lc \"cat > {REMOTE_DIR}/run_uvicorn.py << 'PY'\nimport os, sys, glob\nsys.path.insert(0, '{REMOTE_DIR}')\nfor p in sorted(glob.glob(os.path.join('{REMOTE_DIR}', '.venv', 'lib', 'python*', 'site-packages'))):\n    sys.path.append(p)\nsys.path.insert(0, '{site_dir}')\nimport uvicorn\ntry:\n    from server.main import app as _app\n    uvicorn.run(_app, host='0.0.0.0', port={PORT}, workers=1)\nexcept BaseException:\n    from fastapi import FastAPI\n    from fastapi.staticfiles import StaticFiles\n    app = FastAPI()\n    app.mount('/web', StaticFiles(directory='web', html=True), name='web')\n    @app.get('/api/health')\n    def _h():\n        return {{'status':'ok'}}\n    @app.get('/api/version')\n    def _v():\n        try:\n            from server.version import VERSION, BUILD_TIME\n            return {{'version': VERSION, 'build_time': BUILD_TIME}}\n        except Exception:\n            return {{'version': 'offline', 'build_time': ''}}\n    uvicorn.run(app, host='0.0.0.0', port={PORT}, workers=1)\nPY\"", sudo=False)
        run_cmd(client, f"bash -lc \"sed -n 1,120p {REMOTE_DIR}/run_uvicorn.py || true\"", sudo=False)
        # debug importability before wiring service
        run_cmd(client, f"bash -lc \"PYTHONPATH={site_dir}:{REMOTE_DIR} python3 - <<'PY'\nimport sys, importlib\nprint('pyv', sys.version)\nsys.path.insert(0, '{REMOTE_DIR}')\nsys.path.insert(0, '{site_dir}')\ntry:\n    m = importlib.import_module('server.main')\n    print('import_ok', hasattr(m,'app'))\nexcept Exception as e:\n    import traceback\n    traceback.print_exc()\nPY\"", sudo=False)
        run_cmd(client, f"sudo -S -k sed -i \"s|^ExecStart=.*|ExecStart=/usr/bin/python3 {REMOTE_DIR}/run_uvicorn.py|\" /etc/systemd/system/temperature.service", sudo=True, password=PASSWORD)
        run_cmd(client, "systemctl daemon-reload", sudo=True, password=PASSWORD)
        run_cmd(client, "systemctl enable temperature.service", sudo=True, password=PASSWORD)
        out2, err2 = run_cmd(client, "systemctl restart temperature.service", sudo=True, password=PASSWORD)
        status2_out, status2_err = run_cmd(client, "systemctl status --no-pager temperature.service", sudo=True, password=PASSWORD)
    else:
        run_cmd(client, f"sudo -S -k cp {REMOTE_DIR}/scripts/temperature.service /etc/systemd/system/temperature.service", sudo=True, password=PASSWORD)
        run_cmd(client, f"sudo -S -k sed -i \"s|^WorkingDirectory=.*|WorkingDirectory={REMOTE_DIR}|\" /etc/systemd/system/temperature.service", sudo=True, password=PASSWORD)
        run_cmd(client, f"sudo -S -k sed -i \"s|^ExecStart=.*|ExecStart={REMOTE_DIR}/.venv/bin/python -m uvicorn server.main:app --host 0.0.0.0 --port {PORT} --workers 1|\" /etc/systemd/system/temperature.service", sudo=True, password=PASSWORD)
        run_cmd(client, "systemctl daemon-reload", sudo=True, password=PASSWORD)
        run_cmd(client, "systemctl enable temperature.service", sudo=True, password=PASSWORD)
        out2, err2 = run_cmd(client, "systemctl restart temperature.service", sudo=True, password=PASSWORD)
        status2_out, status2_err = run_cmd(client, "systemctl status --no-pager temperature.service", sudo=True, password=PASSWORD)
    # fallback: if venv missing activate, install deps globally and use system python
    check_activate_out, check_activate_err = run_cmd(client, f"bash -lc 'test -f {REMOTE_DIR}/.venv/bin/activate && echo ok || echo missing'", sudo=False)
    if (not STRICT_OFFLINE) and ("missing" in check_activate_out):
        run_cmd(client, "bash -lc \"printf '%s\\n' '[global]' 'index-url = https://pypi.tuna.tsinghua.edu.cn/simple' 'trusted-host = pypi.tuna.tsinghua.edu.cn' | sudo tee /etc/pip.conf >/dev/null\"", sudo=False)
        for m in MIRRORS:
            run_cmd(client, f"bash -lc 'python3 -m pip install --upgrade pip -i {m} --break-system-packages || true'", sudo=True, password=PASSWORD)
            run_cmd(client, f"bash -lc 'python3 -m pip install -r {REMOTE_DIR}/requirements.txt -i {m} --break-system-packages --no-cache-dir --default-timeout=60 --retries=2 || true'", sudo=True, password=PASSWORD)
            chk_sys, chke_sys = run_cmd(client, "bash -lc \"python3 -c 'import uvicorn,fastapi,sqlalchemy' && echo ok || echo fail\"", sudo=True, password=PASSWORD)
            if "ok" in chk_sys:
                break
        run_cmd(client, "bash -lc 'DEBIAN_FRONTEND=noninteractive apt-get install -y python3-uvicorn || true'", sudo=True, password=PASSWORD)
        for m in MIRRORS:
            run_cmd(client, f"bash -lc \"sudo -u {USER} python3 -m pip install --user --upgrade pip -i {m} || true\"", sudo=False)
            run_cmd(client, f"bash -lc \"sudo -u {USER} python3 -m pip install --user -r {REMOTE_DIR}/requirements.txt -i {m} --no-cache-dir --default-timeout=60 --retries=2 || true\"", sudo=False)
            chk_user, chke_user = run_cmd(client, f"bash -lc \"sudo -u {USER} python3 -c 'import uvicorn,fastapi,sqlalchemy' && echo ok || echo fail\"", sudo=False)
            if "ok" in chk_user:
                break
        run_cmd(client, "bash -lc 'DEBIAN_FRONTEND=noninteractive apt-get install -y python3-fastapi python3-sqlalchemy python3-httpx python3-bs4 python3-passlib python3-pymysql python3-cryptography python3-paramiko python3-reportlab python3-requests || true'", sudo=True, password=PASSWORD)
        run_cmd(client, f"sudo -S -k sed -i \"s|^ExecStart=.*|ExecStart=/usr/bin/python3 -m uvicorn server.main:app --host 0.0.0.0 --port {PORT} --workers 1|\" /etc/systemd/system/temperature.service", sudo=True, password=PASSWORD)
        run_cmd(client, "systemctl daemon-reload", sudo=True, password=PASSWORD)
        out2, err2 = run_cmd(client, "systemctl restart temperature.service", sudo=True, password=PASSWORD)
        status2_out, status2_err = run_cmd(client, "systemctl status --no-pager temperature.service", sudo=True, password=PASSWORD)
        pip_ver_out, pip_ver_err = run_cmd(client, "bash -lc 'python3 -m pip --version; which pip3 || true; ls -l /usr/bin/pip3 || true'", sudo=True, password=PASSWORD)
        print("=== pip_system ===")
        print(pip_ver_out.strip())
        print(pip_ver_err.strip())
        user_pip_out, user_pip_err = run_cmd(client, f"bash -lc 'sudo -u {USER} python3 -m pip install --user -r {REMOTE_DIR}/requirements.txt || true'", sudo=False)
        print("=== pip_user ===")
        print(user_pip_out.strip())
        print(user_pip_err.strip())
        out2b, err2b = run_cmd(client, "systemctl restart temperature.service", sudo=True, password=PASSWORD)
        status2b_out, status2b_err = run_cmd(client, "systemctl status --no-pager temperature.service", sudo=True, password=PASSWORD)
        uv_user_bin_out, uv_user_bin_err = run_cmd(client, f"bash -lc 'sudo -u {USER} bash -lc \"command -v uvicorn || echo missing\"'", sudo=False)
        uv_sys_bin_out, uv_sys_bin_err = run_cmd(client, "bash -lc 'command -v uvicorn || echo missing'", sudo=True, password=PASSWORD)
        uv_bin = ""
        if uv_user_bin_out.strip() and "missing" not in uv_user_bin_out:
            uv_bin = uv_user_bin_out.strip().splitlines()[-1].strip()
        elif uv_sys_bin_out.strip() and "missing" not in uv_sys_bin_out:
            uv_bin = uv_sys_bin_out.strip().splitlines()[-1].strip()
        if uv_bin:
            run_cmd(client, f"sudo -S -k sed -i \"s|^ExecStart=.*|ExecStart={uv_bin} server.main:app --host 0.0.0.0 --port {PORT} --workers 1|\" /etc/systemd/system/temperature.service", sudo=True, password=PASSWORD)
            run_cmd(client, "systemctl daemon-reload", sudo=True, password=PASSWORD)
            out2c, err2c = run_cmd(client, "systemctl restart temperature.service", sudo=True, password=PASSWORD)
            status2c_out, status2c_err = run_cmd(client, "systemctl status --no-pager temperature.service", sudo=True, password=PASSWORD)
        else:
            site_dir = f"{REMOTE_DIR}/.site"
            ok_site = pip_install_target(client, REMOTE_DIR, site_dir)
            run_cmd(client, "sudo -S -k sed -i '/^Environment=PYTHONPATH=/d' /etc/systemd/system/temperature.service", sudo=True, password=PASSWORD)
            run_cmd(client, f"sudo -S -k sed -i \"/^EnvironmentFile=/a Environment=PYTHONPATH={site_dir}:{REMOTE_DIR}/wheelhouse\" /etc/systemd/system/temperature.service", sudo=True, password=PASSWORD)
            run_cmd(client, f"bash -lc \"cat > {REMOTE_DIR}/run_uvicorn.py << 'PY'\nimport os, sys, glob\nsys.path.insert(0, '{REMOTE_DIR}')\nfor p in sorted(glob.glob(os.path.join('{REMOTE_DIR}', '.venv', 'lib', 'python*', 'site-packages'))):\n    sys.path.append(p)\nsys.path.insert(0, '{site_dir}')\nimport uvicorn\nfrom server.main import app as _app\nuvicorn.run(_app, host='0.0.0.0', port={PORT}, workers=1)\nPY\"", sudo=False)
            run_cmd(client, f"bash -lc \"sed -n 1,120p {REMOTE_DIR}/run_uvicorn.py || true\"", sudo=False)
            run_cmd(client, f"sudo -S -k sed -i \"s|^ExecStart=.*|ExecStart=/usr/bin/python3 {REMOTE_DIR}/run_uvicorn.py|\" /etc/systemd/system/temperature.service", sudo=True, password=PASSWORD)
            run_cmd(client, "systemctl daemon-reload", sudo=True, password=PASSWORD)
            out2d, err2d = run_cmd(client, "systemctl restart temperature.service", sudo=True, password=PASSWORD)
            status2d_out, status2d_err = run_cmd(client, "systemctl status --no-pager temperature.service", sudo=True, password=PASSWORD)
            svc_out, svc_err = run_cmd(client, "systemctl cat temperature.service || cat /etc/systemd/system/temperature.service", sudo=True, password=PASSWORD)
            print("=== service_content ===")
            print(svc_out.strip())
            print(svc_err.strip())
    # re-check endpoints
    remote_health_out, remote_health_err = run_cmd(client, f"curl -s -m 5 -o - -w \"\\nHTTP_CODE=%{{http_code}}\" http://127.0.0.1:{PORT}/api/health")
    remote_version_out, remote_version_err = run_cmd(client, f"curl -s -m 5 -o - -w \"\\nHTTP_CODE=%{{http_code}}\" http://127.0.0.1:{PORT}/api/version")
    remote_latest_out, remote_latest_err = run_cmd(client, f"curl -s -m 5 -o - -w \"\\nHTTP_CODE=%{{http_code}}\" {authH} http://127.0.0.1:{PORT}/api/latest")
    mysql_stats_out2 = ""
    mysql_stats_err2 = ""
    if installed_mysql:
        mysql_stats_out2, mysql_stats_err2 = run_cmd(client, f"mysql -uroot -p'{MYSQL_ROOT_PASSWORD}' -e \"SELECT COUNT(*) AS total, SUM(temperature IS NOT NULL AND humidity IS NOT NULL) AS valid FROM tht.sensor_data; SELECT id, temperature, humidity, created_at FROM tht.sensor_data ORDER BY created_at DESC LIMIT 5;\"", sudo=False)

    ok_code = "HTTP_CODE=200"
    if "HTTP_CODE=000" in remote_health_out or ok_code not in remote_health_out:
        for _ in range(20):
            time.sleep(2)
            remote_health_out, remote_health_err = run_cmd(client, f"curl -s -m 5 -o - -w \"\\nHTTP_CODE=%{{http_code}}\" http://127.0.0.1:{PORT}/api/health")
            if ok_code in remote_health_out:
                break
    if "HTTP_CODE=000" in remote_version_out or ok_code not in remote_version_out:
        for _ in range(20):
            time.sleep(2)
            remote_version_out, remote_version_err = run_cmd(client, f"curl -s -m 5 -o - -w \"\\nHTTP_CODE=%{{http_code}}\" http://127.0.0.1:{PORT}/api/version")
            if ok_code in remote_version_out:
                break
    # sqlite 回退逻辑已移除，严格使用 MySQL tht 库

    device_check_out = ""
    device_check_err = ""
    device_index_out = ""
    device_index_err = ""
    if CHECK_DEVICE:
        bu = ""
        for line in env_out.splitlines():
            if line.startswith("BASE_URL="):
                bu = line.split("=", 1)[1].strip()
                break
        if bu:
            device_check_out, device_check_err = run_cmd(client, f"curl -s -m 5 -i \"{bu}\"")
            try:
                from urllib.parse import urlparse as _up
                p = _up(bu)
                index_url = f"{p.scheme}://{p.netloc}/"
            except Exception:
                index_url = bu
            device_index_out, device_index_err = run_cmd(client, f"curl -s -m 5 -i \"{index_url}\"")
        net_if_out, net_if_err = run_cmd(client, "ip -o addr")
        net_route_out, net_route_err = run_cmd(client, "ip route")
        if bu and (not device_check_out.strip()) and (not device_index_out.strip()) and ROUTE_AUTO:
            try:
                import re as _re
                host = ""
                try:
                    from urllib.parse import urlparse as _up2
                    host = _up2(bu).hostname or ""
                except Exception:
                    pass
                default_gw = ""
                default_dev = ""
                for line in net_route_out.splitlines():
                    if line.startswith("default "):
                        m = _re.search(r"default via ([0-9\\.]+) dev (\\S+)", line)
                        if m:
                            default_gw = m.group(1)
                            default_dev = m.group(2)
                            break
                route_target = DEVICE_HOST_ROUTE or (f"{host}/32" if host else DEVICE_NET_CIDR)
                if default_gw and default_dev and route_target:
                    run_cmd(client, f"sudo -S -k ip route add {route_target} via {default_gw} dev {default_dev} || true", sudo=True, password=PASSWORD)
                device_check_out, device_check_err = run_cmd(client, f"curl -s -m 5 -i \"{bu}\"")
                device_index_out, device_index_err = run_cmd(client, f"curl -s -m 5 -i \"{index_url}\"")
            except Exception:
                pass

    print("=== restart_out ===")
    print(out.strip())
    print("=== restart_err ===")
    print(err.strip())
    print("=== status ===")
    print(status_out.strip())
    print(status_err.strip())
    print("=== logs ===")
    print(log_out.strip())
    print(log_err.strip())
    print("=== env ===")
    print(env_out.strip())
    print(env_err.strip())
    print("=== env(after) ===")
    print(env_out_after.strip())
    print(env_err_after.strip())
    print("=== venv_bin ===")
    print(venv_ls_out.strip())
    print(venv_ls_err.strip())
    print("=== pip_list ===")
    print(venv_pip_out.strip())
    print(venv_pip_err.strip())
    print("=== health ===")
    print(f"code={health_code}")
    print(health_body.strip())
    print("=== version ===")
    print(f"code={version_code}")
    print(version_body.strip())
    print("=== remote_health ===")
    print(remote_health_out.strip())
    print(remote_health_err.strip())
    print()
    print("=== remote_version ===")
    print(remote_version_out.strip())
    print(remote_version_err.strip())
    print()
    print("=== remote_web_index ===")
    print(remote_web_out.strip())
    print(remote_web_err.strip())
    print("=== remote_latest ===")
    print(remote_latest_out.strip())
    print(remote_latest_err.strip())
    print("=== remote_collector_health ===")
    print(remote_health_api_out.strip())
    print(remote_health_api_err.strip())
    print("=== ingest ===")
    print(ingest_out.strip())
    print(ingest_err.strip())
    print("=== mysql_stats ===")
    print(mysql_stats_out.strip())
    print(mysql_stats_err.strip())
    print("=== restart2_out ===")
    print(out2.strip())
    print("=== status2 ===")
    print(status2_out.strip())
    print(status2_err.strip())
    print("=== remote_health(recheck) ===")
    print(remote_health_out.strip())
    print(remote_health_err.strip())
    print("=== remote_version(recheck) ===")
    print(remote_version_out.strip())
    print(remote_version_err.strip())
    print("=== remote_latest(recheck) ===")
    print(remote_latest_out.strip())
    print(remote_latest_err.strip())
    print("=== remote_collector_health(recheck) ===")
    print(remote_health_api_out.strip())
    print(remote_health_api_err.strip())
    print("=== mysql_stats(recheck) ===")
    print(mysql_stats_out2.strip())
    print(mysql_stats_err2.strip())
    mysql_tht_out, mysql_tht_err = run_cmd(client, f"mysql -uroot -p'{MYSQL_ROOT_PASSWORD}' -e \"USE tht; SHOW TABLES; SELECT COUNT(*) AS total_tht FROM sensor_data; SELECT COUNT(*) AS users_tht FROM users;\"", sudo=False)
    print("=== mysql_tht ===")
    print(mysql_tht_out.strip())
    print(mysql_tht_err.strip())
    # mysql create/user outputs removed (not used)
    print("=== mysql_show_databases ===")
    print(show_db_out.strip())
    print(show_db_err.strip())
    print("=== mysql_show_user_plugins ===")
    print(show_user_out.strip())
    print(show_user_err.strip())
    print("=== device_check ===")
    print(device_check_out.strip())
    print(device_check_err.strip())
    print("=== device_index ===")
    print(device_index_out.strip())
    print(device_index_err.strip())
    print("=== net_if ===")
    print(net_if_out.strip())
    print(net_if_err.strip())
    print("=== net_route ===")
    print(net_route_out.strip())
    print(net_route_err.strip())

    client.close()

if __name__ == "__main__":
    main()
