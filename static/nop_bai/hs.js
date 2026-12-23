"use strict";
const MA = location.pathname.split("/")[2], URL_HS = "/api/nb/hs/" + encodeURIComponent(MA);
const LOAI = ["Homework", "Ở lớp", "Thi thử", "Làm lại"];
let D, loai = LOAI[0], loc = "all", hien = 40;
function ve() {
  const canGiao = D.giao.filter(g => g.han >= cong(D.nay, -7));
  app.innerHTML = `<header><div class="khung"><div><h1>${esc(D.ten)}</h1><p class="phu">Lớp ${esc(D.lop)}</p></div></div></header>
<main class="khung">
<section class="the"><h2>Nộp bài</h2>
<label for="dan">Dán bài từ APEUni, nhiều bài một lúc cũng được</label>
<textarea id="dan" class="dan" spellcheck="false" placeholder="RS#1015 APEUni RS AI Score 76/90 https://www.apeuni.com/…"></textarea>
<div id="xem" class="xem"></div>
<p class="mo nho" id="nhac"></p>
<div class="chon" role="group" aria-label="Loại bài">${LOAI.map(l => `<button type="button" data-loai="${l}" aria-pressed="${l === loai}">${l}</button>`).join("")}</div>
<button class="nut chinh to" id="nop" disabled>Dán bài để nộp</button></section>
<section class="the" id="giao" ${canGiao.length ? "" : "hidden"}><h2>Bài tập cô giao</h2>${canGiao.map(viec).join("")}</section>
<div class="so" id="so"></div>
<section class="the"><h2>Bài của em</h2><div class="chon" role="group" aria-label="Lọc bài">${[["all", "Tất cả"], ["lai", "Cần luyện lại"], ["nx", "Có nhận xét"]].map(([k, t]) => `<button type="button" data-loc="${k}" aria-pressed="${k === loc}">${t}</button>`).join("")}</div>
<div id="ds"></div></section></main>`;
  veSo(); veDs();
}
function viec(g) {
  const t = tienDo(g, D.bai), con = cach(D.nay, g.han);
  const tt = t.du ? ["ok", "Đã xong"] : t.tre ? ["cam", "Đã nộp trễ"] : con < 0 ? ["do", "Quá hạn"] : con === 0 ? ["cam", "Hạn hôm nay"] : g.giao > D.nay ? ["", "Từ " + ngayVN(g.giao)] : ["xanh", `Còn ${con} ngày`];
  return `<div class="viec"><div class="hang"><h3>${esc(g.ten)}</h3><span class="nhan ${tt[0]}">${tt[1]}</span></div>
<p class="nho mo">${esc(g.dang || "Dạng bất kỳ")} · ${Math.min(t.tong, g.so)}/${g.so} bài · hạn ${ngayVN(g.han)}${g.yeu_cau ? " · " + esc(g.yeu_cau) : ""}</p>
<progress class="${t.tong >= g.so ? "du" : ""}" max="${g.so}" value="${Math.min(t.tong, g.so)}"></progress></div>`;
}
function veSo() {
  const hn = D.bai.filter(b => b.ngay === D.nay).length;
  $("#so").innerHTML = [[hn, "Nộp hôm nay"], [D.bai.length, "Tổng bài đã nộp"], [tron(tb(D.bai)), "Điểm trung bình"], [D.bai.filter(b => canLai(b, D.muc)).length, "Cần luyện lại"]].map(([a, b]) => `<div><b>${a}</b>${b}</div>`).join("");
}
function veDs() {
  const ds = D.bai.filter(b => loc === "lai" ? canLai(b, D.muc) : loc === "nx" ? b.nhan_xet : true).sort((a, b) => b.ngay.localeCompare(a.ngay) || b.id - a.id);
  let ng = "", h = loc === "all" && D.bai.length ? bangDang(D.bai, D.muc) : "";
  for (const b of ds.slice(0, hien)) {
    if (b.ngay !== ng) { ng = b.ngay; h += `<p class="ngay">${ng === D.nay ? "Hôm nay" : thu(ng) + ", " + ngayVN(ng)}</p>`; }
    h += `<div class="bai"><span class="ten">${esc(b.dang)}${b.ma ? " #" + esc(b.ma) : ""}</span><span>${diem(b, D.muc)}</span><span class="nho">${pt(b) === null ? "" : tron(pt(b))}</span><span>${b.cham === "ok" ? '<span class="nhan">Đã chấm</span>' : b.cham === "lai" ? '<span class="nhan cam">Làm lại</span>' : ""}</span><span class="loai nho mo">${esc(b.loai)}</span><span class="cuoi">${mo(b)}${b.cham ? "" : `<button class="nut nhoxiu" data-xoa="${b.id}">Xóa</button>`}</span>${b.nhan_xet ? `<div class="nx"><b>Cô nhận xét:</b> ${esc(b.nhan_xet)}</div>` : ""}</div>`;
  }
  $("#ds").innerHTML = ds.length ? h + (ds.length > hien ? '<p><button class="nut" data-them>Xem thêm</button></p>' : "") : `<p class="trong">${loc === "lai" ? "Không có bài nào cần luyện lại." : loc === "nx" ? "Chưa có nhận xét nào." : "Chưa có bài nào. Dán bài đầu tiên ở trên nhé."}</p>`;
}
function doc() {
  const co = new Set(D.bai.map(dauVet).filter(Boolean)), coHn = new Set(D.bai.filter(b => !b.link && b.ngay === D.nay).map(b => b.dang + "#" + b.ma));
  const ds = tach($("#dan").value).map(b => {
    if (b.loi) return b;
    const k = dauVet(b), trung = k ? co.has(k) : coHn.has(b.dang + "#" + b.ma);
    k ? co.add(k) : coHn.add(b.dang + "#" + b.ma);
    return { ...b, trung };
  });
  const moi = ds.filter(b => !b.loi && !b.trung), trung = ds.filter(b => b.trung).length, loi = ds.filter(b => b.loi);
  $("#xem").innerHTML = ds.filter(b => !b.loi).map(b => `<span class="nhan ${b.trung ? "" : b.dang === "Khác" ? "cam" : "xanh"}">${esc(b.dang)}${b.ma ? " #" + esc(b.ma) : ""}${b.tong ? " · " + b.diem + "/" + b.tong : ""}${b.trung ? " · đã nộp" : ""}</span>`).join("");
  $("#nhac").textContent = [trung ? `${trung} bài đã nộp trước đó sẽ được bỏ qua.` : "", loi.length ? `Không nhận ra: “${loi[0].loi}”. Hãy dán nguyên đoạn chia sẻ từ APEUni.` : ""].filter(Boolean).join(" ");
  const n = $("#nop"); n.disabled = !moi.length; n.textContent = moi.length ? `Nộp ${moi.length} bài` : ds.length ? "Không có bài mới" : "Dán bài để nộp";
}
async function nop() {
  const n = $("#nop"); if (n.disabled) return;
  n.disabled = true; n.textContent = "Đang nộp…";
  try {
    const r = await api(URL_HS + "/nop", "POST", { text: $("#dan").value, loai });
    D = r.d; hien = 40; ve(); bao(`Đã nộp ${r.them} bài${r.trung ? `, bỏ qua ${r.trung} bài trùng` : ""}.`);
  } catch (e) { bao(e.message, 1); doc(); }
}
app.addEventListener("input", e => { if (e.target.id === "dan") doc(); });
app.addEventListener("click", async e => {
  const b = e.target.closest("button"); if (!b) return;
  if (b.id === "nop") nop();
  else if (b.dataset.loai) { loai = b.dataset.loai; document.querySelectorAll("[data-loai]").forEach(x => x.setAttribute("aria-pressed", x === b)); }
  else if (b.dataset.loc) { loc = b.dataset.loc; hien = 40; document.querySelectorAll("[data-loc]").forEach(x => x.setAttribute("aria-pressed", x === b)); veDs(); }
  else if ("them" in b.dataset) { hien += 80; veDs(); }
  else if (b.dataset.xoa && chac(b, "Xóa hẳn?")) {
    try { const giu = $("#dan").value; D = await api(URL_HS + "/bai/" + b.dataset.xoa, "DELETE"); ve(); $("#dan").value = giu; doc(); bao("Đã xóa bài."); } catch (x) { bao(x.message, 1); }
  }
});
api(URL_HS).then(d => { D = d; ve(); }).catch(e => { app.innerHTML = `<p class="cho">${esc(e.message)}</p>`; });
