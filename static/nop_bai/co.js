"use strict";
const MA_CO = location.pathname.split("/")[3];
const DANG = ["RA", "RS", "DI", "RL", "RTS", "SGD", "ASQ", "SWT", "WE", "RO", "SST", "WFD", "HIW", "MOCK"];
const TAB = [["tong", "Tổng quan"], ["cham", "Chấm bài"], ["giao", "Giao bài"], ["lop", "Lớp và học viên"]];
let D, tab = "tong", xemHv = null, sua = null, nhanXet = {};
const lopNho = () => { try { return localStorage.getItem("nb-lop") || ""; } catch (e) { return ""; } };
const linkHv = h => location.origin + "/nop-bai/" + h.ma;
const cua = id => D.bai.filter(b => b.hv === id);
function nhan(d) { D = d; if (D.lop) try { localStorage.setItem("nb-lop", D.lop.id); } catch (e) {} ve(); }
const hong = tb => { app.innerHTML = `<p class="cho">${esc(tb)}</p>`; };
async function goi(url, method, body, tbao) {
  try { const r = await api(url, method, body); if (r.ds_lop) nhan(r); if (tbao) bao(tbao); return r; }
  catch (e) { if (e.ma === 401) hong(e.message); else bao(e.message, 1); return null; }
}
const tai = lop => goi("/api/nb/co" + (lop ? "?lop=" + lop : ""));
function tinh(h) {
  const b = cua(h.id), cuoi = b.reduce((a, x) => x.ngay > a ? x.ngay : a, ""), im = cuoi ? cach(cuoi, D.nay) : null;
  const thieu = D.giao.filter(g => g.giao <= D.nay && g.han >= cong(D.nay, -14)).filter(g => { const t = tienDo(g, b); return !t.du && !t.tre; });
  return { b, cuoi, im, thieu, cho: b.filter(x => !x.cham).length, nhac: !h.nghi && (im === null || im > D.lop.nhac || thieu.some(g => g.han < D.nay)) };
}
function ve() {
  if (!D.lop) { app.innerHTML = `<main class="khung"><form class="the vao" data-f="lop"><h2>Tạo lớp đầu tiên</h2><label>Tên lớp<input name="ten" required placeholder="V26.37 PTE 42+"></label><button class="nut chinh to">Tạo lớp</button></form></main>`; return; }
  const cho = D.bai.filter(b => !b.cham).length;
  app.innerHTML = `<header><div class="khung"><div><h1>Quản lý bài tập PTE</h1><p class="phu">Trang riêng của cô giáo</p></div><div class="day hang"><select id="lop" aria-label="Chọn lớp" class="chonlop">${D.ds_lop.map(l => `<option value="${l.id}" ${l.id === D.lop.id ? "selected" : ""}>${esc(l.ten)}</option>`).join("")}</select></div></div></header>
<nav class="tab"><div class="khung">${TAB.map(([k, t]) => `<button data-tab="${k}" ${k === tab && !xemHv ? 'aria-current="page"' : ""}>${t}${k === "cham" && cho ? ` <span class="nhan cam">${cho}</span>` : ""}</button>`).join("")}</div></nav>
<main class="khung">${xemHv && D.hv.some(h => h.id === xemHv) ? veHv(D.hv.find(h => h.id === xemHv)) : { tong: veTong, cham: veCham, giao: veGiao, lop: veLop }[tab]()}</main>`;
}
/* ---------- Tổng quan ---------- */
function nhip(b) {
  const m = {}; b.forEach(x => (m[x.ngay] = (m[x.ngay] || 0) + 1));
  return `<span class="nhip">${Array.from({ length: 14 }, (_, i) => { const d = cong(D.nay, i - 13), n = m[d] || 0; return `<i class="${n > 9 ? "c3" : n > 4 ? "c2" : n ? "c1" : ""}" title="${ngayVN(d)}: ${n} bài"></i>`; }).join("")}</span>`;
}
function veTong() {
  const hv = D.hv.filter(h => !h.nghi).map(h => ({ h, t: tinh(h) }));
  if (!hv.length) return `<section class="the"><h2>Lớp chưa có học viên</h2><p>Thêm học viên, hoặc nhập từ file Excel cũ, ở mục Lớp và học viên.</p><button class="nut chinh" data-tab="lop">Thêm học viên</button></section>`;
  const tuan = D.bai.filter(b => b.ngay > cong(D.nay, -7)).length;
  return `<div class="so">${[[hv.length, "Học viên"], [tuan, "Bài nộp 7 ngày qua"], [D.bai.filter(b => !b.cham).length, "Chờ chấm"], [hv.filter(x => x.t.nhac).length, "Cần nhắc"]].map(([a, b]) => `<div><b>${a}</b>${b}</div>`).join("")}</div>
<section class="the"><h2>Theo dõi học viên</h2><div class="cuon"><table class="theo"><thead><tr><th>Học viên</th><th>Nộp gần nhất</th><th>14 ngày qua</th><th class="g">Tổng bài</th><th class="g">Điểm TB</th><th>Dạng yếu nhất</th><th class="g">Chờ chấm</th><th></th></tr></thead><tbody>
${hv.sort((a, b) => b.t.nhac - a.t.nhac).map(({ h, t }) => { const y = theoDang(t.b)[0]; return `<tr class="bam" data-hv="${h.id}"><td><button class="lk" data-hv="${h.id}">${esc(h.ten)}</button></td><td>${t.cuoi ? ngayVN(t.cuoi) + (t.im > D.lop.nhac ? ` <span class="nhan cam">${t.im} ngày trước</span>` : "") : '<span class="nhan do">Chưa nộp</span>'}</td><td>${nhip(t.b)}</td><td class="g">${t.b.length}</td><td class="g">${tron(tb(t.b))}</td><td>${y && y.tb !== null ? `<span class="nhan ${y.tb < D.lop.muc ? "do" : "ok"}">${esc(y.d)} ${tron(y.tb)}</span>` : "–"}</td><td class="g">${t.cho || "–"}</td><td>${t.nhac ? `<button class="nut nhoxiu" data-a="nhac" data-id="${h.id}">Chép lời nhắc</button>` : ""}</td></tr>`; }).join("")}</tbody></table></div></section>`;
}
function loiNhac(h) {
  const t = tinh(h);
  return `Chào ${h.ten}, ${t.im === null ? "em chưa nộp bài nào" : t.im > D.lop.nhac ? `em chưa nộp bài ${t.im} ngày rồi` : "em còn bài chưa nộp đủ"}.${t.thieu.length ? "\nBài còn thiếu:\n" + t.thieu.map(g => { const d = tienDo(g, t.b); return `- ${g.ten}: ${d.tong}/${g.so} bài, hạn ${ngayVN(g.han)}`; }).join("\n") : ""}\nEm nộp ở đây nhé: ${linkHv(h)}`;
}
/* ---------- Chấm bài ---------- */
function dongCham(b) {
  return `<div class="cham ${b.cham ? "xong" : ""}" data-b="${b.id}"><b>${esc(b.dang)}${b.ma ? " #" + esc(b.ma) : ""}</b><span>${diem(b, D.lop.muc)}</span><span class="nho">${pt(b) === null ? "" : tron(pt(b))}</span>${mo(b) || "<span></span>"}<input class="o" data-nx="${b.id}" list="mau" placeholder="Nhận xét" aria-label="Nhận xét bài ${esc(b.dang)} ${esc(b.ma)}" value="${esc(nhanXet[b.id] ?? b.nhan_xet)}"><span class="hang"><button class="nut nhoxiu ${b.cham === "ok" ? "chinh" : ""}" data-cham="ok" data-id="${b.id}">${b.cham === "ok" ? "Đã chấm" : "Xong"}</button><button class="nut nhoxiu ${b.cham === "lai" ? "chinh" : ""}" data-cham="lai" data-id="${b.id}">Làm lại</button></span></div>`;
}
const mau = () => { const n = {}; D.bai.forEach(b => { if (b.nhan_xet) n[b.nhan_xet] = (n[b.nhan_xet] || 0) + 1; }); return `<datalist id="mau">${Object.entries(n).sort((a, b) => b[1] - a[1]).slice(0, 30).map(([t]) => `<option value="${esc(t)}"></option>`).join("")}</datalist>`; };
function nhomNgay(ds) { const m = new Map(); ds.forEach(b => m.set(b.ngay, [...(m.get(b.ngay) || []), b])); return [...m].sort((a, b) => a[0].localeCompare(b[0])); }
function veCham() {
  const hv = D.hv.map(h => [h, cua(h.id).filter(b => !b.cham)]).filter(x => x[1].length);
  if (!hv.length) return `<section class="the"><h2>Đã chấm hết</h2><p class="mo">Bài mới nộp sẽ hiện ở đây.</p></section>`;
  return mau() + hv.map(([h, ds]) => nhomNgay(ds).map(([ng, x]) => `<section class="the"><div class="hang"><h3>${esc(h.ten)}</h3><span class="mo nho">${thu(ng)}, ${ngayVN(ng)} · ${x.length} bài chờ</span><button class="nut nhoxiu day" data-a="xonghet" data-ids="${x.map(b => b.id).join()}">Xong cả ${x.length} bài</button></div>${x.map(dongCham).join("")}</section>`).join("")).join("");
}
async function cham(ds) {
  const r = await goi("/api/nb/co/cham", "POST", { ds });
  if (!r) return false;
  ds.forEach(x => { const b = D.bai.find(y => y.id === x.id); b.cham = x.cham; b.nhan_xet = x.nhan_xet; b.ngay_cham = x.cham ? r.nay : ""; delete nhanXet[x.id]; });
  return true;
}
const nxCua = id => { const b = D.bai.find(y => y.id === id); return nhanXet[id] ?? b.nhan_xet; };
/* ---------- Chi tiết học viên ---------- */
function veHv(h) {
  const t = tinh(h);
  return `<p><button class="lk" data-tab="${tab}">← Quay lại</button></p><section class="the"><div class="hang"><h2>${esc(h.ten)}</h2><span class="day hang"><button class="nut nhoxiu" data-a="link" data-id="${h.id}">Chép link nộp bài</button><button class="nut nhoxiu" data-a="nhac" data-id="${h.id}">Chép lời nhắc</button></span></div>
<p class="mo">${t.b.length} bài · điểm trung bình ${tron(tb(t.b))} · ${t.b.filter(b => canLai(b, D.lop.muc)).length} bài cần luyện lại · nộp gần nhất ${t.cuoi ? ngayVN(t.cuoi) : "chưa có"}</p>${bangDang(t.b, D.lop.muc)}</section>
<form class="the rieng" data-f="ghichu" data-id="${h.id}"><label>Ghi chú riêng của cô (học viên không thấy)<textarea name="ghi_chu">${esc(h.ghi_chu)}</textarea></label><p></p><button class="nut">Lưu ghi chú</button></form>
<section class="the"><h2>Tất cả bài đã nộp</h2>${mau()}${t.b.some(b => b.uoc) ? '<p class="mo nho">Ngày có dấu ≈ được suy ra khi nhập từ file cũ.</p>' : ""}${nhomNgay(t.b).reverse().map(([ng, x]) => `<p class="ngay">${x.some(b => b.uoc) ? "≈ " : ""}${thu(ng)}, ${ngayVN(ng)} · ${x.length} bài</p>${x.map(dongCham).join("")}`).join("") || '<p class="trong">Chưa nộp bài nào.</p>'}</section>`;
}
/* ---------- Giao bài ---------- */
function veGiao() {
  const g = D.giao.find(x => x.id === sua) || { ten: "", dang: "", so: "", giao: D.nay, han: cong(D.nay, 2), yeu_cau: "" }, hv = D.hv.filter(h => !h.nghi);
  return `<form class="the" data-f="giao"><h2>${sua ? "Sửa bài đã giao" : "Giao bài mới"}</h2><div class="luoi"><label class="rong2">Tên bài<input name="ten" required maxlength="200" placeholder="Unit 5: Describe Image" value="${esc(g.ten)}"></label>
<label>Dạng bài<select name="dang"><option value="">Dạng bất kỳ</option>${DANG.map(d => `<option ${d === g.dang ? "selected" : ""}>${d}</option>`).join("")}</select></label><label>Số bài cần nộp<input name="so" type="number" min="1" max="999" required value="${g.so}"></label><label>Ngày giao<input name="giao" type="date" required value="${g.giao}"></label><label>Hạn nộp<input name="han" type="date" required value="${g.han}"></label>
<label class="rong2">Yêu cầu thêm<input name="yeu_cau" maxlength="1000" value="${esc(g.yeu_cau)}"></label></div><p></p><div class="hang"><button class="nut chinh">${sua ? "Lưu thay đổi" : "Giao bài"}</button>${sua ? '<button type="button" class="nut" data-a="huysua">Hủy</button>' : ""}</div></form>
<section class="the"><h2>Tiến độ hoàn thành</h2>${D.giao.length ? `<div class="cuon"><table><thead><tr><th>Bài</th><th>Hạn</th>${hv.map(h => `<th class="g">${esc(h.ten)}</th>`).join("")}<th></th></tr></thead><tbody>${D.giao.map(x => `<tr><td><b>${esc(x.ten)}</b><br><span class="mo nho">${esc(x.dang || "Bất kỳ")} · ${x.so} bài</span></td><td>${ngayVN(x.han)}</td>${hv.map(h => { const t = tienDo(x, cua(h.id)); return `<td class="g"><span class="nhan ${t.du ? "ok" : t.tre ? "cam" : x.han < D.nay ? "do" : t.tong ? "xanh" : ""}">${Math.min(t.tong, x.so)}/${x.so}${t.tre ? " trễ" : ""}</span></td>`; }).join("")}<td><span class="hang"><button class="nut nhoxiu" data-a="suagiao" data-id="${x.id}">Sửa</button><button class="nut nhoxiu" data-a="xoagiao" data-id="${x.id}">Xóa</button></span></td></tr>`).join("")}</tbody></table></div>` : '<p class="trong">Chưa giao bài nào. Học viên sẽ thấy bài ngay khi cô giao.</p>'}</section>`;
}
/* ---------- Lớp và học viên ---------- */
function veLop() {
  return `<section class="the"><div class="hang"><h2>Học viên</h2>${D.hv.length ? '<button class="nut nhoxiu day" data-a="linkhet">Chép link của cả lớp</button>' : ""}</div>${D.hv.length ? `<div class="cuon"><table><tbody>${D.hv.map(h => `<tr><td><button class="lk" data-hv="${h.id}">${esc(h.ten)}</button>${h.nghi ? ' <span class="nhan">Tạm dừng</span>' : ""}</td><td><span class="hang"><button class="nut nhoxiu" data-a="link" data-id="${h.id}">Chép link</button><button class="nut nhoxiu" data-a="doilink" data-id="${h.id}">Đổi link</button><button class="nut nhoxiu" data-a="nghi" data-id="${h.id}">${h.nghi ? "Mở lại" : "Tạm dừng"}</button></span></td></tr>`).join("")}</tbody></table></div>` : ""}<p class="mo nho">Mỗi bạn một link riêng, mở ra là nộp được, không cần đăng nhập. Nếu link bị lộ, bấm Đổi link.</p></section>
<form class="the" data-f="themhv"><h2>Thêm học viên</h2><label>Tên học viên, mỗi dòng một bạn<textarea name="ten" required></textarea></label><p></p><button class="nut chinh">Thêm vào lớp</button></form>
<form class="the" data-f="nhap"><h2>Nhập từ file cũ</h2><p class="mo">Mở Google Sheet cũ, chọn Tệp → Tải xuống → Microsoft Excel, rồi chọn file đó ở đây. Nhập lại nhiều lần cũng không bị trùng bài.</p><div class="hang"><input type="file" name="file" accept=".xlsx" required aria-label="File Excel cũ"><button class="nut">Nhập bài</button></div></form>
<form class="the" data-f="lop" data-id="${D.lop.id}"><h2>Cài đặt lớp</h2><div class="luoi"><label class="rong2">Tên lớp<input name="ten" required maxlength="100" value="${esc(D.lop.ten)}"></label><label>Mức đạt (%)<input name="muc" type="number" min="1" max="100" value="${D.lop.muc}"></label><label>Nhắc sau (ngày không nộp)<input name="nhac" type="number" min="1" max="60" value="${D.lop.nhac}"></label></div><p></p><div class="hang"><button class="nut chinh">Lưu cài đặt</button><button type="button" class="nut" data-a="xuat">Tải dữ liệu lớp (Excel/CSV)</button></div></form>
<form class="the" data-f="lop"><h2>Mở lớp mới</h2><div class="hang"><input name="ten" required maxlength="100" placeholder="Tên lớp mới" aria-label="Tên lớp mới"><button class="nut">Tạo lớp</button></div></form>
<section class="the"><h2>Link cô giáo</h2><p class="mo">Ai có link này là quản lý được cả lớp, nên chỉ gửi cho cô giáo. Lỡ gửi nhầm thì bấm Đổi link.</p><div class="hang"><button class="nut" data-a="linkco">Chép link cô giáo</button><button class="nut" data-a="doilinkco">Đổi link cô giáo</button></div></section>`;
}
/* ---------- Sự kiện ---------- */
app.addEventListener("input", e => { const n = e.target.dataset.nx; if (n) nhanXet[n] = e.target.value; });
app.addEventListener("change", async e => {
  if (e.target.id === "lop") { xemHv = sua = null; tai(e.target.value); }
  const id = +e.target.dataset.nx, b = id && D.bai.find(x => x.id === id);
  if (b && b.cham && await cham([{ id, cham: b.cham, nhan_xet: e.target.value }])) bao("Đã lưu nhận xét.");
});
app.addEventListener("submit", async e => {
  e.preventDefault();
  const f = e.target, v = Object.fromEntries(new FormData(f)), n = f.querySelector("button:not([type=button])");
  if (n.disabled) return; n.disabled = true;
  try {
    if (f.dataset.f === "lop") await goi("/api/nb/co/lop", "POST", { ...v, id: +f.dataset.id || 0 }, f.dataset.id ? "Đã lưu cài đặt." : "Đã tạo lớp.");
    else if (f.dataset.f === "themhv") await goi("/api/nb/co/hv", "POST", { lop: D.lop.id, ten: v.ten }, "Đã thêm học viên.");
    else if (f.dataset.f === "ghichu") await goi("/api/nb/co/hv/" + f.dataset.id, "POST", { ghi_chu: v.ghi_chu }, "Đã lưu ghi chú riêng.");
    else if (f.dataset.f === "giao") { const cu = sua; sua = null; if (!await goi("/api/nb/co/giao", "POST", { ...v, id: cu || 0, lop: D.lop.id }, cu ? "Đã lưu." : "Đã giao bài.")) sua = cu; }
    else if (f.dataset.f === "nhap") { const r = await goi("/api/nb/co/nhap/" + D.lop.id, "POST", new FormData(f)); if (r) { await tai(D.lop.id); bao(`Đã nhập ${r.them} bài của ${r.hv} học viên${r.trung ? `, bỏ qua ${r.trung} bài trùng` : ""}.`); } }
  } finally { n.disabled = false; }
});
app.addEventListener("click", async e => {
  const b = e.target.closest("button,a"), hang = e.target.closest("tr[data-hv]");
  if (!b) { if (hang) { xemHv = +hang.dataset.hv; ve(); scrollTo(0, 0); } return; }
  const id = +b.dataset.id, h = D && D.hv.find(x => x.id === id);
  if (b.dataset.tab) { tab = b.dataset.tab; xemHv = sua = null; ve(); }
  else if (b.dataset.hv) { xemHv = +b.dataset.hv; ve(); scrollTo(0, 0); }
  else if (b.dataset.cham) {
    const o = D.bai.find(x => x.id === id), moi = o.cham === b.dataset.cham ? "" : b.dataset.cham;
    if (await cham([{ id, cham: moi, nhan_xet: nxCua(id) }])) { const d = document.querySelector(`[data-b="${id}"]`); if (d) d.outerHTML = dongCham(o); const s = document.querySelector('[data-tab="cham"] .nhan'), c = D.bai.filter(x => !x.cham).length; if (s) s.textContent = c; }
  } else switch (b.dataset.a) {
    case "linkco": await chep(location.href.split(/[?#]/)[0]); bao("Đã chép link cô giáo. Chỉ gửi cho cô giáo."); break;
    case "doilinkco": if (chac(b, "Link cũ sẽ hỏng?")) { const r = await goi("/api/nb/co/doi-link", "POST", {}); if (r) location.replace("/nop-bai/co/" + r.ma); } break;
    case "xuat": try { const r = await fetch("/api/nb/co/xuat/" + D.lop.id, { headers: { "X-Ma-Co": MA_CO } }); if (!r.ok) throw 0; const a = document.createElement("a"); a.href = URL.createObjectURL(await r.blob()); a.download = "nop-bai.csv"; a.click(); } catch (x) { bao("Chưa tải được, thử lại giúp mình.", 1); } break;
    case "xonghet": { const ids = b.dataset.ids.split(",").map(Number).filter(i => !D.bai.find(x => x.id === i).cham); if (await cham(ids.map(i => ({ id: i, cham: "ok", nhan_xet: nxCua(i) })))) { ve(); bao(`Đã chấm ${ids.length} bài.`); } break; }
    case "nhac": await chep(loiNhac(h)); bao(`Đã chép lời nhắc cho ${h.ten}. Dán vào Zalo để gửi.`); break;
    case "link": await chep(linkHv(h)); bao(`Đã chép link của ${h.ten}.`); break;
    case "linkhet": await chep(D.hv.filter(x => !x.nghi).map(x => x.ten + ": " + linkHv(x)).join("\n")); bao("Đã chép link cả lớp. Nên gửi riêng cho từng bạn."); break;
    case "doilink": if (chac(b, "Link cũ sẽ hỏng?")) goi("/api/nb/co/hv/" + id, "POST", { doi_link: 1 }, "Đã đổi link. Gửi link mới cho bạn ấy nhé."); break;
    case "nghi": goi("/api/nb/co/hv/" + id, "POST", { nghi: !h.nghi }, h.nghi ? "Đã mở lại." : "Đã tạm dừng."); break;
    case "suagiao": sua = id; ve(); scrollTo(0, 0); break;
    case "huysua": sua = null; ve(); break;
    case "xoagiao": if (chac(b, "Xóa hẳn?")) goi("/api/nb/co/giao/" + id, "DELETE", null, "Đã xóa."); break;
  }
});
api("/api/nb/co" + (lopNho() ? "?lop=" + lopNho() : "")).then(nhan).catch(e => hong(e.message));
