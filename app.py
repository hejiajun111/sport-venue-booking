import os
import secrets
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone, date
from decimal import Decimal, InvalidOperation

import pymysql
from flask import Flask, abort, flash, redirect, render_template, request, session
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = os.getenv('SECRET_KEY') or secrets.token_hex(32)
app.config.update(MAX_CONTENT_LENGTH=32768, SESSION_COOKIE_SAMESITE='Lax', SESSION_COOKIE_NAME='sport_sid',
                  SESSION_COOKIE_SECURE=os.getenv('HTTPS_ONLY')=='1', PERMANENT_SESSION_LIFETIME=timedelta(hours=8))
tz = timezone(timedelta(hours=8))
labels = dict(booked='已预约', using='使用中', done='已完成', absent='未到场', cancel='已取消',
              credit='模拟充值', pay='预约扣费', refund='退订退款', member='会员', staff='场馆管理员', admin='公司管理员')


@contextmanager
def db():
    with pymysql.connect(host=os.getenv('DB_HOST', '127.0.0.1'), port=int(os.getenv('DB_PORT',3306)),
                         user=os.getenv('DB_USER','sport_app'), password=os.getenv('DB_PASSWORD',''),
                         unix_socket=os.getenv('DB_SOCKET'), database=os.getenv('DB_NAME','sport'),
                         charset='utf8mb4', cursorclass=pymysql.cursors.DictCursor,
                         init_command="SET time_zone='+08:00'", autocommit=True) as conn:
        with conn.cursor() as cur:
            yield cur


def rows(cur, sql, args=()):
    cur.execute(sql, args)
    return cur.fetchall()


def one(cur, sql, args=()):
    cur.execute(sql, args)
    return cur.fetchone()


def field(key, length=40):
    val = request.form.get(key,'').strip()
    if not 1 <= len(val) <= length:
        raise ValueError
    return val


def money(key):
    val = Decimal(field(key, 12))
    if not val.is_finite() or val <= 0 or val >= 10**8 or val.as_tuple().exponent < -2:
        raise ValueError
    return val


def password():
    val = field('pwd',100)
    if len(val)<8:
        raise ValueError
    return generate_password_hash(val)


@app.after_request
def secure_response(response):
    if request.endpoint != 'static':
        response.headers['Cache-Control']='no-store'
    response.headers['X-Frame-Options']='DENY'
    response.headers['X-Content-Type-Options']='nosniff'
    response.headers['Referrer-Policy']='same-origin'
    return response


@app.get('/healthz')
def health():
    with db() as c:
        one(c,'SELECT id FROM platform_settings WHERE id=1')
    return 'ok'


def manage(c, op):
    f = request.form
    key = int(f.get('id',0))
    if op=='settings':
        days=int(f['days'])
        limit=money('limit')
        if not 1<=days<=7 or limit>10000:
            raise ValueError
        c.execute('UPDATE platform_settings SET notice=%s,registration=%s,days_ahead=%s,credit_limit=%s WHERE id=1',
                  (field('notice',180),int('registration' in f),days,limit))
    elif op=='toggle_member':
        c.execute("UPDATE account SET active=1-active WHERE id=%s AND kind='member'",(key,))
    elif op=='venue':
        args = (field('name'),field('address',100))
        if key:
            c.execute('UPDATE venue SET name=%s,address=%s WHERE id=%s', (*args,key))
        else:
            c.execute('INSERT INTO venue(name,address) VALUES(%s,%s)',args)
    elif op=='court':
        args = (field('name'),money('price'))
        if key:
            c.execute('UPDATE court SET name=%s,price=%s WHERE id=%s', (*args,key))
        else:
            c.execute('INSERT INTO court(name,price,venue_id,category_id) VALUES(%s,%s,%s,%s)',
                      (*args,int(f['venue']),int(f['category'])))
    elif op=='staff':
        args = (field('name'),field('login',32),int(f['venue']))
        if key:
            c.execute("UPDATE account SET name=%s,login=%s,venue_id=%s WHERE id=%s AND kind='staff'",(*args,key))
        else:
            c.execute("INSERT INTO account(name,login,venue_id,pwd,kind) VALUES(%s,%s,%s,%s,'staff')",(*args,password()))
    elif op=='toggle_staff':
        c.execute("UPDATE account SET active=1-active WHERE id=%s AND kind='staff'",(key,))
    elif op=='toggle_court':
        c.execute('START TRANSACTION')
        one(c,'SELECT id FROM court WHERE id=%s FOR UPDATE',(key,))
        if one(c,"SELECT id FROM booking WHERE court_id=%s AND state IN ('booked','using') LIMIT 1",(key,)):
            c.execute('ROLLBACK')
            return '仍有未处理订单，暂不能停用'
        c.execute('UPDATE court SET active=1-active WHERE id=%s',(key,))
        c.execute('COMMIT')
    else:
        abort(403)
    return '已保存'


def mutate(c, u, cfg):
    f = request.form
    op = field('op')
    if op=='logout':
        session.clear()
        return '已退出'
    if not u:
        login = field('login',32)
        if op=='register':
            if not cfg['registration']:
                return '暂未开放注册'
            c.execute("INSERT INTO account(login,pwd,name,kind) VALUES(%s,%s,%s,'member')",
                      (login,password(),field('name')))
            session['uid']=c.lastrowid
            return '注册成功，请先模拟充值'
        if op!='login':
            return '请重新登录'
        a = one(c,'SELECT id,pwd FROM account WHERE login=%s AND active=1',(login,))
        if not a or not check_password_hash(a['pwd'],field('pwd',100)):
            return '账号或密码错误，或账号已停用'
        session.clear()
        session['uid']=a['id']
        return '登录成功'
    uid = u['id']
    if op=='password':
        current=one(c,'SELECT pwd FROM account WHERE id=%s',(uid,))
        if not check_password_hash(current['pwd'],field('current',100)):
            return '原密码不正确'
        c.execute('UPDATE account SET pwd=%s WHERE id=%s',(password(),uid))
        session.clear()
        return '密码已修改，请重新登录'
    if u['kind']=='admin':
        return manage(c,op)
    if u['kind']=='member':
        if op=='credit':
            if money('amount')>cfg['credit_limit']:
                return '超过平台单次充值上限'
            c.execute('CALL sp_credit(%s,%s)',(uid,money('amount')))
            return '模拟充值成功'
        if op=='book':
            selected=datetime.fromisoformat(f['starts'])
            if selected.tzinfo or selected.microsecond or selected.date()>=datetime.now(tz).date()+timedelta(days=cfg['days_ahead']):
                return '已超出当前预约范围，请重新选日期'
            c.execute('CALL sp_book(%s,%s,%s,%s)',(uid,int(f['court']),selected,money('price')))
            return '预约成功，已从余额扣款'
        if op!='cancel':
            abort(403)
    elif op not in ('using','done','absent'):
        abort(403)
    c.execute('CALL sp_handle(%s,%s,%s)',(uid,int(f['id']),op))
    return '订单已更新'


@app.route('/admin',methods=['GET','POST'])
@app.route('/',methods=['GET','POST'])
def home():
    session.setdefault('csrf',secrets.token_hex(24))
    with db() as c:
        u = one(c,'SELECT id,name,kind,venue_id,balance FROM account WHERE id=%s AND active=1',(session.get('uid'),))
        cfg=one(c,'SELECT * FROM platform_settings WHERE id=1')
        if request.method=='POST':
            if request.form.get('csrf')!=session['csrf']:
                abort(403)
            try:
                flash(mutate(c,u,cfg))
                if 'uid' in session:
                    session.permanent=True
            except (ValueError,InvalidOperation,OverflowError):
                flash('请检查输入、金额精度与密码长度')
            except pymysql.MySQLError as e:
                flash(e.args[1] if e.args[0]==1644 else {1062:'账号或名称已存在',1213:'并发冲突，请重试'}.get(e.args[0],'操作失败，请检查数据后重试'))
            if 'uid' not in session and u:
                return redirect('/admin' if u['kind']!='member' else '/')
            if not u and session.get('uid'):
                return redirect('/')
            return redirect(request.full_path if request.query_string else request.path)
        if not u:
            preview=rows(c,'''SELECT v.name,v.address,COUNT(c.id) n, MIN(c.price) price,
                    GROUP_CONCAT(DISTINCT k.name ORDER BY k.name SEPARATOR ' / ') sports
                    FROM venue v JOIN court c ON c.venue_id=v.id AND c.active=1
                    JOIN category k ON k.id=c.category_id GROUP BY v.id,v.name,v.address ORDER BY v.id''')
            return render_template('index.html',cfg=cfg,preview=preview,admin_login=request.path=='/admin')
        now=datetime.now(tz).replace(tzinfo=None)
        today=now.date()
        days=[today+timedelta(days=i) for i in range(cfg["days_ahead"])]
        venues=rows(c,'SELECT * FROM venue ORDER BY id')
        cats=rows(c,'SELECT * FROM category ORDER BY id')
        role=u['kind']
        pages={'member':{'reserve':'场地预约','orders':'我的预约','wallet':'会员钱包'},
               'staff':{'orders':'到场处理','report':'出租统计'},
               'admin':{'dashboard':'运营概览','venue':'场馆','court':'场地','staff':'管理人员',
                        'members':'会员','orders':'全部预约','report':'出租统计','settings':'系统设置'}}[role]
        page=request.args.get('page')
        if page not in pages and page!='password':
            page=next(iter(pages))
        args=request.args
        vid=u['venue_id'] or args.get('venue',0,type=int)
        cat=args.get('cat',0,type=int)
        query=args.get('q','').strip()
        data={}
        if page=='dashboard':
            c.execute('START TRANSACTION WITH CONSISTENT SNAPSHOT')
            data['summary']=one(c,'''SELECT (SELECT COUNT(*) FROM court WHERE active=1) courts,
              (SELECT COUNT(*) FROM account WHERE kind='member' AND active=1) members,
              (SELECT COUNT(*) FROM booking WHERE state IN ('booked','using') AND starts>=CURDATE() AND starts<CURDATE()+INTERVAL 1 DAY) pending,
              (SELECT COALESCE(SUM(amount),0) FROM booking WHERE state='done' AND starts>=CURDATE()-INTERVAL 29 DAY AND starts<CURDATE()+INTERVAL 1 DAY) revenue''')
            data['recent']=rows(c,'SELECT * FROM v_order ORDER BY id DESC LIMIT 6')
            data['byvenue']=rows(c,'''SELECT v.name,COUNT(r.id) n,COALESCE(SUM(r.amount),0) revenue
                FROM venue v LEFT JOIN v_rental r ON r.venue_id=v.id AND r.starts>=CURDATE()-INTERVAL 29 DAY
                AND r.starts<CURDATE()+INTERVAL 1 DAY GROUP BY v.id,v.name ORDER BY revenue DESC''')
            c.execute('COMMIT')
        elif page=='members':
            num=max(1,args.get('p',1,type=int))
            data.update(num=num,members=rows(c,"SELECT id,login,name,balance,active FROM account WHERE kind='member' AND (name LIKE %s OR login LIKE %s) ORDER BY id DESC LIMIT 21 OFFSET %s",('%'+query+'%','%'+query+'%',(num-1)*20)))
        elif page in ('reserve','court'):
            sql='SELECT c.*,v.name venue,k.name category FROM court c JOIN venue v ON c.venue_id=v.id JOIN category k ON k.id=c.category_id WHERE c.name LIKE %s'
            params=['%'+query+'%']
            if vid:
                sql+=' AND c.venue_id=%s'
                params.append(vid)
            if cat:
                sql+=' AND c.category_id=%s'
                params.append(cat)
            if page=='reserve':
                sql+=' AND c.active=1'
            data['courts']=rows(c,sql+' ORDER BY c.venue_id,c.id',params)
            day=next((d for d in days if str(d)==args.get('day')),days[1] if now.hour>=21 and len(days)>1 else today)
            slots=[datetime.combine(day,datetime.min.time())+timedelta(hours=i) for i in range(8,22)]
            data.update(day=day,days=days,slots=slots,busy={(r['court_id'],r['slot']) for r in
                rows(c,'SELECT court_id,slot FROM booking WHERE slot>=%s AND slot<%s',(day,day+timedelta(days=1)))})
        elif page=='staff':
            data['staff']=rows(c,"SELECT id,login,name,active,venue_id FROM account WHERE kind='staff' AND (name LIKE %s OR login LIKE %s) AND (%s=0 OR venue_id=%s)",('%'+query+'%','%'+query+'%',vid,vid))
        elif page=='wallet':
            data['flows']=rows(c,'SELECT * FROM ledger WHERE member_id=%s ORDER BY id DESC LIMIT 100',(u['id'],))
        elif page=='orders':
            cond,par=('member_id=%s',[u['id']]) if role=='member' else ('venue_id=%s',[vid]) if vid else ('1',[])
            state=args.get('state','')
            if state:
                cond+=' AND state=%s'
                par.append(state)
            num=max(1,args.get('p',1,type=int))
            data.update(num=num,state=state,orders=rows(c,'SELECT * FROM v_order WHERE '+cond+' ORDER BY id DESC LIMIT 21 OFFSET %s',(*par,20*(num-1))))
        elif page=='report':
            try:
                begin=date.fromisoformat(args.get('begin',str(today-timedelta(days=29))))
                end=date.fromisoformat(args.get('end',str(today)))
                if begin>end or end==date.max:
                    raise ValueError
            except ValueError:
                return '日期范围无效',400
            scope=' AND venue_id=%s' if vid else ''
            params=[begin,end+timedelta(days=1)]+([vid] if vid else [])
            metrics={}
            c.execute("START TRANSACTION WITH CONSISTENT SNAPSHOT")
            for title,cols in [('场地','court_id,venue,court'),('场地类别','category_id,category'),('结单人员','handler_id,handler')]:
                metrics[title]=rows(c,f'SELECT {cols},COUNT(*) n,SUM(amount) total FROM v_rental WHERE starts>=%s AND starts<%s {scope} GROUP BY {cols} ORDER BY total DESC,1',params)
            c.execute("COMMIT")
            data.update(metrics=metrics,begin=begin,end=end)
        return render_template('index.html',u=u,cfg=cfg,pages=pages,page=page,venues=venues,cats=cats,
                               vid=vid,cat=cat,q=query,now=now,hour=timedelta(hours=1),labels=labels,**data)


if __name__=='__main__':
    app.run(host='127.0.0.1',port=int(os.getenv('PORT','5077')))
