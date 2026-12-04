"""飞行水位冻结：升代只抬没在飞的后续钉，飞行补所见确认序钉旧代见证。"""
from pathlib import Path
import os
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ["数据目录"] = str(ROOT / "data-test-frozen")
os.environ["预置目录"] = str(ROOT.parent / "fixtures")


from fastapi.testclient import TestClient  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def 重来(client):
    r = client.post("/api/预置飞补场景")
    assert r.status_code == 200
    return client


def 飞补(场景):
    return next(
        f
        for f in 场景.get("/api/世代状态").json()["飞行"]
        if f["飞行号"] == "F-飞补"
    )


def test_seed预置飞补在飞与后续新钉(client):
    r = client.post("/api/预置飞补场景")
    assert r.status_code == 200
    状 = client.get("/api/世代状态").json()
    assert 状["世代"] == 3
    assert 状["见证有无"] == "有"
    assert 状["飞行占用"] == 1
    见号们 = 状["见证号"]
    assert all(x.startswith("水见-") for x in 见号们)
    f = 飞补(client)
    assert f["见证号"] == "水见-飞补"
    assert f["飞行代"] == 3
    assert f["所见确认序"] == 2
    assert f["新代旁注"] == 3


def test_升代只抬后续新钉(client):
    重来(client)
    r = client.post("/api/升代", json={}).json()
    assert r["前世代"] == 3 and r["新世代"] == 4
    状 = client.get("/api/世代状态").json()
    assert 状["世代"] == 4
    # 后续钉跟新代：新见证在册、世代 4
    后 = client.get("/api/列表/水位见证册").json()
    新见 = [x for x in 后 if x["见证号"].startswith("水见-后续-升4")]
    assert 新见 and 新见[0]["世代"] == 4 and 新见[0]["态"] == "在册"
    # 飞补那条仍停旧代
    f = 飞补(client)
    assert f["飞行代"] == 3 and f["停在旧代"] is True
    assert f["新代旁注"] == 4


def test_飞行补所见确认序不跟新代漂(client):
    重来(client)
    client.post("/api/升代", json={})
    r = client.post("/api/冲补飞行", json={})
    assert r.status_code == 200
    b = r.json()
    assert b["飞行代"] == 3
    assert b["所见确认序"] == 2
    assert b["停在旧代"] is True
    assert b["当前世代"] == 4
    assert b["水位已确认序"] == 5
    # 审计点出这条停在旧代
    审 = client.get("/api/水位审计").json()
    assert 审["停在旧代条数"] >= 1
    assert any(x["飞行号"] == "F-飞补" for x in 审["停在旧代"])


def test_抽掉见证后飞行补跟新代必须红(client):
    重来(client)
    client.post("/api/升代", json={})
    # 抽走见证：飞行号留着，见证号置空 → 不许按新代放行
    import sqlite3

    from app.db import 库路径

    con = sqlite3.connect(库路径)
    con.execute("UPDATE 飞行补册 SET 见证号='' WHERE 飞行号='F-飞补'")
    con.commit()
    con.close()
    r = client.post("/api/冲补飞行", json={})
    assert r.status_code == 400
    assert "飞行水位见证空" in r.text


def test_飞行补与新钉交错(client):
    重来(client)
    client.post("/api/钉确认水位", json={"到序": 5})
    r = client.post("/api/升代", json={})
    assert r.status_code == 200
    # 新钉落新代
    钉 = client.post("/api/钉确认水位", json={"到序": 5}).json()
    assert 钉["已确认序"] == 5
    # 冲飞行照旧认旧代见证
    r = client.post("/api/冲补飞行", json={}).json()
    assert r["飞行代"] == 3 and r["所见确认序"] == 2
    状 = client.get("/api/世代状态").json()
    assert 状["世代"] == 4


def test_邻环见证串拒(client):
    重来(client)
    状态0 = client.get("/api/世代状态", params={"环号": "环-甲二"}).json()
    assert 状态0["世代"] == 3
    # 用环-甲二 的票去冲环-节甲 的飞行补 → 拒
    r = client.post("/api/冲补飞行", json={"飞行号": "F-飞补", "环号": "环-甲二"})
    assert r.status_code == 400
    assert "邻环" in r.text
    # 升环-节甲，不得带动邻环世代
    client.post("/api/升代", json={"环号": "环-节甲"})
    assert client.get("/api/世代状态", params={"环号": "环-甲二"}).json()["世代"] == 3


def test_手改世代字串整拒(client):
    重来(client)
    r = client.post("/api/改世代字串", json={"值": "5"})
    assert r.status_code == 400
    assert "手改世代字串整拒" in r.text
    assert client.get("/api/世代状态").json()["世代"] == 3


def test_升代飞行同窗失败闭(client):
    重来(client)
    import sqlite3

    from app.db import 库路径

    con = sqlite3.connect(库路径)
    con.execute("UPDATE 补传轨 SET 态='开' WHERE 窗号='窗-飞补'")
    con.commit()
    con.close()
    r = client.post("/api/升代", json={})
    assert r.status_code == 400
    assert "升代飞行同窗" in r.text
    状 = client.get("/api/世代状态").json()
    assert 状["世代"] == 3
    assert 状["禁用因"] == "升代飞行同窗"
    assert 状["可升代"] is False


def test_升代瞬间飞行冲补抵达(client):
    重来(client)
    # 同窗开 → 升代失败闭；冲补照常收，飞行仍钉旧代见证
    import sqlite3

    from app.db import 库路径

    con = sqlite3.connect(库路径)
    con.execute("UPDATE 补传轨 SET 态='开' WHERE 窗号='窗-飞补'")
    con.commit()
    con.close()
    assert client.post("/api/升代", json={}).status_code == 400
    r = client.post("/api/冲补飞行", json={}).json()
    assert r["飞行代"] == 3 and r["所见确认序"] == 2
    assert r["当前世代"] == 3


def test_升代按钮禁用态跟见证有无解耦(client):
    重来(client)
    import sqlite3

    from app.db import 库路径

    con = sqlite3.connect(库路径)
    con.execute("DELETE FROM 水位见证册 WHERE 环号='环-甲二'")
    con.commit()
    con.close()
    状 = client.get("/api/世代状态", params={"环号": "环-甲二"}).json()
    assert 状["见证有无"] == "无"
    assert 状["可升代"] is True
    assert 状["禁用因"] == ""
    r = client.post("/api/升代", json={"环号": "环-甲二"})
    assert r.status_code == 200
    assert r.json()["新世代"] == 4
    # 环-节甲 有见证在飞，但同样可升
    甲 = client.get("/api/世代状态").json()
    assert 甲["见证有无"] == "有" and 甲["可升代"] is True


def test_见证半写回滚退回升代前水位(client):
    重来(client)
    r = client.post("/api/升代", json={"模拟中断": True})
    assert r.status_code == 400
    assert "模拟中断" in r.text
    状 = client.get("/api/世代状态").json()
    assert 状["半截"]
    assert 状["可升代"] is False
    # 半截态下冲飞行也拒
    assert client.post("/api/冲补飞行", json={}).status_code == 400
    回 = client.post("/api/恢复半截", json={}).json()
    assert 回["回滚数"] == 1
    状2 = client.get("/api/世代状态").json()
    assert 状2["世代"] == 3 and 状2["半截"] == ""
    # 半写见证已回滚，不在册
    见 = client.get("/api/列表/水位见证册").json()
    assert not [x for x in 见 if x["态"] == "半写"]
    assert [x for x in 见 if x["态"] == "回滚"]
    # 退回升代前水位：已确认序仍是 5，且可再升
    assert 状2["水位已确认序"] == 5
    assert client.post("/api/升代", json={}).status_code == 200
