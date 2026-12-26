# 云端部署手册

本项目使用 Docker Compose 管理 MySQL 8.4 和 Gunicorn + Flask 两个容器。数据库使用命名卷 sport_sportdata，不发布数据库端口。应用发布至宿主机 127.0.0.1:5077。通过 Tailscale Serve 的 8443 端口提供私网 HTTPS，访客需要处于同一获授权的 Tailscale 网络。

## 访问与演示

访问服务器的 HTTPS 根路径为会员端，/admin 为员工与公司管理员入口。两处均根据登录角色分配权限，登录后点击右上角身份可更改密码。会员可自行注册。admin 可调整公告、注册开关、可约天数与单次模拟充值上限，停用或恢复会员。east 和 lake 各管理一座场馆。演示账号采用随机密码，线下单独交付，不能使用本地示例密码。演示库仅存放模拟数据。

## 新服务器首次部署

使用具有 Docker Compose、Python 3 和已登录 Tailscale 的 Linux 服务器。将源码放在 /opt/apps/sport，首次执行以下命令。以 tailscale serve status 中显示的地址访问。

```bash
cd /opt/apps/sport
chmod 700 .
python3 deploy/prepare.py
docker compose up -d --build --wait
tailscale serve --bg --https=8443 http://127.0.0.1:5077
tailscale serve status
docker compose ps
curl -fsS http://127.0.0.1:5077/healthz
```

prepare.py 仅运行一次。请妥善保护 .env、deploy/init 和 deploy/accounts.txt，禁止提交到公共仓库。原始初始化文件必须置于受限目录。系统使用 Secure Cookie，登录请走 HTTPS。有意设置较低的容器内存上限以适应小型服务器。

## 日常运维
若默认依赖下载慢，可先执行 `docker compose build --build-arg PIP_INDEX_URL=https://mirrors.aliyun.com/pypi/simple/ web`，再运行 `docker compose up -d --no-build`。

```bash
cd /opt/apps/sport
docker compose ps
docker compose logs --tail 50 web
bash deploy/backup.sh
docker compose exec -T db sh -c 'MYSQL_PWD="$MYSQL_ROOT_PASSWORD" mysql -uroot sport' < sql/03_check.sql
# 更新应用代码后，保留原有数据库卷和配置
docker compose up -d --build --no-deps web
```

备份脚本在 /opt/backups/sport 生成压缩全备及校验文件。课程演示环境采用手动备份，正式环境需另行安排异机复制和归档。先在隔离 MySQL 实例中进行恢复验证。数据库版本升级时需显式运行迁移脚本，已有卷不会重复初始化。不要使用 docker compose down -v，以免删除业务数据。
