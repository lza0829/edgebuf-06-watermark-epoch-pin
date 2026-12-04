"""料袋 wm_epoch_frozen / wm_epoch_drift：分袋对拍。

冻袋=飞行水位见证钉在见证册（对）；漂袋=跟新代漂（错）。
两袋各自独立，只许实库合冻袋，合漂袋即红。
"""
from __future__ import annotations

import json

from app.db import 预置目录
from app.modules.边缓栈 import 现在

冻袋 = 预置目录 / "wm_epoch_frozen"
漂袋 = 预置目录 / "wm_epoch_drift"


def _造(方向: str, **额) -> dict:
    return {
        "版本": 1,
        "袋": {"frozen": "wm_epoch_frozen", "drift": "wm_epoch_drift"}[方向],
        "方向": 方向,
        "约定": {
            "见证前缀": "水见-",
            "飞行前缀": "F-",
            "初始世代": 3,
            "权威": "见证册",
        },
        "场景": "F-飞补在飞 + 后续新钉；升代只抬后续",
        "造时": 现在(),
        **额,
    }


def 写袋() -> dict:
    """两袋已随仓提交；缺失才补写。fixtures 在容器里只读挂载，写失败不致命。"""
    缺 = [d for d in (冻袋, 漂袋) if not (d / "袋.json").exists()]
    if not 缺:
        return {"冻袋": str(冻袋 / "袋.json"), "漂袋": str(漂袋 / "袋.json")}
    冻 = _造(
        "frozen",
        环号="环-节甲",
        世代前=3,
        世代后=4,
        飞行号="F-飞补",
        见证号="水见-飞补",
        所见确认序=2,
        钉点="见证册",
        预期={"飞行代": 3, "停在旧代": True, "所见确认序": 2, "水位已确认序": 5},
    )
    漂 = _造(
        "drift",
        环号="环-节甲",
        世代前=3,
        世代后=4,
        飞行号="F-飞补",
        见证号="水见-飞补",
        所见确认序=5,
        钉点="冻结代",
        预期={"飞行代": 4, "停在旧代": False, "所见确认序": 5, "水位已确认序": 5},
    )
    for d, 袋 in ((冻袋, 冻), (漂袋, 漂)):
        try:
            d.mkdir(parents=True, exist_ok=True)
            (d / "袋.json").write_text(
                json.dumps(袋, ensure_ascii=False, indent=2), encoding="utf-8"
            )
        except OSError:
            pass
    return {"冻袋": str(冻袋 / "袋.json"), "漂袋": str(漂袋 / "袋.json")}


def _读(d) -> dict:
    return json.loads((d / "袋.json").read_text(encoding="utf-8"))


def 对拍(c, 环号: str = "环-节甲") -> dict:
    """实库飞行见证 vs 两袋预期：只许合冻袋。"""
    from app.modules.水位见证钉 import _见证

    现 = []
    for f in c.execute("SELECT * FROM 飞行补册 WHERE 环号=?", (环号,)).fetchall():
        w = _见证(c, f["见证号"]) if f["见证号"] else None
        现.append(
            {
                "飞行号": f["飞行号"],
                "见证号": f["见证号"],
                "飞行代": w["世代"] if w else None,
                "所见确认序": w["已确认序"] if w else None,
                "态": f["态"],
            }
        )

    def 合(袋: dict) -> bool:
        预 = 袋["预期"]
        条 = [r for r in 现 if r["飞行号"] == 袋["飞行号"]]
        if not 条:
            return False
        for r in 条:
            if r["飞行代"] != 预["飞行代"] or r["所见确认序"] != 预["所见确认序"]:
                return False
        return 条[0]["态"] in ("在飞", "已收")

    合冻 = 合(_读(冻袋))
    合漂 = 合(_读(漂袋))
    if 合冻 and not 合漂:
        位 = "冻"
    elif 合漂 and not 合冻:
        位 = "漂"
    else:
        位 = "歧"
    return {"环号": 环号, "现": 现, "合冻袋": 合冻, "合漂袋": 合漂, "对拍位": 位}
