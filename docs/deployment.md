# 部署说明书

## 概述
- 应用：Temperature & Humidity Transmitter（FastAPI）
- 默认端口：`27315`
- 远程部署目标：`2.0.0.2`，目录：`/home/debian/tht`
- 数据库：MySQL（或 MariaDB），库名：`Temperature`
- 系统服务：`temperature.service`

## 环境要求
- 目标服务器为 Debian/Ubuntu，支持 `sudo`
- 开放端口：`22`、`80`、`8080`、`27315`、`3306`
- Python 3.10+，可安装 `venv`、`pip`

## 一键自动部署（推荐）
- 在本机进入项目根目录，执行 Python：
  - 环境变量（可选）：
    - `DEPLOY_HOST`：默认 `2.0.0.2`
    - `DEPLOY_USER`：默认 `debian`
    - `DEPLOY_PASS`：默认 `9090`
    - `DEPLOY_DIR`：默认 `/home/debian/tht`
    - `MYSQL_ROOT_PASSWORD`：默认 `Htkis&0011`
    - `APP_PORT`：默认 `27315`
    - `BASE_URL`：默认 `http://192.168.65.201/data/th`
    - `DATABASE_URL`：默认 `mysql+pymysql://admin:admin888@localhost:3306/Temperature`
- 运行：
  - `python scripts/deploy_remote.py`
- 自动执行的步骤：
  - 停止并移除旧服务与目录（包括 `Temperature&Humidity_Transmitter`、`/home/debian/Temperature`）
  - 通过 SFTP 将当前项目上传到 `/home/debian/tht`
  - 写入 `/etc/temperature.env`
  - 安装系统依赖：`python3`、`venv`、`pip`、`ufw`、`mysql-server`
  - 根据实际数据库类型（MySQL/MariaDB）初始化 root 密码、创建库与 `admin` 用户
  - 创建虚拟环境并安装 `requirements.txt`
  - 安装并启动 systemd 服务 `temperature.service`
  - 开放防火墙端口（含 27315、3306）
  - 健康检查：`http://<DEPLOY_HOST>:27315/api/health`

## 手动部署
- 服务器上执行：
  - 创建目录：`sudo mkdir -p /home/debian/tht && sudo chown -R debian:debian /home/debian/tht`
  - 将项目拷贝至该目录
  - Python 依赖：
    - `python3 -m venv /home/debian/tht/.venv`
    - `. /home/debian/tht/.venv/bin/activate && pip install -r requirements.txt`
  - 配置环境文件：`/etc/temperature.env`
    - 示例参考 `scripts/temperature.env.example`
  - 数据库初始化（以 MySQL 为例）：
    - `sudo mysql -e "ALTER USER 'root'@'localhost' IDENTIFIED WITH caching_sha2_password BY 'Htkis&0011';"`
    - `mysql -uroot -p'Htkis&0011' -e "CREATE DATABASE IF NOT EXISTS Temperature;"`
    - `mysql -uroot -p'Htkis&0011' -e "CREATE USER 'admin'@'%' IDENTIFIED WITH caching_sha2_password BY 'admin888'; GRANT ALL PRIVILEGES ON Temperature.* TO 'admin'@'%'; FLUSH PRIVILEGES;"`
  - 安装服务：
    - `sudo cp /home/debian/tht/scripts/temperature.service /etc/systemd/system/temperature.service`
    - `sudo systemctl daemon-reload && sudo systemctl enable temperature.service && sudo systemctl restart temperature.service`
  - 防火墙：
    - `sudo ufw --force enable`
    - `sudo ufw allow 22/tcp && sudo ufw allow 80/tcp && sudo ufw allow 8080/tcp && sudo ufw allow 27315/tcp && sudo ufw allow 3306/tcp`

## 验证
- 健康检查：`curl http://<server_ip>:27315/api/health` 应返回 `{"status":"ok"}`
- 版本：`curl http://<server_ip>:27315/api/version`
- Web 静态页：`http://<server_ip>:27315/web/index.html`

## 常见问题
- 数据库连接失败：
  - 脚本已自动区分 MySQL 的用户认证插件
  - 如仍失败，检查：`journalctl -u temperature.service -n 100`
- 服务未启动：
  - `systemctl status --no-pager temperature.service`
  - 确认 `/home/debian/tht/.venv/bin/python` 存在且可用

## 访问与账号
- 初始管理员账号：`admin`，密码：`admin123`
- 修改后续配置：编辑 `/etc/temperature.env` 并 `systemctl restart temperature.service`
