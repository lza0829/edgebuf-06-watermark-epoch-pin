import React, { useEffect, useState } from "react";
import { api } from "../api.js";

export default function 水位钉() {
  const [rows, setRows] = useState([]);
  const [状, set状] = useState(null);
  const [见, set见] = useState([]);
  const [飞, set飞] = useState([]);
  const [错, set错] = useState("");
  const [提示, set提示] = useState("");
  const 刷 = async () => {
    setRows(await api("/api/列表/水位钉"));
    set状(await api("/api/世代状态"));
    set见(await api("/api/列表/水位见证册"));
    set飞(await api("/api/列表/飞行补册"));
  };
  useEffect(() => { 刷().catch((e) => set错(e.message)); }, []);

  const 钉 = async () => {
    set错(""); set提示("");
    try { await api("/api/钉确认水位", { method: "POST", body: "{}" }); await 刷(); }
    catch (e) { set错(e.message); }
  };
  const 升代 = async () => {
    set错(""); set提示("");
    try {
      const r = await api("/api/升代", { method: "POST", body: "{}" });
      set提示(`已升代 ${r.前世代} → ${r.新世代}：飞行补仍停旧代 ${r.仍停旧代.length} 条`);
      await 刷();
    } catch (e) { set错(e.message); }
  };
  const 收飞补 = async () => {
    set错(""); set提示("");
    try {
      const r = await api("/api/冲补飞行", { method: "POST", body: "{}" });
      set提示(`冲补收口：飞行代 ${r.飞行代}，所见确认序 ${r.所见确认序}（当前世代 ${r.当前世代}）`);
      await 刷();
    } catch (e) { set错(e.message); }
  };
  const 恢复 = async () => {
    set错(""); set提示("");
    try {
      const r = await api("/api/恢复半截", { method: "POST", body: "{}" });
      set提示(`回滚 ${r.回滚数} 条半截升代`);
      await 刷();
    } catch (e) { set错(e.message); }
  };
  const 对拍 = async () => {
    set错(""); set提示("");
    try {
      const r = await api("/api/料袋对拍");
      set提示(`料袋对拍位：${r.对拍位}（合冻袋 ${r.合冻袋} / 合漂袋 ${r.合漂袋}）`);
      await 刷();
    } catch (e) { set错(e.message); }
  };

  const cols = rows[0] ? Object.keys(rows[0]) : [];
  const 飞行视图 = 飞.map((f) => {
    const w = 见.find((x) => x.见证号 === f.见证号);
    return {
      飞行号: f.飞行号,
      窗号: f.窗号,
      见证号: f.见证号,
      飞行代: w ? w.世代 : "—",
      所见确认序: w ? w.已确认序 : "—",
      新代旁注: 状 ? 状.世代 : "—",
      态: f.态,
    };
  });
  const 见行 = 见.map((x) => ({
    见证号: x.见证号,
    环号: x.环号,
    世代: x.世代,
    已确认序: x.已确认序,
    飞行号: x.飞行号 || "—",
    态: x.态,
  }));
  const 禁用因 = 状 && !状.可升代 ? `（${状.禁用因}）` : "";

  return (
    <div className="卡">
      <h2>水位钉</h2>
      <div className="行">
        <button className="珀" onClick={钉}>钉确认水位</button>
        <button onClick={升代} disabled={!状 || !状.可升代}>升代{禁用因}</button>
        <button onClick={收飞补}>飞行补收口</button>
        <button className="次" onClick={恢复} disabled={!状 || !状.半截}>恢复半截</button>
        <button className="次" onClick={对拍}>料袋对拍</button>
        <button className="次" onClick={() => 刷().catch((e) => set错(e.message))}>刷新</button>
      </div>
      {错 && <div className="错">{错}</div>}
      {提示 && <p>{提示}</p>}
      {状 && (
        <ul className="徽">
          <li><b>{状.世代}</b><span>世代（只读）</span></li>
          <li><b>{状.世代摘要}</b><span>世代摘要</span></li>
          <li><b>{状.见证有无}</b><span>见证有无</span></li>
          <li><b>{状.飞行占用}</b><span>飞行占用</span></li>
          <li><b>{状.可升代 ? "可升" : "禁用"}</b><span>升代按钮{禁用因}</span></li>
        </ul>
      )}

      <h3>飞行补（飞行代与旁注分列只读）</h3>
      <table>
        <thead>
          <tr>
            <th>飞行号</th><th>窗号</th><th>见证号</th>
            <th>飞行代</th><th>所见确认序</th><th>新代旁注</th><th>态</th>
          </tr>
        </thead>
        <tbody>
          {飞行视图.map((r) => (
            <tr key={r.飞行号}>
              <td>{r.飞行号}</td><td>{r.窗号}</td><td>{r.见证号}</td>
              <td>{r.飞行代}</td><td>{r.所见确认序}</td><td>{r.新代旁注}</td>
              <td>{r.态}</td>
            </tr>
          ))}
        </tbody>
      </table>

      <h3>水位见证册</h3>
      <table>
        <thead>
          <tr><th>见证号</th><th>环号</th><th>世代</th><th>已确认序</th><th>飞行号</th><th>态</th></tr>
        </thead>
        <tbody>
          {见行.map((r) => (
            <tr key={r.见证号}>
              <td>{r.见证号}</td><td>{r.环号}</td><td>{r.世代}</td>
              <td>{r.已确认序}</td><td>{r.飞行号}</td><td>{r.态}</td>
            </tr>
          ))}
        </tbody>
      </table>

      <h3>水位钉表</h3>
      <table>
        <thead><tr>{cols.map((c) => <th key={c}>{c}</th>)}</tr></thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={i}>{cols.map((c) => <td key={c}>{String(r[c])}</td>)}</tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
