# 场遇 · 运动场地预约管理平台

[在线开发](https://codespaces.new/hejiajun111/sport-venue-booking) · [协作说明](CONTRIBUTING.md) · [自动测试](https://github.com/hejiajun111/sport-venue-booking/actions)

开发环境使用独立 MySQL，端口 5077。欢迎 [Fork 仓库](https://github.com/hejiajun111/sport-venue-booking/fork)，在自己的分支修改并提交 Pull Request。

**Docker 云端版**请先读 [部署与管理手册](deploy/README.md)。云端采用独立随机密码，下文固定密码仅适用于本机演示。

基于 Flask、MySQL 8.4 和 Docker Compose 的多场馆预约系统。会员可以查询场地、预约、退订和模拟充值。场馆员工负责签到与结单，公司管理员维护档案并查看出租统计。每单一小时，按北京时间运行。

## 在这台 Linux 电脑上演示

在解压后的本目录以普通用户运行，依赖 uv、MariaDB 服务端和客户端、flock。脚本首次创建自己的数据目录和 Python 环境，无需启动系统数据库，不修改原有数据库。首次安装 Python 包需要网络或已有 uv 缓存。

```bash
bash 本机演示.sh
```

打开 http://127.0.0.1:5077/ ，按 Ctrl+C 停止。端口被占用时可运行 `PORT=5088 bash 本机演示.sh`。数据默认保留在 `~/.local/share/sport-venue-booking`，日志为其中的 mysql.log。需要一份全新的课堂数据时可改用新的目录启动，原库会保留。

```bash
UV_PYTHON_INSTALL_DIR="$(uv python dir)" XDG_DATA_HOME="$(mktemp -d)" bash 本机演示.sh
```

### 建议的演示顺序

演示密码均为 `Sport1234`。建议首先记录初始报表，因为结单会改变合计。不同角色可在普通窗口和隐私窗口分别登录。

1. **admin** 查询两个场馆、六块场地，查看出租统计。新导入时五单共 342 元。按场地类别核对 134 + 120 + 88，按结单人核对 216 + 126。试建一个场馆、场地和员工，再修改、查询、停用、恢复。含待处理预约的场地禁止停用。
2. **新会员** 在登录页注册，模拟充值 100 元。选明天鄞州 A2 的空闲场次（48 元），余额应为 52 元。切换到“我的预约”取消后，余额恢复 100 元。查看三笔流水。也可直接用 **demo** 查看已有订单。
3. **east** 处理鄞州订单。导入时若处于 08:00 至 21:59，会附带当小时可签到的订单。任意时间均可处理预置的 6 号“使用中”和 7 号过时订单。仅完成 6 号且将 7 号记为未到场后，合计变为 390 元。**lake** 只能看到东钱湖的数据。
4. 运行 sql/03_check.sql 检查账目、订单、三组报表与 EXPLAIN。时间久了须调整报表日期以覆盖种子数据。需要重复演示时使用新目录。

## 手动部署到 MySQL

集成测试采用 MySQL 8.4，本机演示使用 MariaDB 13.1.2。两种部署方式任选其一。手动部署先由数据库所有者在空实例中创建 sport 库和应用账号。将下方密码替换为本地独立密码。只在演示库导入 02。请保留创建存储过程与视图的定义者账号。

```sql
CREATE DATABASE sport CHARACTER SET utf8mb4;
CREATE USER 'sport_app'@'127.0.0.1' IDENTIFIED BY '<替换为独立密码>';
```

在源码目录运行以下 Bash 命令。Windows 可用 MySQL 客户端的 SOURCE 命令按相同顺序执行脚本，并在当前终端配置同名环境变量。应用默认连接 127.0.0.1 的 3306 端口，数据库和账号默认是 sport、sport_app。可通过 DB_HOST、DB_PORT、DB_NAME、DB_USER、DB_PASSWORD 调整。DB_SOCKET 仅用于本机套接字连接。

```bash
mysql -u root -p sport < sql/01_schema.sql
mysql -u root -p sport < sql/02_demo.sql
mysql -u root -p sport < sql/05_settings.sql
mysql -u root -p < sql/04_grant.sql
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
read -rsp '应用数据库密码 ' DB_PASSWORD
export DB_PASSWORD
python app.py
```

本机脚本通过操作系统账号连接私有套接字，权限高于独立部署的应用账号。Flask 开发服务器只监听回环地址。勿将演示密码和充值功能直接用于公网。实际部署前应设置 SECRET_KEY、使用 HTTPS 和正式 WSGI 服务，限制网络与数据库权限。

## 文件及测试

- app.py、templates、static 是 Web 源码。sql/01_schema.sql 含 6 张表、2 个视图、3 个存储过程及完整性约束。02_demo.sql 提供相对导入日期生成的初始数据。03_check.sql 前三个查询结果应为空。05_settings.sql 提供独立的平台设置表，04_grant.sql 用于手动部署。
- 测试/check.py 只在专用空测试库运行，会增加账户和预约并改变订单状态。用有建库权限的账号另建 sport_test，按 01、02、05 顺序导入，再用有权限访问该测试库的账号运行。不要复用已经运行过测试的库。禁止关闭 Python 断言。
- 例如，在已安装上述依赖且使用本机管理账号的隔离测试环境执行以下命令。环境变量中的密码只保留在当前进程环境。

```bash
mysql -u root -p -e 'CREATE DATABASE sport_test CHARACTER SET utf8mb4'
mysql -u root -p sport_test < sql/01_schema.sql
mysql -u root -p sport_test < sql/02_demo.sql
mysql -u root -p sport_test < sql/05_settings.sql
read -rsp '测试库密码 ' DB_PASSWORD
export DB_PASSWORD
DB_USER=root DB_NAME=sport_test python 测试/check.py
```

测试覆盖注册、充值、两连接抢订、余额及报价校验、退订与重订、跨馆限制、结算、对账及维护。报告第 2.5 节提供 MySQL 备份、恢复和复制配置。实际做过 MariaDB 全量逻辑导出与异库导入，未实测 MySQL 时间点恢复和集群故障切换。

## 许可证

[MIT](LICENSE) © 2026 hejiajun111
