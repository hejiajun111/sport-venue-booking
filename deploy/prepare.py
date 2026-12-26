"""仅首次部署执行。生成的敏感文件不进入镜像及提交包。"""
from pathlib import Path
import hashlib, os, re, secrets
os.umask(0o077)
root=Path(__file__).resolve().parents[1]
out=root/'deploy/init'
out.mkdir(exist_ok=True)
if (root/'.env').exists() or any(out.iterdir()) or (root/'deploy/accounts.txt').exists():
    raise SystemExit('已有部署材料，禁止覆盖。')
key=secrets.token_hex(24)
(root/'.env').write_text(f'MYSQL_ROOT_PASSWORD={secrets.token_hex(24)}\nDB_PASSWORD={key}\nSECRET_KEY={secrets.token_hex(32)}\n')
def sql(name):
    return (root/'sql'/name).read_text()
(out/'01_schema.sql').write_text(sql('01_schema.sql'))
demo=sql('02_demo.sql')
creds=[]
for login in ('admin','east','lake','demo'):
    pwd=secrets.token_urlsafe(14)
    salt=secrets.token_hex(8)
    digest=hashlib.scrypt(pwd.encode(),salt=salt.encode(),n=32768,r=8,p=1,maxmem=67108864).hex()
    hashed=f'scrypt:32768:8:1${salt}${digest}'
    demo,n=re.subn(r"\('"+login+r"','[^']+'",f"('{login}','{hashed}'",demo)
    assert n==1
    creds.append(f'{login}   {pwd}')
(root/'deploy/accounts.txt').write_text('会员入口 /\n后台 /admin\n'+'\n'.join(creds)+'\n')
(out/'02_demo.sql').write_text(demo[demo.index('SET NAMES'):])
(out/'03_access.sql').write_text(sql('05_settings.sql')+f"CREATE USER 'sport_app'@'%' IDENTIFIED BY '{key}';\n"+sql('04_grant.sql').replace('127.0.0.1','%'))
# 仅供 mysql 容器内的 mysql 用户读取，项目父目录须为 0700。
out.chmod(0o755)
for f in out.iterdir():
    f.chmod(0o644)
