#!/usr/bin/env python3
"""改代飞补对撞：升代与飞行冲补在同一时刻互撞，逐条打印判定。

用法：
    python3 scripts/改代飞补对撞.py [数据目录]

独立起一个测试库（不碰线上库），顺序跑五种对撞：
  1. 正常升代：飞行补钉旧代见证，后续钉跟新代
  2. 升代瞬间飞行冲补抵达（同窗开）：升代失败闭，冲补仍钉旧代
  3. 见证半写回滚：中断后水位退回升代前，回滚后仍可升
  4. 邻环见证串：环-甲二 的票冲环-节甲 的飞补 → 拒；升甲不带动邻环
  5. 飞行补与新钉交错：新钉落新代，飞补仍读旧见证
退出码 0=全部合预期，1=有对撞判红。
"""
from __future__ import annotations

import os
import sqlite3
import sys
from pathlib import Path

根 = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(根 / "backend"))

数据目录 = sys.argv[1] if len(sys.argv) > 1 else "/tmp/边缓对撞"
os.environ["数据目录"] = 数据目录
os.environ["预置目录"] = str(根 / "fixtures")

from fastapi.testclient import TestClient  # noqa: E402
from app.db import 库路径  # noqa: E402
from app.main import app  # noqa: E402

结果: list[tuple[str, bool, str]] = []


def 判(名: str, 通过: bool, 说明: str) -> None:
    结果.append((名, 通过, 说明))
    print(f"[{'合' if 通过 else '红'}] {名} — {说明}")


def 改(sql: str, *参数) -> None:
    con = sqlite3.connect(库路径)
    con.execute(sql, 参数)
    con.commit()
    con.close()


def 飞补(c: TestClient) -> dict:
    return next(
        f for f in c.get("/api/世代状态").json()["飞行"] if f["飞行号"] == "F-飞补"
    )


def 重来(c: TestClient) -> None:
    assert c.post("/api/预置飞补场景").status_code == 200


def main() -> int:
    with TestClient(app) as c:
        # 1. 正常升代
        重来(c)
        r = c.post("/api/升代", json={}).json()
        状 = c.get("/api/世代状态").json()
        f = 飞补(c)
        判(
            "正常升代",
            r["前世代"] == 3
            and r["新世代"] == 4
            and 状["世代"] == 4
            and f["飞行代"] == 3
            and f["所见确认序"] == 2
            and f["停在旧代"],
            f"世代 3→4，飞行代仍 {f['飞行代']}、所见确认序 {f['所见确认序']}",
        )

        # 2. 升代瞬间飞行冲补抵达（同窗开）
        重来(c)
        改("UPDATE 补传轨 SET 态='开' WHERE 窗号='窗-飞补'")
        r = c.post("/api/升代", json={})
        冲 = c.post("/api/冲补飞行", json={}).json()
        判(
            "升代瞬间飞行冲补抵达",
            r.status_code == 400
            and "同窗" in r.text
            and 冲["飞行代"] == 3
            and 冲["所见确认序"] == 2
            and 冲["当前世代"] == 3,
            f"升代失败闭；冲补钉 {冲['飞行代']}/{冲['所见确认序']}",
        )

        # 3. 见证半写回滚
        重来(c)
        r = c.post("/api/升代", json={"模拟中断": True})
        状 = c.get("/api/世代状态").json()
        回 = c.post("/api/恢复半截", json={}).json()
        状2 = c.get("/api/世代状态").json()
        判(
            "见证半写回滚",
            r.status_code == 400
            and bool(状["半截"])
            and 回["回滚数"] == 1
            and 状2["世代"] == 3
            and 状2["水位已确认序"] == 5,
            f"中断后半截={状['半截']}，回滚后退回世代 {状2['世代']}、确认序 {状2['水位已确认序']}",
        )

        # 4. 邻环见证串
        重来(c)
        r = c.post("/api/冲补飞行", json={"飞行号": "F-飞补", "环号": "环-甲二"})
        c.post("/api/升代", json={"环号": "环-节甲"})
        邻 = c.get("/api/世代状态", params={"环号": "环-甲二"}).json()
        判(
            "邻环见证串",
            r.status_code == 400
            and "邻环" in r.text
            and 邻["世代"] == 3,
            f"串票拒绝；邻环世代仍 {邻['世代']}",
        )

        # 5. 飞行补与新钉交错
        重来(c)
        c.post("/api/升代", json={})
        c.post("/api/钉确认水位", json={"到序": 5})
        冲 = c.post("/api/冲补飞行", json={}).json()
        状 = c.get("/api/世代状态").json()
        判(
            "飞行补与新钉交错",
            冲["飞行代"] == 3
            and 冲["所见确认序"] == 2
            and 冲["当前世代"] == 4
            and 状["世代"] == 4,
            f"新钉世代 {状['世代']}；飞补仍读旧见证 {冲['飞行代']}/{冲['所见确认序']}",
        )

        # 附加：抽见证后必须红
        重来(c)
        c.post("/api/升代", json={})
        改("UPDATE 飞行补册 SET 见证号='' WHERE 飞行号='F-飞补'")
        r = c.post("/api/冲补飞行", json={})
        判(
            "抽见证后跟新代必须红",
            r.status_code == 400 and "飞行水位见证空" in r.text,
            f"HTTP {r.status_code} {r.text[:40]}",
        )

        审 = c.get("/api/水位审计").json()
        print(f"\n审计：停在旧代 {审['停在旧代条数']} 条，异常 {审['异常条数']} 条")

    红 = [x for x in 结果 if not x[1]]
    print(f"\n合计 {len(结果)} 项，红 {len(红)} 项")
    return 0 if not 红 else 1


if __name__ == "__main__":
    raise SystemExit(main())
