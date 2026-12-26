"use strict";
const $ = (id) => document.getElementById(id);
const EKRANLAR = ["analiz", "sonuc", "modeller", "gecmis"];
const ORNEKLER = ["' OR 1=1 --", "1' UNION SELECT username, password FROM users--", "1; DROP TABLE users", "SELECT ad FROM urunler WHERE fiyat < 100", "O'Brien"];
let metrikler = null;

// Kullanıcı metni her zaman textContent ile basılır; böylece XSS oluşmaz.
function el(etiket, ozellik = {}, ...cocuklar) {
  const e = Object.assign(document.createElement(etiket), ozellik);
  e.append(...cocuklar);
  return e;
}
const yuzde = (x, b = 1) => "%" + (x * 100).toLocaleString("tr-TR", { minimumFractionDigits: b, maximumFractionDigits: b });

const guven = (x) => (x > 0.999 ? ">%99,9" : yuzde(x));

async function api(yol, secenek) {
  let yanit;
  try { yanit = await fetch("/api/" + yol, secenek); }
  catch (e) { if (e.name === "AbortError") throw e; throw new Error("Sunucuya ulaşılamıyor. Servisin çalıştığını kontrol edin."); }
  if (!yanit.ok) throw new Error(yanit.status === 422 ? "Sorgu boş olamaz ve en fazla 5000 karakter olabilir." : "Sunucu hatası (" + yanit.status + ").");
  return yanit.json();
}
const gonder = (yol, sorgu, signal) => api(yol, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ sorgu }), signal });
function hata(e) { $("hata").textContent = e ? e.message : ""; $("hata").hidden = !e; }

function ekranGoster() {
  const ad = EKRANLAR.includes(location.hash.slice(1)) ? location.hash.slice(1) : "analiz";
  hata();
  for (const e of EKRANLAR) {
    $("ekran-" + e).hidden = e !== ad;
    const a = document.querySelector(`nav a[href="#${e}"]`);
    if (e === ad) a.setAttribute("aria-current", "page"); else a.removeAttribute("aria-current");
  }
  if (ad === "modeller") modelleriYukle().catch(hata);
  if (ad === "gecmis") gecmisiYukle().catch(hata);
}

/* 4.1 Girdi analizi */
let zamanlayici, istek;
function onDurum(durum, metin) { $("kutu").dataset.durum = durum; $("on-metin").textContent = metin; }
function yazildi() {
  const q = $("sorgu").value;
  $("gonder").disabled = !q.trim();
  clearTimeout(zamanlayici);
  istek?.abort();
  if (!q.trim()) return onDurum("bos", "Ön kontrol için yazmaya başlayın.");
  zamanlayici = setTimeout(async () => {
    istek = new AbortController();
    try {
      const r = await gonder("hizli-kontrol", q, istek.signal);
      hata();
      onDurum(r.durum, r.durum === "temiz" ? "Ön kontrolde şüpheli bir kalıp bulunmadı."
        : (r.durum === "tehlikeli" ? "Tehlikeli görünüyor: " : "Şüpheli olabilir: ") + r.ipuclari.join(", "));
    } catch (e) { if (e.name !== "AbortError") { onDurum("bos", "Ön kontrol yapılamadı."); hata(e); } }
  }, 200);
}
$("sorgu").addEventListener("input", yazildi);
for (const o of ORNEKLER) $("ornekler").append(el("button", { type: "button", textContent: o, onclick() { $("sorgu").value = o; yazildi(); } }));
$("form").addEventListener("submit", async (e) => {
  e.preventDefault();
  $("gonder").disabled = true; $("gonder").textContent = "Analiz ediliyor…";
  try { sonucuCiz(await gonder("analiz", $("sorgu").value)); location.hash = "sonuc"; }
  catch (h) { hata(h); }
  finally { $("gonder").disabled = false; $("gonder").textContent = "Tam analizi başlat"; }
});

/* 4.2 Analiz sonucu */
function sonucuCiz(r) {
  $("sonuc-bos").hidden = true;
  const cid = el("div", { className: "ciddiyet" });
  for (let i = 1; i <= 4; i++) cid.append(el("i", { className: i <= r.seviye_no ? "dolu" : "" }));
  const hukum = el("div", { className: "kart hukum " + (r.saldiri ? "kotu" : "iyi") },
    el("h2", { textContent: r.saldiri ? "⚠ SQL Injection saldırısı tespit edildi" : "✓ Saldırı tespit edilmedi" }),
    el("dl", {}, el("div", {}, el("dt", { textContent: "Modelin güveni" }), el("dd", { textContent: guven(r.guven) })),
      el("div", {}, el("dt", { textContent: "Tehlike seviyesi" }), el("dd", { textContent: r.seviye }), cid),
      el("div", {}, el("dt", { textContent: "Kullanılan model" }), el("dd", { textContent: r.model }))));
  const metin = el("div", { className: "sorgu" });
  for (const p of r.parcalar) metin.append(p.supheli ? el("mark", { textContent: p.metin }) : p.metin);
  const liste = el("ul", { className: "unsur" });
  for (const u of r.unsurlar) liste.append(el("li", {}, el("strong", { textContent: u.baslik + " " }), el("code", { textContent: u.parca }), el("div", { textContent: u.aciklama })));
  const kart = el("div", { className: "kart" }, el("h2", { textContent: "İncelenen sorgu" }), metin, el("h2", { textContent: "Şüpheli unsurlar" }),
    r.unsurlar.length ? liste : el("p", { className: "alt", textContent: "Bilinen bir saldırı kalıbı bulunmadı." }));
  if (!r.saldiri && r.unsurlar.length) kart.append(el("p", { className: "alt", textContent: "Bu kalıplar bulundu, ancak model sorgunun bütününü temiz olarak değerlendirdi." }));
  if (r.etkili_parcalar.length) {
    kart.append(el("h2", { textContent: "Modelin kararını en çok etkileyen parçalar" }), el("p", { className: "alt", textContent: "Parça sorgudan çıkarıldığında saldırı olasılığının ne kadar düştüğü (puan)." }),
      el("ul", { className: "unsur" }, ...r.etkili_parcalar.map((p) => el("li", {}, el("code", { textContent: p.parca }), " −" + (p.etki * 100).toLocaleString("tr-TR", { maximumFractionDigits: 1 })))));
  }
  $("sonuc-icerik").replaceChildren(hukum, kart, el("a", { className: "ana", href: "#analiz", textContent: "Yeni sorgu analiz et" }));
  $("sonuc-icerik").hidden = false;
}

/* 4.3 Model performansı */
async function modelleriYukle() {
  metrikler ??= await api("modeller");
  $("secilen").replaceChildren(el("h2", { textContent: "Seçilen model: " + metrikler.en_iyi }), el("p", { textContent: metrikler.neden, style: "margin:0" }));
  const bas = ["Model", "Çapraz doğr. F1", "F1", "Kesinlik", "Duyarlılık", "Doğruluk", "ROC-AUC", "Kaçırılan", "Yanlış alarm", "Süre (ms)"];
  const govde = metrikler.modeller.map((m) => el("tr", { className: m.ad === metrikler.en_iyi ? "eniyi" : "" },
    el("td", { textContent: m.ad + (m.ad === metrikler.en_iyi ? " (en iyi)" : "") }),
    ...[yuzde(m.cv_f1, 2), yuzde(m.f1, 2), yuzde(m.kesinlik, 2), yuzde(m.duyarlilik, 2), yuzde(m.dogruluk, 2), yuzde(m.roc_auc, 2),
      m.karisiklik.fn, m.karisiklik.fp, m.gecikme_ms.toLocaleString("tr-TR")].map((v) => el("td", { className: "say", textContent: v }))));
  $("model-tablo").replaceChildren(el("thead", {}, el("tr", {}, ...bas.map((b, i) => el("th", { textContent: b, className: i ? "say" : "" })))), el("tbody", {}, ...govde));
  grafikCiz();
}
function grafikCiz() {
  const k = $("olcut").value, ad = $("olcut").selectedOptions[0].text;
  $("grafik-baslik").textContent = ad + ": test setindeki değerler";
  $("grafik-ipucu").textContent = "Çubuklar %0'dan başlar. Ayrıntı için üzerine gelin.";
  $("grafik").replaceChildren(...metrikler.modeller.map((m) => {
    const c = el("i"); c.style.width = m[k] * 100 + "%";
    const s = el("div", { className: "cubuk" + (m.ad === metrikler.en_iyi ? " eniyi" : "") }, el("span", { textContent: m.ad }), el("div", { className: "iz" }, c), el("span", { className: "say", textContent: yuzde(m[k], 2) }));
    const not = `${m.ad}: ${ad} ${yuzde(m[k], 2)}, ${m.karisiklik.fn} kaçırılan saldırı, ${m.karisiklik.fp} yanlış alarm`;
    s.title = not; s.onmouseenter = () => { $("grafik-ipucu").textContent = not; };
    return s;
  }));
}
$("olcut").addEventListener("change", grafikCiz);

/* 4.4 Analiz geçmişi */
let gecmisNo = 0;
async function gecmisiYukle() {
  const no = ++gecmisNo;
  const r = await api("gecmis?" + new URLSearchParams({ ara: $("ara").value.trim(), sonuc: $("filtre").value }));
  if (no !== gecmisNo) return;
  const bos = !r.kayitlar.length;
  $("gecmis-tablo").parentElement.hidden = bos;
  $("gecmis-bos").hidden = !bos;
  $("gecmis-bos").textContent = r.toplam ? "Aramanıza uyan kayıt yok." : "Henüz kayıt yok. Bir sorgu analiz ettiğinizde burada görünür.";
  $("temizle").disabled = !r.toplam;
  $("sayi").textContent = `${r.kayitlar.length} / ${r.toplam} kayıt`;
  $("gecmis-tablo").replaceChildren(el("thead", {}, el("tr", {}, ...["Tarih", "Sorgu", "Sonuç", "Güven", "Tehlike"].map((b) => el("th", { textContent: b })))),
    el("tbody", {}, ...r.kayitlar.map((k) => el("tr", {}, el("td", { textContent: new Date(k.tarih).toLocaleString("tr-TR") }), el("td", { className: "q", textContent: k.sorgu }),
      el("td", {}, el("span", { className: "rozet " + (k.saldiri ? "kotu" : "iyi"), textContent: k.saldiri ? "⚠ Saldırı" : "✓ Temiz" })), el("td", { textContent: guven(k.guven) }), el("td", { textContent: k.seviye })))));
}
let araZaman;
$("ara").addEventListener("input", () => { clearTimeout(araZaman); araZaman = setTimeout(() => gecmisiYukle().catch(hata), 200); });
$("filtre").addEventListener("change", () => gecmisiYukle().catch(hata));
$("temizle").addEventListener("click", () => { $("onay").returnValue = ""; $("onay").showModal(); });
$("onay").addEventListener("close", async () => {
  if ($("onay").returnValue !== "sil") return;
  try { await api("gecmis", { method: "DELETE" }); await gecmisiYukle(); } catch (e) { hata(e); }
});

window.addEventListener("hashchange", ekranGoster);
ekranGoster();
