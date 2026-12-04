import React, { useEffect, useState } from "react";
import { api } from "../api.js";

export default function 补传轨() {
  const [窗, set窗] = useState([]);
  const [云, set云] = useState([]);
  const [飞, set飞] = useState([]);
  const [见, set见] = useState([]);
  const [错, set错] = useState("");
  const 刷 = async () => {
    set窗(await api("/api/列表/补传轨"));
    set云(await api("/api/列表/云落册"));
    set飞(await api("/api/列表/飞行补册"));
    set见(await api("/api/列表/水位见证册"));
  };
  useEffect(() => { 刷().catch((e) => set错(e.message)); }, []);
  const 跑 = async (path) => {
    set错("");
    try {
      await api(path, { method: "POST", body: "{}" });
      await 刷();
    } catch (e) { set错(e.message); }
  };
  const colsW = 窗[0] ? Object.keys(窗[0]) : [];
  const colsC = 云[0] ? Object.keys(云[0]) : [];
  const cols飞 = 飞.map((f) => {
    const w = 见.find((x) => x.见证号 === f.见证号);
    return {
      飞行号: f.飞行号,
      窗号: f.窗号,
      见证号: f.见证号,
      飞行代: w ? w.世代 : "—",
      所见确认序: w ? w.已确认序 : "—",
      态: f.态,
    };
  });
  return (
    <div className="卡">
      <h2>补传轨</h2>
      <div className="行">
        <button className="珀" onClick={() => 跑("/api/开补传窗")}>开补传窗</button>
        <button onClick={() => 跑("/api/冲补一截")}>冲补一截</button>
        <button className="次" onClick={() => 刷().catch((e) => set错(e.message))}>刷新</button>
      </div>
      {错 && <div className="错">{错}</div>}
      <h2>飞行补册</h2>
      <table>
        <thead><tr><th>飞行号</th><th>窗号</th><th>见证号</th><th>飞行代</th><th>所见确认序</th><th>态</th></tr></thead>
        <tbody>
          {cols飞.map((r) => (
            <tr key={r.飞行号}>
              <td>{r.飞行号}</td><td>{r.窗号}</td><td>{r.见证号}</td>
              <td>{r.飞行代}</td><td>{r.所见确认序}</td><td>{r.态}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <h2>窗</h2>
      <table>
        <thead><tr>{colsW.map((c) => <th key={c}>{c}</th>)}</tr></thead>
        <tbody>
          {窗.map((r, i) => (
            <tr key={i}>{colsW.map((c) => <td key={c}>{String(r[c])}</td>)}</tr>
          ))}
        </tbody>
      </table>
      <h2>云落册</h2>
      <table>
        <thead><tr>{colsC.map((c) => <th key={c}>{c}</th>)}</tr></thead>
        <tbody>
          {云.map((r, i) => (
            <tr key={i}>{colsC.map((c) => <td key={c}>{String(r[c])}</td>)}</tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
