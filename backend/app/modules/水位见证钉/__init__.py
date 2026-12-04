"""水位见证钉：飞行冲补的确认序钉在升代前见证；升代只抬后续钉。

单线权威：飞行补册只存见证号，世代与所见确认序一律从见证册读出；
不在飞行补册另存一份世代/确认序（并行双权威即错）。
"""
from __future__ import annotations

import uuid

from app.modules.边缓栈 import 边缓异常, 现在, 摘要

见证前缀 = "水见-"
飞行前缀 = "F-"
初始世代 = 3

新表 = ("世代册", "水位见证册", "飞行补册", "升代账")


def _环(c, 环号: str):
    环 = c.execute("SELECT * FROM 缓环仓 WHERE 环号=?", (环号,)).fetchone()
    if not 环:
        raise 边缓异常("缓环不存在")
    return 环


def _水位(c, 环号: str):
    水 = c.execute("SELECT * FROM 水位钉 WHERE 环号=?", (环号,)).fetchone()
    if not 水:
        raise 边缓异常("无水位钉")
    return 水


def _见证(c, 见证号: str):
    return c.execute("SELECT * FROM 水位见证册 WHERE 见证号=?", (见证号,)).fetchone()


def _飞行(c, 飞行号: str):
    return c.execute("SELECT * FROM 飞行补册 WHERE 飞行号=?", (飞行号,)).fetchone()


def 世代摘要(环号: str, 世代: int) -> str:
    return 摘要(f"{环号}:{世代}")


def 见证摘要(环号: str, 世代: int, 已确认序: int, 飞行号: str) -> str:
    """见证自封摘要：封住环号/世代/确认序/飞行号，被手改即对不上。"""
    return 摘要(f"见证|{环号}|{世代}|{已确认序}|{飞行号}")


def _验见证(w) -> None:
    if w["见证摘要"] != 见证摘要(w["环号"], w["世代"], w["已确认序"], w["飞行号"]):
        raise 边缓异常("飞行水位见证漂")


def _校验见证号(见证号: str) -> None:
    if not 见证号.startswith(见证前缀):
        raise 边缓异常("见证号无前缀")


def 初始化(c) -> None:
    c.executescript(
        """
CREATE TABLE IF NOT EXISTS 世代册 (
  环号 TEXT PRIMARY KEY,
  世代 INTEGER NOT NULL,
  摘要 TEXT NOT NULL,
  升时 TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS 水位见证册 (
  见证号 TEXT PRIMARY KEY,
  环号 TEXT NOT NULL,
  世代 INTEGER NOT NULL,
  已确认序 INTEGER NOT NULL,
  见证摘要 TEXT NOT NULL,
  飞行号 TEXT NOT NULL DEFAULT '',
  态 TEXT NOT NULL DEFAULT '在册',
  钉时 TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS 飞行补册 (
  飞行号 TEXT PRIMARY KEY,
  环号 TEXT NOT NULL,
  窗号 TEXT NOT NULL,
  起序 INTEGER NOT NULL,
  止序 INTEGER NOT NULL,
  见证号 TEXT NOT NULL DEFAULT '',
  态 TEXT NOT NULL DEFAULT '在飞',
  开时 TEXT NOT NULL,
  收时 TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS 升代账 (
  升号 TEXT PRIMARY KEY,
  环号 TEXT NOT NULL,
  前世代 INTEGER NOT NULL,
  前确认序 INTEGER NOT NULL,
  新世代 INTEGER NOT NULL,
  态 TEXT NOT NULL DEFAULT '半截',
  升时 TEXT NOT NULL
);
"""
    )
    # 水位钉.世代 仅作后续钉的展示缓存，权威在世代册。
    列 = {r[1] for r in c.execute("PRAGMA table_info(水位钉)").fetchall()}
    if "世代" not in 列:
        c.execute("ALTER TABLE 水位钉 ADD COLUMN 世代 INTEGER NOT NULL DEFAULT 0")
    c.commit()


def _世代(c, 环号: str) -> dict:
    行 = c.execute("SELECT * FROM 世代册 WHERE 环号=?", (环号,)).fetchone()
    if 行:
        return dict(行)
    水 = _水位(c, 环号)
    世代 = 水["世代"] if 水["世代"] else 初始世代
    if not 世代:
        世代 = 初始世代
    ts = 现在()
    c.execute(
        "INSERT INTO 世代册(环号,世代,摘要,升时) VALUES(?,?,?,?)",
        (环号, 世代, 世代摘要(环号, 世代), ts),
    )
    c.execute("UPDATE 水位钉 SET 世代=? WHERE 环号=?", (世代, 环号))
    return {"环号": 环号, "世代": 世代, "摘要": 世代摘要(环号, 世代), "升时": ts}


def _写世代(c, 环号: str, 世代: int) -> None:
    ts = 现在()
    c.execute(
        "INSERT INTO 世代册(环号,世代,摘要,升时) VALUES(?,?,?,?) "
        "ON CONFLICT(环号) DO UPDATE SET 世代=excluded.世代, "
        "摘要=excluded.摘要, 升时=excluded.升时",
        (环号, 世代, 世代摘要(环号, 世代), ts),
    )
    c.execute("UPDATE 水位钉 SET 世代=?, 钉时=? WHERE 环号=?", (世代, ts, 环号))


def 清场(c) -> None:
    """清空世代账册；已有环的后续钉退回初始世代。"""
    for t in ("飞行补册", "水位见证册", "升代账", "世代册"):
        c.execute(f"DELETE FROM {t}")
    ts = 现在()
    环们 = c.execute("SELECT 环号 FROM 缓环仓").fetchall()
    for r in 环们:
        环号 = r["环号"]
        c.execute(
            "UPDATE 水位钉 SET 世代=?, 钉时=? WHERE 环号=?",
            (初始世代, ts, 环号),
        )
        c.execute(
            "INSERT INTO 世代册(环号,世代,摘要,升时) VALUES(?,?,?,?)",
            (环号, 初始世代, 世代摘要(环号, 初始世代), ts),
        )
    c.commit()


def 补齐(c) -> None:
    """已有库启动补齐：每个环都要有世代册行。"""
    for r in c.execute("SELECT 环号 FROM 缓环仓").fetchall():
        环号 = r["环号"]
        if not c.execute("SELECT 1 FROM 世代册 WHERE 环号=?", (环号,)).fetchone():
            水 = c.execute("SELECT * FROM 水位钉 WHERE 环号=?", (环号,)).fetchone()
            世代 = (水["世代"] if 水 is not None and 水["世代"] else 初始世代)
            _写世代(c, 环号, 世代)
    c.commit()


def _建邻环(c) -> None:
    """邻环：同节点另一环，用于世代票禁串对拍。"""
    甲 = c.execute("SELECT * FROM 缓环仓 WHERE 环号='环-节甲'").fetchone()
    if not 甲:
        return
    环号 = "环-甲二"
    ts = 现在()
    if not c.execute("SELECT 1 FROM 缓环仓 WHERE 环号=?", (环号,)).fetchone():
        c.execute(
            "INSERT INTO 缓环仓(环号,节点号,容量,已用,头序,尾序,建时) VALUES(?,?,?,?,?,?,?)",
            (环号, 甲["节点号"], 甲["容量"], 0, 0, 0, ts),
        )
    if not c.execute("SELECT 1 FROM 水位钉 WHERE 环号=?", (环号,)).fetchone():
        c.execute(
            "INSERT INTO 水位钉(环号,已确认序,悬空序,钉时,世代) VALUES(?,?,?,?,?)",
            (环号, 0, 0, ts, 初始世代),
        )
    else:
        c.execute("UPDATE 水位钉 SET 世代=? WHERE 环号=?", (初始世代, 环号))


def 预置场景(c) -> dict:
    """seed：F-飞补在飞（钉旧代见证），另备一笔后续新钉；升代只抬后续。"""
    from app.modules import 边缓栈

    边缓栈.清场归零(c)
    清场(c)
    _建邻环(c)
    ts = 现在()
    环号 = "环-节甲"
    环 = _环(c, 环号)
    尾序 = 5
    for 序 in range(3, 尾序 + 1):
        c.execute(
            "INSERT INTO 入帧簿(帧号,节点号,环号,序,载荷摘要,态,入时) VALUES(?,?,?,?,?,?,?)",
            (f"帧-飞补{序}", 环["节点号"], 环号, 序, 摘要(f"{环号}:{序}"), "在环", ts),
        )
    c.execute("UPDATE 缓环仓 SET 已用=3, 头序=0, 尾序=? WHERE 环号=?", (尾序, 环号))
    # 后续新钉：已确认 5，世代 3
    c.execute(
        "UPDATE 水位钉 SET 已确认序=5, 悬空序=?, 世代=?, 钉时=? WHERE 环号=?",
        (尾序, 初始世代, ts, 环号),
    )
    c.execute(
        "INSERT INTO 水位见证册(见证号,环号,世代,已确认序,见证摘要,飞行号,态,钉时) "
        "VALUES(?,?,?,?,?,?,?,?)",
        (见证前缀 + "后续", 环号, 初始世代, 5, 见证摘要(环号, 初始世代, 5, ""), "", "在册", ts),
    )
    # 已收窗：飞行仍在飞，但窗已收，升代可过（同窗开才失败闭）
    c.execute(
        "INSERT INTO 补传轨(窗号,环号,起序,止序,态,开时) VALUES(?,?,?,?,?,?)",
        ("窗-飞补", 环号, 3, 尾序, "收", ts),
    )
    # F-飞补：升代前见证钉死 世代3 / 所见确认序2
    c.execute(
        "INSERT INTO 水位见证册(见证号,环号,世代,已确认序,见证摘要,飞行号,态,钉时) "
        "VALUES(?,?,?,?,?,?,?,?)",
        (
            见证前缀 + "飞补",
            环号,
            初始世代,
            2,
            见证摘要(环号, 初始世代, 2, 飞行前缀 + "飞补"),
            飞行前缀 + "飞补",
            "在册",
            ts,
        ),
    )
    c.execute(
        "INSERT INTO 飞行补册(飞行号,环号,窗号,起序,止序,见证号,态,开时,收时) "
        "VALUES(?,?,?,?,?,?,?,?,?)",
        (
            飞行前缀 + "飞补",
            环号,
            "窗-飞补",
            3,
            尾序,
            见证前缀 + "飞补",
            "在飞",
            ts,
            "",
        ),
    )
    c.commit()
    return {"场景": "F-飞补在飞", "环号": 环号, "世代状态": 世代状态(c, 环号)}


def _半截待回(c, 环号: str) -> str:
    行 = c.execute(
        "SELECT 升号 FROM 升代账 WHERE 环号=? AND 态='半截' ORDER BY 升时 DESC LIMIT 1",
        (环号,),
    ).fetchone()
    return 行["升号"] if 行 else ""


def _同窗冲突(c, 环号: str) -> str:
    """升代与仍在开窗的飞行冲补同窗 → 失败闭。"""
    行 = c.execute(
        "SELECT f.飞行号 FROM 飞行补册 f JOIN 补传轨 w ON f.窗号=w.窗号 "
        "WHERE f.环号=? AND f.态='在飞' AND w.态='开' LIMIT 1",
        (环号,),
    ).fetchone()
    return 行["飞行号"] if 行 else ""


def _飞行视图(c, 环号: str, 当前世代: int) -> list[dict]:
    行们 = c.execute("SELECT * FROM 飞行补册 WHERE 环号=?", (环号,)).fetchall()
    出 = []
    for f in 行们:
        w = _见证(c, f["见证号"]) if f["见证号"] else None
        完整 = bool(
            w
            and w["见证摘要"]
            == 见证摘要(w["环号"], w["世代"], w["已确认序"], w["飞行号"])
        )
        出.append(
            {
                "飞行号": f["飞行号"],
                "环号": f["环号"],
                "窗号": f["窗号"],
                "起序": f["起序"],
                "止序": f["止序"],
                "见证号": f["见证号"],
                "飞行代": w["世代"] if w else None,
                "所见确认序": w["已确认序"] if w else None,
                "见证完整": 完整,
                "新代旁注": 当前世代,
                "停在旧代": bool(w and w["世代"] < 当前世代),
                "态": f["态"],
            }
        )
    return 出


def 世代状态(c, 环号: str = "环-节甲") -> dict:
    环 = _环(c, 环号)
    世 = _世代(c, 环号)
    水 = _水位(c, 环号)
    见证 = c.execute(
        "SELECT 见证号,世代,已确认序,态 FROM 水位见证册 WHERE 环号=? ORDER BY 钉时",
        (环号,),
    ).fetchall()
    飞行 = _飞行视图(c, 环号, 世["世代"])
    半截 = _半截待回(c, 环号)
    同窗 = _同窗冲突(c, 环号)
    # 解耦：禁用态只看半截/同窗，不看在飞见证有无。
    if 半截:
        禁用因 = "升代半截待回"
    elif 同窗:
        禁用因 = "升代飞行同窗"
    else:
        禁用因 = ""
    return {
        "环号": 环号,
        "世代": 世["世代"],
        "世代摘要": 世["摘要"],
        "水位已确认序": 水["已确认序"],
        "水位悬空序": 水["悬空序"],
        "见证有无": "有" if 见证 else "无",
        "见证条数": len(见证),
        "见证号": [r["见证号"] for r in 见证],
        "飞行占用": sum(1 for f in 飞行 if f["态"] == "在飞"),
        "飞行": 飞行,
        "可升代": not 半截 and not 同窗,
        "禁用因": 禁用因,
        "半截": 半截,
        "同窗冲突": 同窗,
        "容量": 环["容量"],
    }


def 升代(c, 环号: str = "环-节甲", 模拟中断: bool = False) -> dict:
    """世代 +1：只抬没在飞的后续钉；在飞那笔钉死旧代见证，不动。"""
    _环(c, 环号)
    世 = _世代(c, 环号)
    半截 = _半截待回(c, 环号)
    if 半截:
        raise 边缓异常("升代半截待回")
    同窗 = _同窗冲突(c, 环号)
    if 同窗:
        raise 边缓异常("升代飞行同窗")
    水 = _水位(c, 环号)
    缓存世代 = 水["世代"] if 水["世代"] else 世["世代"]
    if 缓存世代 != 世["世代"]:
        raise 边缓异常("世代册水位不一致")
    前世代 = 世["世代"]
    前序 = 水["已确认序"]
    新世代 = 前世代 + 1
    升号 = "升-" + uuid.uuid4().hex[:8]
    见号 = f"{见证前缀}后续-升{新世代}-{升号[-4:]}"
    _校验见证号(见号)
    ts = 现在()
    c.execute(
        "INSERT INTO 升代账(升号,环号,前世代,前确认序,新世代,态,升时) "
        "VALUES(?,?,?,?,?,?,?)",
        (升号, 环号, 前世代, 前序, 新世代, "半截", ts),
    )
    # 先写见证（半写），同事务后半段收口；中断则留下可回滚半截态。
    c.execute(
        "INSERT INTO 水位见证册(见证号,环号,世代,已确认序,见证摘要,飞行号,态,钉时) "
        "VALUES(?,?,?,?,?,?,?,?)",
        (
            见号,
            环号,
            新世代,
            前序,
            见证摘要(环号, 新世代, 前序, ""),
            "",
            "半写",
            ts,
        ),
    )
    _写世代(c, 环号, 新世代)
    if 模拟中断:
        c.commit()
        raise 边缓异常("模拟中断:见证半写")
    c.execute("UPDATE 水位见证册 SET 态='在册' WHERE 见证号=?", (见号,))
    c.execute("UPDATE 升代账 SET 态='完成' WHERE 升号=?", (升号,))
    c.commit()
    return {
        "升号": 升号,
        "环号": 环号,
        "前世代": 前世代,
        "新世代": 新世代,
        "后续见证号": 见号,
        "水位已确认序": 前序,
        "仍停旧代": [f for f in _飞行视图(c, 环号, 新世代) if f["停在旧代"]],
        "世代状态": 世代状态(c, 环号),
    }


def 恢复半截(c, 环号: str = "") -> dict:
    """见证写到一半拉起：退回升代前水位，半写见证置回滚。"""
    条件 = "WHERE 态='半截'" if not 环号 else "WHERE 态='半截' AND 环号=?"
    参数 = () if not 环号 else (环号,)
    半 = c.execute(f"SELECT * FROM 升代账 {条件}", 参数).fetchall()
    回 = []
    ts = 现在()
    for r in 半:
        c.execute(
            "UPDATE 水位钉 SET 世代=?, 已确认序=?, 钉时=? WHERE 环号=?",
            (r["前世代"], r["前确认序"], ts, r["环号"]),
        )
        c.execute(
            "UPDATE 世代册 SET 世代=?, 摘要=?, 升时=? WHERE 环号=?",
            (r["前世代"], 世代摘要(r["环号"], r["前世代"]), ts, r["环号"]),
        )
        c.execute(
            "UPDATE 水位见证册 SET 态='回滚' WHERE 环号=? AND 态='半写'",
            (r["环号"],),
        )
        c.execute("UPDATE 升代账 SET 态='回滚' WHERE 升号=?", (r["升号"],))
        回.append({"升号": r["升号"], "环号": r["环号"], "退回到": r["前世代"]})
    c.commit()
    return {"回滚数": len(回), "回滚": 回}


def 改世代字串(c, 环号: str = "环-节甲", 值: str = "") -> dict:
    """手改世代字串整拒：世代只能经升代原子推进。"""
    raise 边缓异常("手改世代字串整拒")


def 钉飞行(c, 环号: str = "环-节甲", 窗号: str = "") -> dict:
    _环(c, 环号)
    if _半截待回(c, 环号):
        raise 边缓异常("升代半截待回")
    水 = _水位(c, 环号)
    世 = _世代(c, 环号)
    在飞 = c.execute(
        "SELECT 飞行号 FROM 飞行补册 WHERE 环号=? AND 态='在飞'", (环号,)
    ).fetchone()
    if 在飞:
        raise 边缓异常("已有在飞")
    if not 窗号:
        窗 = c.execute(
            "SELECT * FROM 补传轨 WHERE 环号=? ORDER BY 开时 DESC LIMIT 1", (环号,)
        ).fetchone()
    else:
        窗 = c.execute("SELECT * FROM 补传轨 WHERE 窗号=?", (窗号,)).fetchone()
    if not 窗:
        raise 边缓异常("无补传窗")
    if 窗["环号"] != 环号:
        raise 边缓异常("邻环世代票串")
    号 = 飞行前缀 + uuid.uuid4().hex[:8]
    见号 = 见证前缀 + uuid.uuid4().hex[:8]
    _校验见证号(见号)
    ts = 现在()
    c.execute(
        "INSERT INTO 水位见证册(见证号,环号,世代,已确认序,见证摘要,飞行号,态,钉时) "
        "VALUES(?,?,?,?,?,?,?,?)",
        (
            见号,
            环号,
            世["世代"],
            水["已确认序"],
            见证摘要(环号, 世["世代"], 水["已确认序"], 号),
            号,
            "在册",
            ts,
        ),
    )
    c.execute(
        "INSERT INTO 飞行补册(飞行号,环号,窗号,起序,止序,见证号,态,开时,收时) "
        "VALUES(?,?,?,?,?,?,?,?,?)",
        (号, 环号, 窗["窗号"], 窗["起序"], 窗["止序"], 见号, "在飞", ts, ""),
    )
    c.commit()
    return {"飞行号": 号, "见证号": 见号, "飞行代": 世["世代"], "所见确认序": 水["已确认序"]}


def 冲补飞行(c, 飞行号: str = "F-飞补", 环号: str = "") -> dict:
    """收口飞行补：确认序与世代只认见证册，不跟当前新代漂。"""
    f = _飞行(c, 飞行号)
    if not f:
        raise 边缓异常("无飞行记录")
    if 环号 and f["环号"] != 环号:
        raise 边缓异常("邻环世代票串")
    if _半截待回(c, f["环号"]):
        raise 边缓异常("升代半截待回")
    if f["态"] != "在飞":
        raise 边缓异常("飞行已收")
    见号 = f["见证号"]
    if not 见号:
        raise 边缓异常("飞行水位见证空")
    w = _见证(c, 见号)
    if not w:
        raise 边缓异常("飞行水位见证空")
    _验见证(w)
    if w["环号"] != f["环号"]:
        raise 边缓异常("邻环世代票串")
    if w["态"] == "半写":
        raise 边缓异常("飞行水位见证半写")
    if w["态"] not in ("在册", "已钉"):
        raise 边缓异常("飞行水位见证空")
    当前世代 = _世代(c, f["环号"])["世代"]
    窗 = c.execute("SELECT * FROM 补传轨 WHERE 窗号=?", (f["窗号"],)).fetchone()
    if not 窗:
        raise 边缓异常("无补传窗")
    帧们 = c.execute(
        "SELECT * FROM 入帧簿 WHERE 环号=? AND 态='在环' AND 序>=? AND 序<=? ORDER BY 序",
        (f["环号"], f["起序"], f["止序"]),
    ).fetchall()
    ts = 现在()
    落 = []
    for 帧 in 帧们:
        已 = c.execute("SELECT 1 FROM 云落册 WHERE 帧号=?", (帧["帧号"],)).fetchone()
        if 已:
            continue
        落号 = "落-" + uuid.uuid4().hex[:8]
        c.execute(
            "INSERT INTO 云落册(落号,帧号,环号,序,云摘要,落时) VALUES(?,?,?,?,?,?)",
            (落号, 帧["帧号"], 帧["环号"], 帧["序"], 帧["载荷摘要"], ts),
        )
        c.execute("UPDATE 入帧簿 SET 态='已落' WHERE 帧号=?", (帧["帧号"],))
        落.append(落号)
    if 落:
        已用 = c.execute(
            "SELECT COUNT(*) FROM 入帧簿 WHERE 环号=? AND 态='在环'", (f["环号"],)
        ).fetchone()[0]
        c.execute("UPDATE 缓环仓 SET 已用=? WHERE 环号=?", (已用, f["环号"]))
    c.execute("UPDATE 补传轨 SET 态='收' WHERE 窗号=?", (f["窗号"],))
    c.execute("UPDATE 飞行补册 SET 态='已收', 收时=? WHERE 飞行号=?", (ts, f["飞行号"]))
    c.execute("UPDATE 水位见证册 SET 态='已钉' WHERE 见证号=?", (见号,))
    c.commit()
    return {
        "飞行号": f["飞行号"],
        "落数": len(落),
        "飞行代": w["世代"],
        "所见确认序": w["已确认序"],
        "当前世代": 当前世代,
        "停在旧代": w["世代"] < 当前世代,
        "见证号": 见号,
        "水位已确认序": c.execute(
            "SELECT 已确认序 FROM 水位钉 WHERE 环号=?", (f["环号"],)
        ).fetchone()[0],
    }


def 缓核对接(c, 环号: str = "环-节甲") -> dict:
    from app.modules import 边缓栈

    结 = 边缓栈.缓核对(c, 环号)
    状 = 世代状态(c, 环号)
    结.update(
        {
            "环号": 环号,
            "见证有无": 状["见证有无"],
            "见证号": 状["见证号"],
            "世代": 状["世代"],
            "世代摘要": 状["世代摘要"],
            "飞行占用": 状["飞行占用"],
            "停在旧代": [f for f in 状["飞行"] if f["停在旧代"]],
        }
    )
    return 结


def 审计(c, 环号: str = "") -> dict:
    """审计：点出哪条冲补停在旧代。"""
    停 = []
    异常 = []
    环们 = (
        [环号]
        if 环号
        else [r["环号"] for r in c.execute("SELECT 环号 FROM 缓环仓").fetchall()]
    )
    for 号 in 环们:
        try:
            世 = _世代(c, 号)
        except 边缓异常:
            continue
        for f in _飞行视图(c, 号, 世["世代"]):
            if f["飞行代"] is None:
                异常.append({**f, "判定": "飞行水位见证空"})
            elif not f["见证完整"]:
                异常.append({**f, "判定": "飞行水位见证漂"})
            elif f["停在旧代"]:
                停.append({**f, "判定": "停在旧代"})
    升账 = c.execute(
        "SELECT * FROM 升代账 ORDER BY 升时 DESC LIMIT 20"
    ).fetchall()
    return {
        "停在旧代条数": len(停),
        "停在旧代": 停,
        "异常条数": len(异常),
        "异常": 异常,
        "升代账": [dict(r) for r in 升账],
    }


def 列表(c, 表: str) -> list[dict]:
    if 表 not in 新表:
        raise 边缓异常("未知表")
    rows = c.execute(f"SELECT * FROM {表}").fetchall()
    return [dict(r) for r in rows]
