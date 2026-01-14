# 温湿度采集系统部署文档

## 1. 版本信息
- **当前版本**: v1.1.1
- **发布日期**: 2026-01-14
- **更新内容**: 
  - 修复 163 邮箱 SMTP 发送 553 错误 (完善认证逻辑)。
  - 修正报警冷却时间判定逻辑 (统一使用服务器本地时间)。
  - 增加报警阈值配置持久化 (/etc/temperature.env)。
  - 重构前端界面，分离看板、设置页与独立曲线页。
  - 修复 QQ 邮箱 SMTP SSL 握手问题。
  - 优化 HTTP/0.9 设备数据采集兼容性。
  - 实现设置页面安全认证 (JWT)。

## 2. 系统要求与依赖

### 2.1 远程服务器环境
- **操作系统**: Debian 10/11/12 或 Ubuntu 20.04/22.04 LTS (推荐 Debian 12)
- **Python 版本**: Python 3.9+ (建议 3.11)
- **数据库**: MySQL 5.7+/MariaDB 10.5+
- **网络**: 
  - 需开放端口: `27315` (Web服务)
  - 需允许访问采集设备 IP (如 `192.168.65.201`)
  - 需允许访问外网 SMTP 服务器 (如 `smtp.qq.com:465`)

### 2.2 Python 依赖库
见 `requirements.txt`:
```text
fastapi==0.115.5
uvicorn==0.32.0
SQLAlchemy==2.0.36
httpx==0.27.2
beautifulsoup4==4.12.3
python-jose==3.3.0
passlib[bcrypt]==1.7.4
pymysql==1.1.1
reportlab==4.2.5
python-multipart==0.0.9
cryptography==46.0.3
paramiko==3.5.0
```

## 3. 部署方式

### 3.1 目录结构
```
/home/debian/tht/        # 部署根目录
├── server/              # 后端源码
│   ├── main.py
│   ├── tasks.py         # 采集任务与Socket客户端
│   ├── notify.py        # 邮件报警逻辑
│   └── ...
├── web/                 # 前端静态资源
│   ├── dashboard.html   # 公开看板
│   ├── chart.html       # 独立曲线图
│   ├── settings.html    # 安全设置页
│   └── index.html       # 登录页
├── scripts/             # 运维脚本
├── requirements.txt     # 依赖清单
└── .venv/               # 虚拟环境 (自动创建)
```

### 3.2 首次部署流程 (自动化)
本项目提供自动化部署脚本 `scripts/deploy_remote.py`，可在开发机 (Windows) 直接运行。

1. **配置部署参数**:
   在开发机设置环境变量，或直接修改 `scripts/deploy_remote.py` 中的默认值:
   - `DEPLOY_HOST`: 远程服务器 IP (如 `192.168.1.34`)
   - `DEPLOY_USER`: SSH 用户名 (默认 `debian`)
   - `DEPLOY_PASS`: SSH 密码
   - `DEPLOY_DIR`: 远程部署目录 (默认 `/home/debian/tht`)

2. **执行部署**:
   ```powershell
   python scripts/deploy_remote.py
   ```
   脚本会自动完成以下步骤:
   - 通过 SSH 连接服务器。
   - 创建目录并上传所有代码文件。
   - 创建 Python 虚拟环境 (`.venv`) 并安装 `requirements.txt` 中的依赖。
   - 配置并启动 Systemd 服务 (`temperature.service`)。

### 3.3 增量更新 (代码同步)
如果仅修改了部分代码 (如前端页面或后端逻辑)，可使用 `scripts/sync_remote_files.py` 进行快速同步。

1. **执行同步**:
   ```powershell
   python scripts/sync_remote_files.py
   ```
   该脚本会:
   - 上传修改后的核心文件 (`main.py`, `dashboard.html` 等)。
   - 自动重启远程 `temperature.service` 服务使更改生效。

### 3.4 手动维护命令
在远程服务器上:

- **查看服务状态**:
  ```bash
  sudo systemctl status temperature.service
  ```
- **查看日志**:
  ```bash
  sudo journalctl -u temperature.service -f
  ```
- **重启服务**:
  ```bash
  sudo systemctl restart temperature.service
  ```
- **手动启动 (调试模式)**:
  ```bash
  cd /home/debian/tht
  ./.venv/bin/python -m uvicorn server.main:app --host 0.0.0.0 --port 27315
  ```

## 4. 常见问题排查

1. **采集失败 (HTTP/0.9)**:
   - 现象: 日志显示 `httpx` 连接错误。
   - 原因: 某些旧设备使用非标准 HTTP/0.9 协议。
   - 解决: 系统已内置 Socket 客户端 (`server/tasks.py`) 自动处理此情况，无需人工干预。

2. **邮件发送失败 (503 Error)**:
   - 现象: `Error: need EHLO and AUTH first`
   - 原因: QQ 邮箱等 SMTP SSL (465) 模式下不应发送 `EHLO` 指令。
   - 解决: `server/notify.py` 已针对 QQ 邮箱优化，直接建立 SSL 连接并登录。

3. **服务无法启动**:
   - 检查端口占用: `sudo netstat -tulpn | grep 27315`
   - 检查依赖安装: 进入 `.venv` 手动尝试 `import fastapi`。

## 5. 数据库与防火墙详细配置

### 5.1 MySQL 安装与配置
本系统仅支持 MySQL。生产环境建议使用 MySQL 以获得更好的性能和稳定性。

#### 1. 安装 MySQL Server
在 Debian/Ubuntu 服务器上执行：
```bash
sudo apt update
sudo apt install default-mysql-server -y
```

#### 2. 安全初始化
执行安全脚本，设置 root 密码并移除不安全的默认设置：
```bash
sudo mysql_secure_installation
```
按提示操作：
- Switch to unix_socket authentication? [Y/n] **n**
- Change the root password? [Y/n] **y** (设置您的 root 密码)
- Remove anonymous users? [Y/n] **y**
- Disallow root login remotely? [Y/n] **y**
- Remove test database and access to it? [Y/n] **y**
- Reload privilege tables now? [Y/n] **y**

#### 3. 创建数据库与用户
登录数据库控制台：
```bash
sudo mysql -u root -p
```
在 MySQL 提示符下执行以下 SQL (请修改密码 `your_password`)：
```sql
-- 创建数据库
CREATE DATABASE tht CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

-- 创建用户 (仅限本地访问)
CREATE USER 'tht_user'@'localhost' IDENTIFIED BY 'your_password';

-- 授权
GRANT ALL PRIVILEGES ON tht.* TO 'tht_user'@'localhost';
FLUSH PRIVILEGES;
EXIT;
```

#### 4. 配置系统连接 MySQL
修改部署目录下的 `temperature.env` 文件 (如果没有则创建)：
```ini
# 将默认的 SQLite 连接字符串注释掉
# DATABASE_URL=sqlite:///./data.db

# 启用 MySQL 连接字符串
DATABASE_URL=mysql+pymysql://tht_user:your_password@localhost:3306/tht
```
重启服务生效：
```bash
sudo systemctl restart temperature.service
```

### 5.2 系统防火墙 (UFW) 配置
为了服务器安全，建议配置 UFW (Uncomplicated Firewall) 防火墙，仅开放必要端口。

#### 1. 安装 UFW
```bash
sudo apt install ufw -y
```

#### 2. 配置规则
**注意**：务必先允许 SSH 端口，否则启用防火墙后可能会断开连接！

```bash
# 1. 允许 SSH 连接 (默认 22 端口)
sudo ufw allow 22/tcp
# 如果您的 SSH 端口不是 22，请修改为对应端口，例如：sudo ufw allow 2222/tcp

# 2. 允许本系统 Web 服务端口
sudo ufw allow 27315/tcp

# 3. (可选) 如果需要远程连接数据库，允许 3306 端口
# 警告：出于安全考虑，建议不要对公网开放数据库端口
# sudo ufw allow 3306/tcp

# 4. 设置默认策略 (拒绝入站，允许出站)
sudo ufw default deny incoming
sudo ufw default allow outgoing
```

#### 3. 启用防火墙
```bash
sudo ufw enable
```
系统会提示确认，输入 `y` 并回车。

#### 4. 查看防火墙状态
```bash
sudo ufw status verbose
```
输出示例：
```text
Status: active
Logging: on (low)
Default: deny (incoming), allow (outgoing), disabled (routed)
New profiles: skip

To                         Action      From
--                         ------      ----
22/tcp                     ALLOW IN    Anywhere
27315/tcp                  ALLOW IN    Anywhere
22/tcp (v6)                ALLOW IN    Anywhere (v6)
27315/tcp (v6)             ALLOW IN    Anywhere (v6)
```

### 5.3 开启 MySQL 远程访问 (仅限特定 IP)
如果确实需要从开发机远程连接服务器上的 MySQL，建议仅允许开发机 IP 访问。

1. **修改 MySQL 配置**：
   编辑 `/etc/mysql/mariadb.conf.d/50-server.cnf`：
   ```ini
   # 找到 bind-address 行，修改为 0.0.0.0
   bind-address = 0.0.0.0
   ```
   重启 MySQL：
   ```bash
   sudo systemctl restart mysql
   ```

2. **授权远程用户**：
   ```sql
   -- 允许 root 从任意 IP 登录 (不推荐) 或特定 IP
   GRANT ALL PRIVILEGES ON *.* TO 'root'@'%' IDENTIFIED BY 'root_password' WITH GRANT OPTION;
   FLUSH PRIVILEGES;
   ```

3. **防火墙允许特定 IP**：
   ```bash
   # 仅允许 192.168.1.5 (开发机) 访问 3306
   sudo ufw allow from 192.168.1.5 to any port 3306
   ```

## 6. 系统功能与操作说明

### 6.1 数据看板 (Dashboard)
- **访问地址**: `http://<服务器IP>:27315/web/dashboard.html`
- **功能**:
  - **实时数据**: 顶部仪表盘显示最新的温度和湿度。
  - **历史记录**: 底部表格显示最近采集的数据记录。
  - **快捷入口**: 提供跳转至“全屏曲线”和“系统设置”的按钮。
  - **无需登录**: 所有人均可查看，方便大屏展示。

### 6.2 全屏曲线 (Full-screen Chart)
- **访问地址**: 点击看板上的“全屏曲线”按钮，或访问 `http://<服务器IP>:27315/web/chart.html`
- **功能**:
  - 专为大屏监控设计，无干扰元素。
  - **双色曲线**: 红色显示温度，蓝色显示湿度。
  - **自动刷新**: 页面每 5 秒自动获取最新数据并刷新曲线。
  - **平滑显示**: 曲线经过平滑处理，且隐藏了具体数据点圆点，视觉效果更佳。

### 6.3 系统设置 (Settings)
- **访问地址**: 点击看板上的“系统设置”按钮，或访问 `http://<服务器IP>:27315/web/settings.html`
- **安全验证**: 必须登录。默认账号: `admin`，默认密码: `admin123`。
- **配置功能**:
  - **采集配置**:
    - **源地址**: 采集设备的 HTTP 接口地址 (支持 HTTP/0.9)。
    - **采集间隔**: 单位为秒 (建议 10-60秒)。
    - **报警阈值**: 设定温度和湿度的上限，超过即触发报警。
  - **报警配置**:
    - **接收邮箱**: 接收报警通知的邮箱地址。
    - **启用开关**: 全局开启或关闭邮件报警功能。
  - **SMTP 服务配置**:
    - 配置发送方的 SMTP 服务器 (如 smtp.qq.com)。
    - 支持 SSL/TLS (端口 465) 和普通模式 (端口 25)。
    - 针对 QQ 邮箱已做特殊优化 (自动处理 EHLO 问题)。
- **操作控制**:
  - **保存配置**: 保存当前修改的参数。
  - **测试邮件**: 发送一封测试邮件以验证 SMTP 配置是否正确。
  - **启动/停止采集**: 手动控制后台采集任务的运行状态。

## 7. 离线安装 (Offline Installation)
对于无法连接互联网的服务器 (Debian 13)，可使用本系统提供的离线安装包进行部署。

### 7.1 生成安装包
在可联网且已部署本系统的 Debian 13 服务器上，或使用提供的工具生成 `tht_offline_installer.tar.gz`。
该安装包内含：
- **系统依赖 (deb)**: python3-full, default-mysql-server, ufw 等及其所有依赖。
- **Python 依赖 (whl)**: fastapi, sqlalchemy 等所有三方库。
- **项目源码**: 最新版本的代码。
- **自动安装脚本**: `install.sh`。

### 7.2 安装步骤
1. **上传**: 将 `tht_offline_installer.tar.gz` 传输到目标服务器的任意目录 (如 `/home/debian/`)。
2. **解压**:
   ```bash
   tar -xzf tht_offline_installer.tar.gz
   ```
3. **执行安装**:
   ```bash
   cd tht_offline_installer
   sudo ./install.sh
   ```
4. **等待完成**:
   脚本会自动执行以下操作：
   - 离线安装所有 deb 包。
   - 配置防火墙 (开放 22, 27315 端口)。
   - 启动 MySQL 数据库。
   - 创建 Python 虚拟环境并离线安装 whl 库。
   - 部署并启动 `temperature.service`。

5. **验证**:
   安装完成后，访问 `http://<服务器IP>:27315` 即可使用。
