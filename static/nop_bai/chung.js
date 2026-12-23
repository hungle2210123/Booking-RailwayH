"use strict";
const $ = s => document.querySelector(s), app = $("#app");
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
let tbHen;
function bao(t, loi) { const e = $("#tb"); e.textContent = t; e.className = "hien" + (loi ? " loi" : ""); clearTimeout(tbHen); tbHen = setTimeout(() => (e.className = ""), loi ? 5000 : 3000); }
async function api(url, method = "GET", body) {
  const o = { method, headers: { "X-Nop-Bai": "1", ...(typeof MA_CO === "undefined" ? {} : { "X-Ma-Co": MA_CO }) } };
  if (body instanceof FormData) o.body = body;
  else if (body) { o.headers["Content-Type"] = "application/json"; o.body = JSON.stringify(body); }
  let r, d;
  try { r = await fetch(url, o); } catch (e) { throw new Error("Không có mạng. Kiểm tra kết nối rồi thử lại."); }
  try { d = await r.json(); } catch (e) { throw new Error("Máy chủ đang bận, thử lại sau ít phút."); }
  if (!r.ok) throw Object.assign(new Error(d.loi || "Có lỗi, thử lại giúp mình."), { ma: r.status });
  return d;
}
const ngayVN = s => s ? s.slice(8) + "/" + s.slice(5, 7) : "";
const cong = (s, n) => { const d = new Date(s + "T00:00:00Z"); d.setUTCDate(d.getUTCDate() + n); return d.toISOString().slice(0, 10); };
const cach = (a, b) => Math.round((new Date(b) - new Date(a)) / 864e5);
const thu = s => ["Chủ nhật", "Thứ hai", "Thứ ba", "Thứ tư", "Thứ năm", "Thứ sáu", "Thứ bảy"][new Date(s + "T00:00:00Z").getUTCDay()];
const pt = b => b.tong ? b.diem / b.tong * 100 : null;
const tb = ds => { const v = ds.map(pt).filter(x => x !== null); return v.length ? v.reduce((a, x) => a + x, 0) / v.length : null; };
const tron = x => x === null ? "–" : Math.round(x) + "%";
const canLai = (b, muc) => b.cham === "lai" || pt(b) !== null && pt(b) < muc;
const mo = b => /^https?:\/\//.test(b.link) ? `<a class="nut nhoxiu mo2" href="${esc(b.link)}" target="_blank" rel="noopener noreferrer">Mở</a>` : "";
const diem = (b, muc) => pt(b) === null ? "" : `<span class="nhan ${pt(b) < muc ? "do" : "ok"}">${b.diem}/${b.tong}</span>`;
function tienDo(g, bai) {
  const k = bai.filter(b => b.ngay >= g.giao && (!g.dang || b.dang === g.dang)), dung = k.filter(b => b.ngay <= g.han).length;
  return { dung, tong: k.length, du: dung >= g.so, tre: dung < g.so && k.length >= g.so };
}
function theoDang(bai) {
  const m = {};
  bai.forEach(b => (m[b.dang] = m[b.dang] || []).push(b));
  return Object.entries(m).map(([d, x]) => ({ d, n: x.length, tb: tb(x) })).sort((a, b) => (a.tb ?? 999) - (b.tb ?? 999));
}
const bangDang = (bai, muc) => `<div class="xem">${theoDang(bai).map(x => `<span class="nhan ${x.tb === null ? "" : x.tb < muc ? "do" : "ok"}">${esc(x.d)} ${x.tb === null ? "" : tron(x.tb) + " · "}${x.n} bài</span>`).join("")}</div>`;
async function chep(t) {
  try { await navigator.clipboard.writeText(t); }
  catch (e) { const a = document.createElement("textarea"); a.value = t; document.body.append(a); a.select(); document.execCommand("copy"); a.remove(); }
}
/* Nút nguy hiểm: bấm lần 1 hỏi lại, lần 2 mới làm */
function chac(nut, chu) {
  if (nut.classList.contains("xacnhan")) return true;
  const cu = nut.textContent; nut.textContent = chu; nut.classList.add("xacnhan");
  setTimeout(() => { nut.textContent = cu; nut.classList.remove("xacnhan"); }, 4000);
  return false;
}
/* Giống hàm tach() trong core/nop_bai_doc.py */
function tach(text) {
  const T = String(text || "").replace(/\s+/g, " ").trim(), out = [], phan = [], re = /https?:\/\/[^\s]+/g;
  let m, p = 0;
  while ((m = re.exec(T))) { phan.push([T.slice(p, m.index), m[0].slice(0, 600)]); p = re.lastIndex; }
  if (p < T.length) phan.push([T.slice(p), ""]);
  for (let [s, url] of phan) {
    s = s.trim();
    const h = [...s.matchAll(/([A-Z][A-Z-]{1,7})\s?#\s?(\d+)|#\s?(\d+)\s+([A-Z][A-Z-]{1,7})\b/g)], c = h[h.length - 1];
    const mock = /mock test/i.test(s.slice(c ? c.index + c[0].length : 0));
    h.forEach((a, i) => {
      const cuoi = i === h.length - 1, d = /Score\s*:?\s*(\d+(?:\.\d+)?)\s*\/\s*(\d+)/i.exec(s.slice(a.index, cuoi ? s.length : h[i + 1].index)), tong = d ? +d[2] : 0;
      out.push({ dang: a[1] || a[4], ma: a[2] || a[3], diem: tong ? +d[1] : null, tong: tong || null, link: cuoi && !mock ? url : "" });
    });
    if (mock || (!h.length && url.includes("/mock/"))) out.push({ dang: "MOCK", ma: "", diem: null, tong: null, link: url });
    else if (!h.length && url) out.push({ dang: "Khác", ma: "", diem: null, tong: null, link: url });
    else if (!h.length && /[A-Za-z0-9\u00c0-\u1ef9]/.test(s)) out.push({ loi: s.slice(0, 80) });
  }
  return out;
}
const dauVet = b => { const m = /[?&](?:answer_id|sharing)=([^&]+)/.exec(b.link); return m ? m[1] : b.link || ""; };
if (typeof module !== "undefined") module.exports = { tach };
