"""用独立测试库导入 01、02、05 后执行。保留测试数据供核对。"""
import os
import sys
import threading
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import app, db, one, rows, pymysql

if not os.getenv('DB_NAME','').endswith('_test'):
    sys.exit('仅可在名称以 _test 结尾的专用测试库执行')
app.testing=True

def post(client, op, **kw):
    with client.session_transaction() as sess:
        token=sess['csrf']
    res=client.post('/',data=dict(csrf=token,op=op,**kw),follow_redirects=True)
    assert res.status_code==200
    return res.get_data(as_text=True)

members=[]
for login in ['runner1','runner2']:
    client=app.test_client()
    client.get('/')
    assert '注册成功' in post(client,'register',login=login,name=login,pwd='Example1234')
    assert '模拟充值成功' in post(client,'credit',amount='100')
    with client.session_transaction() as sess:
        members.append(sess['uid'])
print('注册、模拟充值通过')
gate=threading.Barrier(2)
def race(uid):
    with db() as c:
        gate.wait(timeout=5)
        try:
            c.execute('CALL sp_book(%s,1,CURDATE()+INTERVAL 2 DAY+INTERVAL 10 HOUR,48)',(uid,))
            return '成功'
        except pymysql.MySQLError as e:
            assert e.args[0]==1644
            return e.args[1]

with ThreadPoolExecutor(2) as pool:
    result=list(pool.map(race,members))
assert result.count('成功')==1 and any('时段已被预约' in x for x in result)
with db() as c:
    def scalar(sql,*args):
        return next(iter(one(c,sql,args).values()))
    def rejected(sql,*args):
        try:
            c.execute(sql,args)
        except pymysql.MySQLError as e:
            assert e.args[0]==1644
            return
        raise AssertionError(sql)
    mid=members[result.index('成功')]
    bid=scalar("SELECT id FROM booking WHERE member_id=%s",mid)
    assert scalar('SELECT SUM(balance) FROM account WHERE id IN (%s,%s)',*members)==152
    assert scalar("SELECT COUNT(*) FROM ledger WHERE member_id IN (%s,%s) AND action='pay'",*members)==1
    print('两连接抢订',result,'合计余额 152.00 元，扣款 1 笔')
    rejected('CALL sp_book(%s,3,CURDATE()+INTERVAL 2 DAY+INTERVAL 10 HOUR,120)',mid)
    rejected('CALL sp_book(%s,2,CURDATE()+INTERVAL 2 DAY+INTERVAL 10 HOUR,1)',mid)
    rejected("CALL sp_handle(4,%s,'cancel')",bid)
    c.execute("CALL sp_handle(%s,%s,'cancel')",(mid,bid))
    rejected("CALL sp_handle(%s,%s,'cancel')",mid,bid)
    assert scalar('SELECT balance FROM account WHERE id=%s',mid)==100
    c.execute('CALL sp_book(%s,1,CURDATE()+INTERVAL 2 DAY+INTERVAL 10 HOUR,48)',(mid,))
    print('余额不足、报价变更、越权退订、重复退款、退后重订通过')
    assert scalar('SELECT SUM(amount) FROM v_rental')==342
    rejected("CALL sp_handle(3,6,'done')")
    c.execute("CALL sp_handle(2,6,'done')")
    rejected("CALL sp_handle(2,6,'done')")
    c.execute("CALL sp_handle(2,7,'absent')")
    for dimension in ('court_id','category_id','handler_id'):
        rs=rows(c,f'SELECT {dimension},SUM(amount) s FROM v_rental GROUP BY {dimension}')
        assert sum(x['s'] for x in rs)==390
    assert scalar("SELECT COUNT(*) FROM account a WHERE balance<>COALESCE((SELECT SUM(delta) FROM ledger WHERE member_id=a.id),0)")==0
    print('跨馆拦截、结单、重复结单拦截、未到场、三维合计 390.00 元、余额对账通过')
    print(rows(c,"EXPLAIN SELECT id FROM booking WHERE court_id=1 AND slot=CURDATE()+INTERVAL 2 DAY+INTERVAL 10 HOUR"))
admin=app.test_client()
admin.get('/')
assert '登录成功' in post(admin,'login',login='admin',pwd='Sport1234')
for op,kw in [('venue',dict(name='新馆',address='测试路')),('court',dict(venue=3,category=1,name='新场地',price=33)),('staff',dict(venue=3,name='管理员',login='staff3',pwd='Example1234'))]:
    assert '已保存' in post(admin,op,**kw)
with db() as c:
    sid=one(c,"SELECT id FROM account WHERE login='staff3'")['id']
assert '已保存' in post(admin,'staff',id=sid,name='更名',venue=3,login='staff3')
assert '已保存' in post(admin,'court',id=7,name='场地二',price=44)
assert '已保存' in post(admin,'venue',id=3,name='馆二',address='测试路2号')
assert '仍有未处理订单' in post(admin,'toggle_court',id=1)
for op,key in [('toggle_staff',sid),('toggle_court',7)]:
    assert '已保存' in post(admin,op,id=key)
    assert '已保存' in post(admin,op,id=key)
print('场馆、场地、人员新增修改，停用保护与恢复通过')
