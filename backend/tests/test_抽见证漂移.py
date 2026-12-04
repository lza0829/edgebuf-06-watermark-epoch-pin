"""抽见证漂移：见证抽走 / 见证漂代 / 并行双权威 / 料袋分袋对拍。

核心红线：抽掉见证后再让飞行补跟新代，必须红。
"""
from pathlib import Path
import os
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ["数据目录"] = str(ROOT / "data-test-drift")
os.environ["预置目录"] = str(ROOT.parent / "fixtures")


from fastapi.testclient import TestClient  # noqa: E402
from app.main import app  # noqa: E402

from app.db import 库路径  # noqa: E402


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def 重来(client):
    r = client.post("/api/预置飞补场景")
    assert r.status_code == 200
    return client


def _改(sql: str, *参数):
    import sqlite3

    con = sqlite3.connect(库路径)
    con.execute(sql, 参数)
    con.commit()
    con.close()


def test_见证抽走后按新代放行必须红(client):
    重来(client)
    client.post("/api/升代", json={})
    # 只抽见证内容，飞行补仍写新代所见 → 若实现按飞行补自存世代放行就会“绿”
    _改("DELETE FROM 水位见证册 WHERE 见证号='水见-飞补'")
    _改("UPDATE 飞行补册 SET 见证号='' WHERE 飞行号='F-飞补'")
    r = client.post("/api/冲补飞行", json={})
    assert r.status_code == 400, r.text
    assert r.json()["detail"] == "飞行水位见证空"


def test_见证号指向空见证必须红(client):
    重来(client)
    client.post("/api/升代", json={})
    _改("UPDATE 飞行补册 SET 见证号='水见-不存在' WHERE 飞行号='F-飞补'")
    r = client.post("/api/冲补飞行", json={})
    assert r.status_code == 400
    assert "飞行水位见证空" in r.text


def test_见证漂到新代必须红(client):
    重来(client)
    client.post("/api/升代", json={})
    # 把旧代见证直接刷成新代（模拟“缓情屏确认列偶发被刷成新代”）
    _改("UPDATE 水位见证册 SET 世代=4, 已确认序=5 WHERE 见证号='水见-飞补'")
    r = client.post("/api/冲补飞行", json={})
    assert r.status_code == 400
    # 见证被手改后自封摘要对不上 → 拒在见证漂，不得把所见确认序跟到 5
    assert "见证漂" in r.text
    见 = client.get("/api/列表/水位见证册").json()
    飞 = next(x for x in 见 if x["见证号"] == "水见-飞补")
    assert 飞["世代"] == 4
    # 审计点出见证空/异常
    审 = client.get("/api/水位审计").json()
    assert 审["异常条数"] >= 1 or 审["停在旧代条数"] >= 1


def test_并行双权威即错(client):
    """飞行补册自带世代/确认序列会形成第二权威；本实现只许见证册一条线。"""
    import sqlite3

    con = sqlite3.connect(库路径)
    列 = {r[1] for r in con.execute("PRAGMA table_info(飞行补册)").fetchall()}
    con.close()
    assert "飞行世代" not in 列
    assert "所见确认序" not in 列
    assert "见证号" in 列


def test_料袋分袋对拍(client):
    重来(client)
    对 = client.get("/api/料袋对拍").json()
    # 升代前：飞行见证 3/2，冻袋与漂袋结构不同但预期值需在升代后才分得开
    assert 对["合冻袋"] is True
    assert 对["合漂袋"] is False  # 漂袋预期飞行代 4，此刻仍 3 → 不合
    assert 对["对拍位"] == "冻"
    client.post("/api/升代", json={})
    对2 = client.get("/api/料袋对拍").json()
    assert 对2["对拍位"] == "冻"
    assert 对2["合冻袋"] is True
    assert 对2["合漂袋"] is False
    assert 对2["现"][0]["飞行代"] == 3
    assert 对2["现"][0]["所见确认序"] == 2


def test_料袋目录分袋存在(client):
    from app.db import 预置目录

    冻 = 预置目录 / "wm_epoch_frozen" / "袋.json"
    漂 = 预置目录 / "wm_epoch_drift" / "袋.json"
    assert 冻.exists() and 漂.exists()
    import json

    冻袋 = json.loads(冻.read_text(encoding="utf-8"))
    漂袋 = json.loads(漂.read_text(encoding="utf-8"))
    assert 冻袋["钉点"] == "见证册"
    assert 漂袋["钉点"] == "冻结代"
    assert 冻袋["预期"]["飞行代"] == 3
    assert 漂袋["预期"]["飞行代"] == 4


def test_页上时钟禁止冒充世代(client):
    """页面只读：世代只来自世代册，不接受客户端时钟/字串。"""
    重来(client)
    r = client.post("/api/改世代字串", json={"值": "2026-12-04T00:00:00Z"})
    assert r.status_code == 400
    assert "手改世代字串整拒" in r.text
    r2 = client.get("/api/世代状态").json()
    assert isinstance(r2["世代"], int)
    assert r2["世代"] == 3
    # 世代摘要必须由环号+世代派生，不可当时间戳
    from app.modules.水位见证钉 import 世代摘要

    assert r2["世代摘要"] == 世代摘要("环-节甲", 3)
