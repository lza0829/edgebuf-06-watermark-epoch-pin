import React, { useEffect, useState } from "react";
import { api } from "../api.js";

export default function 缓情屏() {
  const [情, set情] = useState(null);
  const [状, set状] = useState(null);
  const [错, set错] = useState("");
  const 刷 = async () => {
    set情(await api("/api/情览"));
    set状(await api("/api/世代状态"));
  };
  useEffect(() => { 刷().catch((e) => set错(e.message)); }, []);
  const 跑 = async (path, body) => {
    set错("");
    try {
      const r = await api(path, { method: "POST", body: body ? JSON.stringify(body) : "{}" });
      await 刷();
    } catch (e) { set错(e.message); }
  };
  return (
    <div className="卡">
      <h2>缓情屏</h2>
      <div className="行">
        <button className="次" onClick={() => 跑("/api/清场归零")}>清场归零</button>
        <button className="珀" onClick={() => 跑("/api/灌一撮帧", { 条数: 3 })}>灌一撮帧</button>
        <button className="次" onClick={() => 跑("/api/预置飞补场景")}>预置飞补场景</button>
        <button onClick={刷}>刷新</button>
      </div>
      {错 && <div className="错">{错}</div>}
      {状 && (
        <ul className="徽">
          <li><b>{状.世代}</b><span>世代（只读，非时钟）</span></li>
          <li><b>{状.世代摘要}</b><span>世代摘要</span></li>
          <li><b>{状.水位已确认序}</b><span>已确认序</span></li>
          <li><b>{状.见证有无}</b><span>见证有无</span></li>
          <li><b>{状.飞行占用}</b><span>飞行占用</span></li>
        </ul>
      )}
      {情 && (
        <ul className="徽">
          {Object.entries(情).map(([k, v]) => (
            <li key={k}><b>{String(v)}</b><span>{k}</span></li>
          ))}
        </ul>
      )}
    </div>
  );
}
