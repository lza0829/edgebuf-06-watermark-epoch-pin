import React, { useEffect, useState } from "react";
import { api } from "../api.js";

export default function 缓核对() {
  const [k, setK] = useState(null);
  const [错, set错] = useState("");
  const 刷 = () => api("/api/缓核对接").then(setK).catch((e) => set错(e.message));
  useEffect(() => { 刷(); }, []);
  const 半截 = async () => {
    set错("");
    try {
      await api("/api/半截清缓", { method: "POST", body: "{}" });
      刷();
    } catch (e) { set错(e.message); }
  };
  return (
    <div className="卡">
      <h2>缓核对</h2>
      <div className="行">
        <button className="珀" onClick={刷}>再核一次</button>
        <button className="次" onClick={半截}>半截清缓</button>
      </div>
      {错 && <div className="错">{错}</div>}
      {k && (
        <ul className="徽">
          <li><b>{k.核对位}</b><span>核对位</span></li>
          <li><b>{k.环号}</b><span>环号</span></li>
          <li><b>{k.见证有无}</b><span>见证有无</span></li>
          <li><b>{k.世代}</b><span>世代</span></li>
          <li><b>{k.世代摘要}</b><span>世代摘要</span></li>
          <li><b>{k.飞行占用}</b><span>飞行占用</span></li>
          <li><b>{String(k.环占用对齐)}</b><span>环占用对齐</span></li>
          <li><b>{String(k.水位未越尾)}</b><span>水位未越尾</span></li>
          <li><b>{String(k.半截脏)}</b><span>半截脏</span></li>
          <li><b>{k.云落行}</b><span>云落行</span></li>
        </ul>
      )}
      {k && k.停在旧代 && k.停在旧代.length > 0 && (
        <p>停在旧代：{k.停在旧代.map((f) => `${f.飞行号}（代${f.飞行代}）`).join(" · ")}</p>
      )}
      {k && k.见证号 && k.见证号.length > 0 && <p>见证号：{k.见证号.join(" · ")}</p>}
    </div>
  );
}
