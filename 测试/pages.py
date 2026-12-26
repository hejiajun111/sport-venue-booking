"""在开发库中验证页面、角色隔离和表单防伪校验。"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import app

if os.getenv("DB_NAME") != "sport_dev_test":
    sys.exit("仅在独立开发库 sport_dev_test 运行")

app.testing = True
for user, pages in {
    "admin": "dashboard venue court staff members orders report settings password",
    "east": "orders report password",
    "lake": "orders report password",
    "demo": "reserve orders wallet password",
}.items():
    with app.test_client() as client:
        entry = "/" if user == "demo" else "/admin"
        assert client.get(entry).status_code == 200
        assert client.post(entry, data={"op": "login"}).status_code == 403
        with client.session_transaction() as state:
            csrf = state["csrf"]
        result = client.post(entry, data=dict(op="login", login=user, pwd="Sport1234", csrf=csrf),
                             follow_redirects=True)
        assert "退出" in result.get_data(as_text=True)
        for page in pages.split():
            assert client.get("/?page=" + page).status_code == 200
        if user != "admin":
            assert "保存设置" not in client.get("/?page=settings").get_data(as_text=True)
            with client.session_transaction() as state:
                csrf = state["csrf"]
            assert client.post("/", data=dict(op="settings", csrf=csrf)).status_code == 403
        print(user, "页面与权限检查通过")
