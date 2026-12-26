# 场遇小组开发

## 在浏览器中开发

1. 用自己的 GitHub 账号 [Fork 本仓库](https://github.com/hejiajun111/sport-venue-booking/fork)，在自己的副本上开发，无需邀请。只编辑文件时可以在仓库按英文句号键打开 github.dev，或直接在网页点击铅笔图标。
2. 需要运行程序时，先在个人副本点击 Sync fork 同步上游，再从最新 main 创建分支，如 feat/member-search，再从该分支的 Code → Codespaces 创建开发空间。每人使用自己的空间，无需阿里云或 Tailscale 账号。请留意个人用量，结束后停止空间。
3. 等待依赖和独立 MySQL 启动。在 Ports 面板打开 5077，保持端口为私有。开发库预置 admin、east、lake、demo，密码均为 Sport1234。预览日志位于 /tmp/sport-preview.log，必要时运行 bash .devcontainer/preview.sh。
4. 编辑 app.py（接口和权限）、templates/index.html（页面）、static/style.css（样式）或 sql（建表、存储过程与数据）。Python 保存后重新加载，页面改动刷新查看。开发数据库卷保留修改，初始化 SQL 只在首次建库运行。修改表结构时请为已有库提供独立的升级脚本。
5. 在源代码管理面板检查差异、提交并推送个人分支。向 hejiajun111/sport-venue-booking 的 main 分支打开 Pull Request，填写变更说明和验证方法，等待 MySQL 测试通过，请维护者审阅后合并。每人用自己的账号提交，保持贡献记录。

## 在本地开发

使用 Git 克隆后可通过 VS Code 的 Dev Containers 功能打开项目。Linux 单机演示见 README。常用命令如下。

```bash
read -rp "你的 GitHub 用户名 " gh_user
git clone "https://github.com/$gh_user/sport-venue-booking.git"
cd sport-venue-booking
git remote add upstream https://github.com/hejiajun111/sport-venue-booking.git
git switch -c feat/member-search
# 修改完成后只暂存本次文件
git add templates/index.html static/style.css
git diff --cached
git commit -m "改进会员查询与移动端表格"
git push -u origin HEAD
```

## 测试与发布

GitHub Actions 对合并请求和 main 上的提交运行临时 MySQL 8.4，测试抢订、退款、跨馆权限、报表和页面。测试数据不连接演示库。手动复现时在项目根目录、有 Docker Compose 的终端运行下列命令。每次采用独立的临时项目名。

```bash
project="sport-check-$(date +%s)"
docker compose -p "$project" -f .devcontainer/compose.yaml run --rm workspace bash -ec 'python -m pip install -r requirements.txt && python 测试/check.py && python 测试/pages.py'
docker compose -p "$project" -f .devcontainer/compose.yaml down -v
```

发布与合并分开。负责人核对通过测试的具体提交和数据库迁移，备份后更新阿里云应用。详见 [部署手册](deploy/README.md)。组员无需生产密钥。不要提交个人口令、初始化凭据、数据库备份、云端演示账号、个人报告或课程资料。不要在云端演示项目执行带 -v 的 down 命令。
