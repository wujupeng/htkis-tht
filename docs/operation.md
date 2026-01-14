# 操作说明文档

## 服务管理
- 启动：`sudo systemctl start temperature.service`
- 停止：`sudo systemctl stop temperature.service`
- 重启：`sudo systemctl restart temperature.service`
- 查看状态：`sudo systemctl status --no-pager temperature.service`
- 查看日志：`sudo journalctl -u temperature.service --no-pager -n 100`

## 配置管理
- 配置文件：`/etc/temperature.env`
- 常用项：
  - `STRICT_DB`：是否严格要求数据库连接（`1` 或 `0`）
  - `BASE_URL`：采集数据源地址
  - `DATABASE_URL`：数据库连接串（MySQL）
  - `SAMPLING_INTERVAL_SECONDS`：采样间隔（秒）
  - `ACCESS_TOKEN_EXPIRE_MINUTES`：令牌过期时间（分钟）
- 修改配置后执行：`sudo systemctl restart temperature.service`

## 数据库
- 管理账号：
  - root：`Htkis&0011`
  - 应用账号：admin/admin888
- 连接：
  - `mysql -uroot -p'Htkis&0011'`
  - 数据库名：`Temperature`
- 备份示例：
  - `mysqldump -uroot -p'Htkis&0011' Temperature > /home/debian/backup/temperature.sql`
- 恢复示例：
  - `mysql -uroot -p'Htkis&0011' Temperature < /home/debian/backup/temperature.sql`

## 接口与页面
- 健康检查：`GET /api/health` → `{"status":"ok"}`
- 版本信息：`GET /api/version` → `{"version": "...", "build_time": "..."}`
- Web 页面：`http://<server_ip>:27315/web/index.html`
- 登录默认账号：`admin/admin123`

## 故障排查
- 服务无法启动：
  - 检查日志：`journalctl -u temperature.service -n 200`
  - 检查 Python 依赖是否安装：`/home/debian/tht/.venv/bin/python -m pip list`
- 数据采集失败：
  - 检查 `BASE_URL` 可达性
  - 检查 `server/tasks.py` 中采集状态 `/api/health` 的返回字段
- 数据库连接失败：
  - 确认 `DATABASE_URL` 正确
  - 确认 MySQL 服务运行：`sudo systemctl status mysql`

## Windows 部署（可选）
- 使用脚本：`scripts/windows_setup.ps1`
- 参数说明：
  - `Port` 默认 `27315`
  - 会创建虚拟环境并安装依赖，写入 `temperature.env`，注册计划任务并开放防火墙端口

## 安全与维护
- 防火墙：`sudo ufw status` 查看规则；需要时开放 `27315/tcp` 与 `3306/tcp`
- 定期备份数据库与环境文件
- 升级步骤：
  - 重新执行自动部署脚本或替换代码后 `sudo systemctl restart temperature.service`
