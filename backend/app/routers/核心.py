from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.db import 连接
from app.modules import 边缓栈, 水位见证钉
from app.modules.水位见证钉 import 料袋

api = APIRouter()


class 灌入体(BaseModel):
    条数: int = Field(default=3, ge=1, le=16)
    环号: str = "环-节甲"


class 水位体(BaseModel):
    环号: str = "环-节甲"
    到序: int | None = None


class 溢策体(BaseModel):
    策略: str
    环号: str = "环-节甲"


class 窗体(BaseModel):
    环号: str = "环-节甲"
    窗号: str = ""


def _run(fn, *a, **k):
    c = 连接()
    try:
        return fn(c, *a, **k)
    except 边缓栈.边缓异常 as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    finally:
        c.close()


@api.get("/api/情览")
def 情览():
    return _run(边缓栈.情览)


@api.post("/api/清场归零")
def 清场归零():
    return _run(边缓栈.清场归零)


@api.post("/api/灌一撮帧")
def 灌一撮帧(body: 灌入体):
    return _run(边缓栈.灌一撮帧, body.条数, body.环号)


@api.post("/api/钉确认水位")
def 钉确认水位(body: 水位体):
    return _run(边缓栈.钉确认水位, body.环号, body.到序)


@api.post("/api/改溢策")
def 改溢策(body: 溢策体):
    return _run(边缓栈.改溢策, body.策略, body.环号)


@api.post("/api/压满溢弃")
def 压满溢弃(body: 窗体):
    return _run(边缓栈.压满溢弃, body.环号)


@api.post("/api/开补传窗")
def 开补传窗(body: 窗体):
    return _run(边缓栈.开补传窗, body.环号)


@api.post("/api/冲补一截")
def 冲补一截(body: 窗体):
    return _run(边缓栈.冲补一截, body.窗号, body.环号)


@api.post("/api/半截清缓")
def 半截清缓(body: 窗体):
    return _run(边缓栈.半截清缓, body.环号)


@api.get("/api/缓核对")
def 缓核对():
    return _run(边缓栈.缓核对)


@api.get("/api/列表/{name}")
def 列表(name: str):
    if name in 水位见证钉.新表:
        return _run(水位见证钉.列表, name)
    return _run(边缓栈.列表, name)


class 世代体(BaseModel):
    环号: str = "环-节甲"


class 升代体(世代体):
    模拟中断: bool = False


class 手改体(世代体):
    值: str = ""


class 飞行体(世代体):
    窗号: str = ""


class 冲补飞行体(世代体):
    飞行号: str = "F-飞补"


@api.get("/api/世代状态")
def 世代状态(环号: str = "环-节甲"):
    return _run(水位见证钉.世代状态, 环号)


@api.post("/api/预置飞补场景")
def 预置飞补场景():
    return _run(水位见证钉.预置场景)


@api.post("/api/升代")
def 升代(body: 升代体):
    return _run(水位见证钉.升代, body.环号, body.模拟中断)


@api.post("/api/恢复半截")
def 恢复半截(body: 世代体):
    return _run(水位见证钉.恢复半截, body.环号)


@api.post("/api/改世代字串")
def 改世代字串(body: 手改体):
    return _run(水位见证钉.改世代字串, body.环号, body.值)


@api.post("/api/钉飞行")
def 钉飞行(body: 飞行体):
    return _run(水位见证钉.钉飞行, body.环号, body.窗号)


@api.post("/api/冲补飞行")
def 冲补飞行(body: 冲补飞行体):
    return _run(水位见证钉.冲补飞行, body.飞行号, body.环号)


@api.get("/api/缓核对接")
def 缓核对接(环号: str = "环-节甲"):
    return _run(水位见证钉.缓核对接, 环号)


@api.get("/api/水位审计")
def 水位审计(环号: str = ""):
    return _run(水位见证钉.审计, 环号)


@api.get("/api/料袋对拍")
def 料袋对拍(环号: str = "环-节甲"):
    return _run(料袋.对拍, 环号)
