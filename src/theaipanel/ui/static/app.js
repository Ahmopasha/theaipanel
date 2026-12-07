"use strict";

const T = {
  tr: {
    nasil: "Nasil calisir?",
    rehber_giris: "The AI Panel, metninizi kurulu yapay zeka CLI'larinizla birden cok modele inceletir ve onayladiginiz duzeltmeleri uygulatir.",
    rehber_roller: "Roller",
    rehber_hakem: "Taslagi brief ve olcute gore inceler, bulgularini bildirir.",
    rehber_editor: "Hakem raporlarini birlestirip bir duzeltme plani onerir.",
    rehber_revizor: "Onaylanan plani taslaga uygular.",
    rehber_son_sinav: "Etkinse son taslagi onceki raporlari gormeden bagimsiz olarak inceler.",
    rehber_tur: "Bir tur nasil ilerler?",
    rehber_tur_hakem: "Hakemler birbirlerinin istem ve raporlarini gormeden taslagi inceler.",
    rehber_tur_editor: "Editor bulgulari birlestirir ve karar kapisina bir plan getirir.",
    rehber_tur_kapi: "Elle onay modunda karar kapisinda maddeleri kabul eder, reddeder veya duzenlersiniz. Kendi maddenizi de ekleyebilirsiniz.",
    rehber_tur_revizor: "Revizor kabul edilen degisiklikleri uygular.",
    rehber_tur_durma: "Acik veya yeni kritik ya da onemli bulgu ve kararsiz kalan celiskili madde kalmadiginda durma kurali saglanir. Azami tur sayisi da turlari sinirlar.",
    rehber_tur_son: "Son taslagi ve varsa son sinav raporunu inceleyin. Elle onay modunda son kabulu siz verirsiniz.",
    rehber_ilk_adimlar: "Ilk adimlar",
    rehber_ilk_ayarlar: "Ikinci adimda bu calismanin rollerini ve modellerini secin. Bu ayarlar yalnizca o calismayi etkiler; sonra calisma sayfasindaki Ayarlar baglantisindan degistirebilirsiniz.",
    rehber_ilk_calisma: "Metni ekleyin, brief'i doldurun ve olcutu secin.",
    rehber_ilk_tur: "Calismayi olustururken ilk turu baslatin veya calisma sayfasinda 1. turu baslatin.",
    rehber_ilk_kapi: "Karar kapisinda maddeleri inceleyip Kaydet ve devam et dugmesine basin.",
    rehber_veri: "Yalitim ve veri",
    rehber_veri_notu: "Her model cagrisi ayri bir gecici klasorde calisir ve rolunun gerektirdigi icerigi alir. Bu icerik secilen saglayicilara gonderilir. Veri koruma desenleriyle eslesen satirlar icin gonderimden once onayiniz istenir.",
    rehber_kota: "Her tur birden cok model cagrisi yapar ve CLI aboneliklerinizin kotalarini kullanir.",
    calismalar: "Calismalar",
    yeni_calisma: "Yeni calisma",
    kurulum: "Calismaya baslamak icin rolleri tanimlayin.",
    ayarlar: "Ayarlar",
    reviewers: "Hakemler",
    reviewer: "Hakem",
    hakem_ekle: "Hakem ekle",
    hakem_sil: "Hakemi sil",
    id: "Hakem kimligi",
    hakem_kimlik_ornegi: "or. hakem-claude",
    enabled: "Etkin",
    editor: "Editor",
    reviser: "Revizor",
    holdout: "Son sinav hakemi",
    genel: "Genel",
    evren: "EVREN",
    evren_aciklama: "Panel EVREN API'sine dogrudan baglanir (arada CLI yok). Anahtar buraya yazilmaz: kabukta asagidaki ortam degiskenine koyun ve theaipanel ui'yi o kabuktan baslatin. Model listesi anahtar tanimliyken EVREN'den gelir.",
    base_url: "Baglanti adresi (https ile baslar)",
    api_key_env: "Anahtari tutan ortam degiskeninin ADI (anahtarin kendisi degil; ornek: EVREN_API_KEY)",
    anahtar_degil_ad: "Bu kutuya anahtarin kendisi degil, onu tutan ortam degiskeninin ADI yazilir (EVREN ile baslar, ornek: EVREN_API_KEY). Anahtari yapistirdiysaniz kutu temizlendi ve kaydedilmedi; anahtari terminalde export EVREN_API_KEY='...' ile tanimlayin.",
    evren_hazir: "Hazir: adres tanimli, anahtar degiskeni bulundu.",
    adapter: "Adaptor",
    adaptor_sec: "Adaptor secin",
    kurulu_degil: "Kurulu olmayan adaptorler",
    kullanilamiyor: "Kullanilamiyor",
    model: "Model",
    ozel_model: "Diger (elle yaz)",
    ozel_model_adi: "Model adi",
    cli_varsayilani: "CLI varsayilani",
    effort: "Efor",
    modeldeki_efor: "Modelin icinde",
    kapali: "Kapali",
    max_rounds: "Azami tur sayisi",
    min_reviewers: "Asgari hakem sayisi",
    gate: "Kapi modu",
    manual: "Elle onay",
    auto: "Otomatik",
    report_language: "Rapor dili",
    ui_language: "Arayuz dili",
    keep_awake: "Panel calisirken bilgisayar uyumasin",
    acik: "Acik",
    uyanik_tutuluyor: "Panel calistigi icin bilgisayar uyku moduna gecmiyor (ekran kapanabilir).",
    uyanik_pil_dusuk: "Pil %{pil}: bilgisayarin uyumasina izin verildi. Sarj aleti takilinca engel geri gelir.",
    uyanik_desteklenmiyor: "Bu bilgisayarda uyku engellenemiyor: {neden}. Calisma surerken bilgisayari uyutmayin.",
    tr: "Turkce",
    en: "Ingilizce",
    ayarlar_kaydedildi: "Ayarlar kaydedildi",
    yukleniyor: "Yukleniyor...",
    calisma_yok: "Henuz calisma yok.",
    hakem_yok: "Henuz hakem yok. Baslamak icin bir hakem ekleyin.",
    bulunamadi: "Sayfa bulunamadi.",
    baglanti_hatasi: "Sunucudan yanit alinamadi.",
    oturum_yok: "Oturum anahtari bulunamadi: sayfayi terminalde yazan adresle yeniden acin (sunucu yeniden baslatildiysa adres degismistir).",
    origin: "Istek bu sayfadan gelmiyor gibi gorunuyor. Sayfayi terminaldeki adresle yeniden acin.",
    tekrar_dene: "Tekrar dene",
    durum: "Durum",
    tur: "Tur",
    guncelleme: "Guncelleme",
    hazirlik: "Hazirlik",
    kapida: "Karar kapisinda",
    karar_bekliyor: "Karar bekliyor",
    yazar_bilgisi: "Yazar bilgisi bekleniyor",
    brief_bekliyor: "Brief bekleniyor",
    kisaltma: "Kisaltma bekleniyor",
    son_kabul: "Son kabul",
    bitti: "Bitti",
    calisiyor: "Calisiyor",
    hata: "Hata",
    bilinmiyor: "Bilinmiyor",
    karar_kapisi: "Karar kapisi",
    plan: "Editorun plani",
    ask: "Kararinizi bekleyen maddeler",
    user_items: "Kendi maddeleriniz",
    madde: "Yeni madde",
    madde_yok: "Bu turda editor maddesi yok. Isterseniz kendi maddenizi ekleyin.",
    madde_ekle: "Kendi maddeni ekle",
    kaldir: "Maddeyi kaldir",
    action: "Yapilacak is",
    location: "Yer",
    title: "Baslik",
    severity: "Onem",
    kritik: "Kritik",
    major: "Onemli",
    minor: "Dusuk",
    note: "Not",
    author_input: "Yazar bilgisi",
    duplicate_of: "Tekrari olan kaydin kimligi",
    gerekce: "Gerekce",
    soru: "Yazara soru",
    kabul: "Kabul",
    ret: "Ret",
    kaydet: "Kaydet",
    kaydet_ve_devam: "Kaydet ve devam et",
    kaydediliyor: "Kaydediliyor...",
    kaydedildi: "Kararlar kaydedildi.",
    eski_sekme: "Bu sekmedeki tur bilgisi eski olabilir. Kararlari kaydetmeden once sayfayi yenileyin.",
    belgeler: "Calisma belgeleri",
    editor_md: "Editor raporu",
    ozet_md: "Ozet",
    gunluk_md: "Karar gunlugu",
    metin: "Metin",
    son_kabul_md: "Son kabul",
    arsivle: "Arsivle",
    arsivden_cikar: "Listeye geri al",
    sil: "Sil",
    arsiv: "Arsiv",
    cop_kutusu: "Cop kutusu",
    arsiv_bos: "Arsivde calisma yok.",
    cop_bos: "Cop kutusu bos.",
    geri_al: "Geri al",
    kalici_sil: "Kalici olarak sil",
    sil_soru: "\"{ad}\" cop kutusuna tasinsin mi? {gun} gun icinde geri alabilirsiniz; sonra kalici olarak silinir.",
    kalici_sil_soru: "\"{ad}\" kalici olarak silinsin mi? Bu geri alinamaz.",
    kalan_gun: "{gun} gun sonra kalici silinir",
    vazgec: "Vazgec",
    evet_sil: "Evet, cop kutusuna tasi",
    evet_kalici_sil: "Evet, kalici olarak sil",
    calisiyor_islem_yok: "Calisiyor; bitince arsivlenebilir ya da silinebilir.",
    ileri_ayarlar: "Ileri: ayarlar",
    geri: "Geri",
    adim_metin: "1. Metin ve gorev tanimi",
    adim_ayarlar: "2. Bu calismanin ayarlari",
    ayar_kaynagi_son: "Baslangic degerleri son calismanizdan geldi: {ad}. Degistirdikleriniz yalnizca bu calismayi etkiler.",
    ayar_kaynagi_genel: "Baslangic degerleri kurulumda yazilan ayarlardan geldi. Degistirdikleriniz yalnizca bu calismayi etkiler.",
    calisma_ayarlari: "Calismanin ayarlari",
    calisma_ayarlari_notu: "Bu ayarlar yalnizca bu calismayi etkiler.",
    ayarlar_kilitli: "Calisma su an calisiyor; ayarlar is bitince degistirilebilir.",
    calismaya_don: "Calismaya don",
    olustur_ve_baslat: "Calismayi olustur",
    sira_sizde: "Sira sizde",
    tamam: "Tamam",
    taslak_geri_yuklendi: "Bu sayfada kaydetmediginiz bir taslak vardi; geri yuklendi.",
    taslagi_at: "Taslagi at",
    kopyala: "Kopyala",
    kopyalandi: "Kopyalandi",
    kopyalanamadi: "Kopyalanamadi; metni secip elle kopyalayin",
    son_metin: "Son metin",
    belge_yok: "Bu belge henuz yok. Diger belgeler icin ustteki sekmeleri kullanin.",
    son_kabul_ver: "Son kabulu ver",
    dogrulama: "Dogrulama turu ac",
    brief_turu_ac: "Yeni brief ile tur ac",
    devam_et: "Devam et",
    bitir: "Bitir",
    aciklarla_bitir: "Acik kayitlarla bitir",
    is_gunlugu: "Is gunlugu",
    gunluk_bos: "Henuz gunluk kaydi yok.",
    is_calisiyor: "Arka planda calisiyor...",
    is_hata: "Is hatayla bitti",
    cikis_kodu: "Cikis kodu",
    ad: "Calisma adi",
    dosya: "Dosyadan yukle (.md, .txt, .tex)",
    uzanti: "Dosya bicimi",
    brief: "Brief",
    olcut: "Olcut",
    baslat: "Olusturunca ilk turu baslat",
    ilk_turu_baslat: "1. turu baslat",
    baslatiliyor: "Baslatiliyor...",
    bitiriliyor: "Bitiriliyor...",
    olustur: "Calisma olustur",
    olusturuluyor: "Olusturuluyor...",
    dosya_okunuyor: "Dosya okunuyor...",
    dosya_hatasi: "Dosya okunamadi.",
    uzanti_hatasi: "Bir .md, .txt ya da .tex dosyasi secin.",
    veri_onay_soru: "Bu satirlar korunan veri icermiyor ve secili saglayicilara gonderilebilir mi?",
    veri_onay: "Onayla ve yeniden gonder",
    gonderim_soru: "Metin, brief ve olcut yukaridaki saglayicilara gonderilsin mi? Bir tur kota harcar.",
    gonderim_onay: "Evet, gonder ve baslat",
  },
  en: {
    nasil: "How does it work?",
    rehber_giris: "The AI Panel uses your installed AI CLIs to review your text with several models and apply the changes you approve.",
    rehber_roller: "Roles",
    rehber_hakem: "Reviews the draft against the brief and rubric and reports findings.",
    rehber_editor: "Combines the reviewers' reports and proposes a revision plan.",
    rehber_revizor: "Applies the approved plan to the draft.",
    rehber_son_sinav: "When enabled, independently reviews the final draft without seeing earlier reports.",
    rehber_tur: "How does a round work?",
    rehber_tur_hakem: "Reviewers examine the draft without seeing each other's prompts or reports.",
    rehber_tur_editor: "The editor combines the findings and brings a plan to the decision gate.",
    rehber_tur_kapi: "In manual approval mode, accept, reject or edit items at the decision gate. You can add your own items too.",
    rehber_tur_revizor: "The reviser applies the accepted changes.",
    rehber_tur_durma: "The stopping rule is met when no open or new critical or major findings remain and any conflicting items have been decided. The round limit also bounds the review.",
    rehber_tur_son: "Read the final draft and any holdout report. In manual approval mode, you give final acceptance.",
    rehber_ilk_adimlar: "First steps",
    rehber_ilk_ayarlar: "In step 2, choose the roles and models for this work. They affect only this work; you can change them later from the Settings link on the work page.",
    rehber_ilk_calisma: "Add your text, fill in the brief and choose a rubric.",
    rehber_ilk_tur: "Start round 1 when creating the work or start it from the work page.",
    rehber_ilk_kapi: "Review the items at the decision gate and select Save and continue.",
    rehber_veri: "Isolation and data",
    rehber_veri_notu: "Each model call runs in a separate temporary directory and receives the content its role needs. That content goes to the selected providers. The panel asks for your approval before sending lines that match your data protection patterns.",
    rehber_kota: "Each round makes several model calls and uses your CLI subscription quotas.",
    calismalar: "Works",
    yeni_calisma: "New work",
    kurulum: "Configure roles to start a work.",
    ayarlar: "Settings",
    reviewers: "Reviewers",
    reviewer: "Reviewer",
    hakem_ekle: "Add reviewer",
    hakem_sil: "Remove reviewer",
    id: "Reviewer ID",
    hakem_kimlik_ornegi: "e.g. reviewer-claude",
    enabled: "Enabled",
    editor: "Editor",
    reviser: "Reviser",
    holdout: "Holdout reviewer",
    genel: "General",
    evren: "EVREN",
    evren_aciklama: "The panel connects to the EVREN API directly (no CLI in between). The key is not written here: put it in the environment variable below and start theaipanel ui from that shell. The model list comes from EVREN while the key is set.",
    base_url: "Connection address (starts with https)",
    api_key_env: "NAME of the environment variable holding the key (not the key itself; e.g. EVREN_API_KEY)",
    anahtar_degil_ad: "This box takes the NAME of the environment variable holding the key, not the key itself (starts with EVREN, e.g. EVREN_API_KEY). If you pasted the key, the box was cleared and nothing was saved; set the key in the terminal with export EVREN_API_KEY='...'.",
    evren_hazir: "Ready: the address is set and the key variable was found.",
    adapter: "Adapter",
    adaptor_sec: "Select an adapter",
    kurulu_degil: "Adapters that are not installed",
    kullanilamiyor: "Unavailable",
    model: "Model",
    ozel_model: "Other (enter manually)",
    ozel_model_adi: "Model name",
    cli_varsayilani: "CLI default",
    effort: "Effort",
    modeldeki_efor: "Built into the model",
    kapali: "Off",
    max_rounds: "Maximum rounds",
    min_reviewers: "Minimum reviewers",
    gate: "Gate mode",
    manual: "Manual approval",
    auto: "Automatic",
    report_language: "Report language",
    ui_language: "Interface language",
    keep_awake: "Keep the computer awake while the panel works",
    acik: "On",
    uyanik_tutuluyor: "The computer will not sleep while the panel works (the screen may turn off).",
    uyanik_pil_dusuk: "Battery at {pil}%: the computer may sleep. Plug in the charger to keep it awake again.",
    uyanik_desteklenmiyor: "Sleep cannot be blocked on this computer: {neden}. Do not let it sleep during the work.",
    tr: "Turkish",
    en: "English",
    ayarlar_kaydedildi: "Settings saved",
    yukleniyor: "Loading...",
    calisma_yok: "No works yet.",
    hakem_yok: "No reviewers yet. Add a reviewer to get started.",
    bulunamadi: "Page not found.",
    baglanti_hatasi: "No response from the server.",
    oturum_yok: "No session key was found. Reopen the page using the address shown in the terminal. The address changed if the server was restarted.",
    origin: "The request does not appear to come from this page. Reopen the page using the address shown in the terminal.",
    tekrar_dene: "Try again",
    durum: "Status",
    tur: "Round",
    guncelleme: "Updated",
    hazirlik: "Preparing",
    kapida: "At the decision gate",
    karar_bekliyor: "Awaiting a decision",
    yazar_bilgisi: "Awaiting author input",
    brief_bekliyor: "Awaiting brief review",
    kisaltma: "Awaiting shortening",
    son_kabul: "Final acceptance",
    bitti: "Finished",
    calisiyor: "Running",
    hata: "Failed",
    bilinmiyor: "Unknown",
    karar_kapisi: "Decision gate",
    plan: "Editor's plan",
    ask: "Items awaiting your decision",
    user_items: "Your own items",
    madde: "New item",
    madde_yok: "No editor items this round. You can add your own.",
    madde_ekle: "Add your own item",
    kaldir: "Remove item",
    action: "Action",
    location: "Location",
    title: "Title",
    severity: "Severity",
    kritik: "Critical",
    major: "Major",
    minor: "Minor",
    note: "Note",
    author_input: "Author input",
    duplicate_of: "ID of duplicated item",
    gerekce: "Rationale",
    soru: "Question for the author",
    kabul: "Accept",
    ret: "Reject",
    kaydet: "Save",
    kaydet_ve_devam: "Save and continue",
    kaydediliyor: "Saving...",
    kaydedildi: "Decisions saved.",
    eski_sekme: "This tab may show an older round. Reload the page before saving decisions.",
    belgeler: "Work documents",
    editor_md: "Editor's report",
    ozet_md: "Summary",
    gunluk_md: "Decision log",
    metin: "Draft",
    son_kabul_md: "Final acceptance",
    arsivle: "Archive",
    arsivden_cikar: "Back to the list",
    sil: "Delete",
    arsiv: "Archive",
    cop_kutusu: "Trash",
    arsiv_bos: "No archived works.",
    cop_bos: "The trash is empty.",
    geri_al: "Restore",
    kalici_sil: "Delete for good",
    sil_soru: "Move \"{ad}\" to the trash? You can restore it for {gun} days; then it is deleted for good.",
    kalici_sil_soru: "Delete \"{ad}\" for good? This cannot be undone.",
    kalan_gun: "deleted for good in {gun} days",
    vazgec: "Cancel",
    evet_sil: "Yes, move to the trash",
    evet_kalici_sil: "Yes, delete for good",
    calisiyor_islem_yok: "Running; you can archive or delete it when it stops.",
    ileri_ayarlar: "Next: settings",
    geri: "Back",
    adim_metin: "1. Text and brief",
    adim_ayarlar: "2. Settings for this work",
    ayar_kaynagi_son: "Starting values come from your last work: {ad}. Changes affect only this work.",
    ayar_kaynagi_genel: "Starting values come from the settings written at setup. Changes affect only this work.",
    calisma_ayarlari: "Work settings",
    calisma_ayarlari_notu: "These settings affect only this work.",
    ayarlar_kilitli: "The work is running; you can change its settings when it stops.",
    calismaya_don: "Back to the work",
    olustur_ve_baslat: "Create the work",
    sira_sizde: "Your turn",
    tamam: "OK",
    taslak_geri_yuklendi: "You had an unsaved draft on this page; it was restored.",
    taslagi_at: "Discard the draft",
    kopyala: "Copy",
    kopyalandi: "Copied",
    kopyalanamadi: "Could not copy; select the text and copy it by hand",
    son_metin: "Final text",
    belge_yok: "This document is not available yet. Use the tabs above to open other documents.",
    son_kabul_ver: "Give final acceptance",
    dogrulama: "Start a verification round",
    brief_turu_ac: "Start a round with the new brief",
    devam_et: "Continue",
    bitir: "Finish",
    aciklarla_bitir: "Finish with open items",
    is_gunlugu: "Job log",
    gunluk_bos: "No log entries yet.",
    is_calisiyor: "Running in the background...",
    is_hata: "Job failed",
    cikis_kodu: "Exit code",
    ad: "Work name",
    dosya: "Load from a file (.md, .txt, .tex)",
    uzanti: "File format",
    brief: "Brief",
    olcut: "Rubric",
    baslat: "Start the first round on creation",
    ilk_turu_baslat: "Start round 1",
    baslatiliyor: "Starting...",
    bitiriliyor: "Finishing...",
    olustur: "Create work",
    olusturuluyor: "Creating...",
    dosya_okunuyor: "Reading file...",
    dosya_hatasi: "The file could not be read.",
    uzanti_hatasi: "Choose a .md, .txt or .tex file.",
    veri_onay_soru: "Are these lines free of protected data and safe to send to the selected providers?",
    veri_onay: "Confirm and resend",
    gonderim_soru: "Send the text, brief and rubric to the providers above? A round uses quota.",
    gonderim_onay: "Yes, send and start",
  },
};

const kok = document.getElementById("uygulama");
const anaBaglanti = document.getElementById("calismalar-baglanti");
const yeniBaglanti = document.getElementById("yeni-baglanti");
const durumlar = [
  "hazirlik", "kapida", "karar_bekliyor", "yazar_bilgisi", "brief_bekliyor",
  "kisaltma", "son_kabul", "bitti", "calisiyor", "hata", "bilinmiyor",
];
const onemler = ["kritik", "major", "minor"];
const uzantilar = ["md", "txt", "tex"];
let dil = "tr";
let belirtec;
let etkinSayfa;

function yazi(anahtar) {
  return T[dil][anahtar];
}

function oge(tur, metin, sinif) {
  const dugum = document.createElement(tur);
  if (metin != null) dugum.textContent = metin;
  if (sinif) dugum.className = sinif;
  return dugum;
}

function dugme(anahtar, eylem, sinif) {
  const sonuc = oge("button", yazi(anahtar), sinif);
  sonuc.type = "button";
  if (eylem) sonuc.addEventListener("click", eylem);
  return sonuc;
}

function dugmeBekliyor(tus, anahtar) {
  const onceki = tus.textContent;
  tus.textContent = yazi(anahtar);
  tus.setAttribute("aria-busy", "true");
  return () => {
    tus.textContent = onceki;
    tus.removeAttribute("aria-busy");
  };
}

function baglanti(metin, hedef, sinif) {
  const sonuc = oge("a", metin, sinif);
  sonuc.href = hedef;
  return sonuc;
}

function bildirim(rol = "alert") {
  const sonuc = oge("p", null, rol === "alert" ? "hata" : "bildirim");
  sonuc.setAttribute("role", rol);
  return sonuc;
}

// Kaydedilmemiş taslaklar tarayıcıda (localStorage) tutulur: sayfadan ayrılınca ya da sekme kapanınca kaybolmaz.
const TASLAK_ONEKI = "theaipanel-taslak:";
const kirliTaslaklar = new Set();

function taslakOku(anahtar) {
  try {
    const ham = localStorage.getItem(TASLAK_ONEKI + anahtar);
    return ham ? JSON.parse(ham) : null;
  } catch {
    return null;
  }
}

function taslakYaz(anahtar, veri) {
  kirliTaslaklar.add(anahtar);
  try {
    localStorage.setItem(TASLAK_ONEKI + anahtar, JSON.stringify(veri));
  } catch {
    // Depolama kapalı ya da dolu: taslak yalnızca sayfada kalır; sekme kapanırken tarayıcı uyarır.
  }
}

function taslakSil(anahtar) {
  kirliTaslaklar.delete(anahtar);
  try {
    localStorage.removeItem(TASLAK_ONEKI + anahtar);
  } catch {
    // yok sayılır
  }
}

// Sekme kapatılırken kaydedilmemiş bir şey varsa tarayıcının kendi uyarısı çıkar (tarayıcılar özel metne izin vermez).
window.addEventListener("beforeunload", (olay) => {
  if (!kirliTaslaklar.size) return;
  olay.preventDefault();
  olay.returnValue = "";
});

async function istek(url, {method = "GET", body, signal} = {}) {
  const headers = {"X-Theaipanel-Belirtec": belirtec};
  const secenekler = {method, headers, credentials: "omit", mode: "same-origin", signal};
  if (method === "POST" || method === "PUT") {
    headers["Content-Type"] = "application/json";
    secenekler.body = JSON.stringify(body ?? {});
  }
  const yanit = await fetch(url, secenekler).catch((hata) => {
    if (hata.name === "AbortError") throw hata;
    throw new Error(yazi("baglanti_hatasi"));
  });
  const veri = await yanit.json().catch(() => null);
  if (!yanit.ok || !veri) {
    const kod = veri?.kod;
    const oturumHatasi = yanit.status === 403 && (kod === "oturum_yok" || kod === "origin");
    const mesaj = oturumHatasi ? yazi(kod) : veri?.hata || yazi("baglanti_hatasi");
    throw Object.assign(new Error(mesaj), {
      durum: yanit.status, kod, satirlar: veri?.satirlar, alan: veri?.alan, alicilar: veri?.alicilar,
    });
  }
  return veri;
}

function calismaYolu(ad) {
  return "#/calisma/" + encodeURIComponent(ad);
}

function durumAnahtari(durum) {
  return durumlar.includes(durum) ? durum : "bilinmiyor";
}

function durumRozeti(durum) {
  const anahtar = durumAnahtari(durum);
  return oge("span", yazi(anahtar), "rozet durum-" + anahtar);
}

function turBilgisi({tur, max_tur}) {
  return yazi("tur") + " " + (tur ?? "—") + " / " + (max_tur ?? "—");
}

function tarih(iso) {
  const tarih = new Date(iso);
  if (!iso || Number.isNaN(tarih.getTime())) return oge("span", "—");
  const bicim = new Intl.DateTimeFormat(dil, {dateStyle: "medium", timeStyle: "short"});
  const sonuc = oge("time", bicim.format(tarih));
  sonuc.dateTime = iso;
  return sonuc;
}

function nasilSayfasi() {
  const sayfa = oge("div");
  const giris = oge("p", yazi("rehber_giris"), "rehber-giris");
  const icerik = oge("div", null, "rehber-icerigi");
  const roller = oge("dl");
  for (const [rol, aciklama] of [
    ["reviewer", "rehber_hakem"], ["editor", "rehber_editor"],
    ["reviser", "rehber_revizor"], ["holdout", "rehber_son_sinav"],
  ]) {
    roller.append(oge("dt", yazi(rol)), oge("dd", yazi(aciklama)));
  }

  const tur = oge("ol");
  for (const adim of [
    "rehber_tur_hakem", "rehber_tur_editor", "rehber_tur_kapi",
    "rehber_tur_revizor", "rehber_tur_durma", "rehber_tur_son",
  ]) {
    tur.append(oge("li", yazi(adim)));
  }

  const ilkAdimlar = oge("ol");
  const calisma = oge("li");
  calisma.append(baglanti(yazi("yeni_calisma"), "#/yeni"), " — ", yazi("rehber_ilk_calisma"));
  const ayarlar = oge("li", yazi("ayarlar") + " — " + yazi("rehber_ilk_ayarlar"));
  ilkAdimlar.append(calisma, ayarlar,
    oge("li", yazi("rehber_ilk_tur")), oge("li", yazi("rehber_ilk_kapi")));
  const baslangic = oge("div");
  baslangic.append(ilkAdimlar, baglanti(yazi("yeni_calisma"), "#/yeni", "birincil"));

  for (const [baslik, govde] of [
    ["rehber_roller", roller], ["rehber_tur", tur], ["rehber_ilk_adimlar", baslangic],
    ["rehber_veri", oge("p", yazi("rehber_veri_notu"))],
  ]) {
    const bolum = oge("section", null, "panel");
    bolum.append(oge("h2", yazi(baslik)), govde);
    icerik.append(bolum);
  }
  icerik.append(oge("p", yazi("rehber_kota"), "uyari"));
  sayfa.append(oge("h1", yazi("nasil")), giris, icerik);
  return sayfa;
}

async function listeSayfasi(signal, rolTanimli) {
  const {calismalar} = await istek("/api/calismalar", {signal});
  const ust = oge("div", null, "sayfa-ustu");
  const yeni = baglanti(yazi("yeni_calisma"), "#/yeni", "birincil");
  ust.append(oge("h1", yazi("calismalar")));
  if (calismalar.length) ust.append(yeni);
  const sayfa = document.createDocumentFragment();
  sayfa.append(ust);
  const altBaglantilar = oge("p", null, "ikincil-metin alt-baglantilar");
  altBaglantilar.append(baglanti(yazi("arsiv"), "#/arsiv"), " · ", baglanti(yazi("cop_kutusu"), "#/cop"), " · ",
    baglanti(yazi("nasil"), "#/nasil"));
  if (!calismalar.length) {
    sayfa.append(oge("p", yazi("calisma_yok"), "bos"), yeni, altBaglantilar);
    return sayfa;
  }
  const hataKutusu = bildirim();
  const liste = oge("ul", null, "calisma-listesi");
  for (const calisma of calismalar) {
    const satir = oge("li", null, "calisma-satiri");
    const ad = baglanti(calisma.ad, calismaYolu(calisma.ad));
    const guncelleme = oge("span", yazi("guncelleme") + " ", "ikincil-metin");
    guncelleme.append(tarih(calisma.guncelleme));
    satir.append(ad, durumRozeti(calisma.durum), oge("span", turBilgisi(calisma)), guncelleme);
    satir.append(calismaEylemleri(calisma, hataKutusu));
    liste.append(satir);
  }
  sayfa.append(hataKutusu, liste, altBaglantilar);
  return sayfa;
}

// Arşivle ve sil: çalışan iş için düğmeler kapalıdır (sunucu da reddeder). Silme önce onay penceresi açar.
function calismaEylemleri(calisma, hataKutusu) {
  const kutu = oge("span", null, "satir-eylemleri");
  const calisiyor = calisma.durum === "calisiyor";
  const api = "/api/calisma/" + encodeURIComponent(calisma.ad);
  const arsivTus = dugme("arsivle", () => islemYap(arsivTus, () => istek(api + "/arsivle", {method: "POST"})));
  const silTus = dugme("sil", async () => {
    const tamam = await onayPenceresi(yazi("sil_soru").replace("{ad}", calisma.ad).replace("{gun}", "30"),
      [["evet_sil", "tehlike"], ["vazgec"]]);
    if (tamam === "evet_sil") {
      await islemYap(silTus, () => istek(api + "/sil", {method: "POST", body: {onay: true}}));
    }
  }, "tehlike-ikincil");
  for (const tus of [arsivTus, silTus]) {
    tus.disabled = calisiyor;
    if (calisiyor) tus.title = yazi("calisiyor_islem_yok");
  }
  async function islemYap(tus, eylem) {
    tus.disabled = true;
    hataKutusu.textContent = "";
    try {
      await eylem();
      sayfayiAc();
    } catch (hata) {
      hataKutusu.textContent = hata.message;
      tus.disabled = false;
    }
  }
  kutu.append(arsivTus, silTus);
  return kutu;
}

async function arsivSayfasi(signal) {
  const {calismalar} = await istek("/api/arsiv", {signal});
  const sayfa = oge("div");
  const hataKutusu = bildirim();
  sayfa.append(oge("h1", yazi("arsiv")), hataKutusu);
  if (!calismalar.length) sayfa.append(oge("p", yazi("arsiv_bos"), "bos"));
  const liste = oge("ul", null, "calisma-listesi");
  for (const calisma of calismalar) {
    const satir = oge("li", null, "calisma-satiri");
    const tus = dugme("arsivden_cikar", async () => {
      tus.disabled = true;
      try {
        await istek("/api/calisma/" + encodeURIComponent(calisma.ad) + "/arsivden-cikar", {method: "POST"});
        sayfayiAc();
      } catch (hata) {
        hataKutusu.textContent = hata.message;
        tus.disabled = false;
      }
    });
    satir.append(baglanti(calisma.ad, calismaYolu(calisma.ad)), durumRozeti(calisma.durum), tus);
    liste.append(satir);
  }
  sayfa.append(liste, baglanti(yazi("calismalar"), "#/"));
  return sayfa;
}

async function copSayfasi(signal) {
  const {cop, gun} = await istek("/api/cop", {signal});
  const sayfa = oge("div");
  const hataKutusu = bildirim();
  sayfa.append(oge("h1", yazi("cop_kutusu")), hataKutusu);
  if (!cop.length) sayfa.append(oge("p", yazi("cop_bos"), "bos"));
  const liste = oge("ul", null, "calisma-listesi");
  for (const oge_ of cop) {
    const satir = oge("li", null, "calisma-satiri");
    const api = "/api/cop/" + encodeURIComponent(oge_.cop_ad);
    async function yap(tus, eylem) {
      tus.disabled = true;
      try {
        await eylem();
        sayfayiAc();
      } catch (hata) {
        hataKutusu.textContent = hata.message;
        tus.disabled = false;
      }
    }
    const geriTus = dugme("geri_al", () => yap(geriTus, () => istek(api + "/geri-al", {method: "POST"})), "birincil");
    const silTus = dugme("kalici_sil", async () => {
      const secim = await onayPenceresi(yazi("kalici_sil_soru").replace("{ad}", oge_.ad),
        [["evet_kalici_sil", "tehlike"], ["vazgec"]]);
      if (secim === "evet_kalici_sil") {
        await yap(silTus, () => istek(api + "/kalici-sil", {method: "POST", body: {onay: true}}));
      }
    }, "tehlike-ikincil");
    satir.append(oge("strong", oge_.ad), oge("span", yazi("kalan_gun").replace("{gun}", oge_.kalan_gun ?? gun),
      "ikincil-metin"), geriTus, silTus);
    liste.append(satir);
  }
  sayfa.append(liste, baglanti(yazi("calismalar"), "#/"));
  return sayfa;
}

// Kullanıcıdan karar isteyen açılır pencere (modal). Seçilen düğmenin anahtarını döndürür; Esc: null.
function onayPenceresi(mesaj, secenekler, baslik) {
  return new Promise((coz) => {
    const onceki = document.activeElement;
    const arka = oge("div", null, "pencere-arkasi");
    const pencere = oge("div", null, "pencere");
    pencere.setAttribute("role", "dialog");
    pencere.setAttribute("aria-modal", "true");
    const metin = oge("p", mesaj, "pencere-metni");
    metin.id = "pencere-metni";
    pencere.setAttribute("aria-describedby", metin.id);
    if (baslik) {
      const h = oge("h2", baslik);
      h.id = "pencere-basligi";
      pencere.setAttribute("aria-labelledby", h.id);
      pencere.append(h);
    }
    const tuslar = oge("div", null, "eylemler");
    const dugmeler = secenekler.map(([anahtar, sinif], sira) => dugme(anahtar, () => bitir(anahtar),
      sinif ?? (sira === 0 ? "birincil" : null)));
    tuslar.append(...dugmeler);
    pencere.append(metin, tuslar);
    arka.append(pencere);
    function bitir(sonuc) {
      document.removeEventListener("keydown", tus, true);
      arka.remove();
      onceki?.focus?.();
      coz(sonuc);
    }
    function tus(olay) {
      if (olay.key === "Escape") {
        olay.preventDefault();
        bitir(null);
      } else if (olay.key === "Tab") {         // odak pencerede kalır
        const i = dugmeler.indexOf(document.activeElement);
        const sonraki = olay.shiftKey ? (i <= 0 ? dugmeler.length - 1 : i - 1) : (i + 1) % dugmeler.length;
        olay.preventDefault();
        dugmeler[sonraki].focus();
      }
    }
    document.addEventListener("keydown", tus, true);
    document.body.append(arka);
    dugmeler[0].focus();
  });
}

// Markdown ve model çıktıları yalnızca metin düğümlerine yazılır.
const SATIR_ICI = /\\([\\`*_\[\]|])|!?\[[^\]\n]*\]\([^\n]*?\)|(`+)([^\n]*?)\2|\*\*(.+?)\*\*|__(.+?)__|\*([^*]+)\*|(?:^|(?<=\W))_([^_]+)_(?!\w)/g;
const BASLIK = /^ {0,3}(#{1,6})\s+(.*)$/;
const CIT = /^ {0,3}(`{3,}|~{3,}).*$/;
const LISTE = /^(\s*)([-+*]|\d+\.)\s+(.*)$/;
const ALINTI = /^ {0,3}>[ \t]?(.*)$/;
const AYRAC = /^ {0,3}(?:-{3,}|\*{3,}|_{3,})\s*$/;

function satirIci(hedef, metin) {
  let son = 0;
  for (const eslesme of metin.matchAll(SATIR_ICI)) {
    const [parca, kacis, kodSiniri, kod, kalinYildiz, kalinAlt, italikYildiz, italikAlt] = eslesme;
    hedef.append(metin.slice(son, eslesme.index));
    if (kacis) hedef.append(kacis);
    else if (kodSiniri) hedef.append(oge("code", kod));
    else if (kalinYildiz || kalinAlt) hedef.append(oge("strong", kalinYildiz ?? kalinAlt));
    else if (italikYildiz || italikAlt) hedef.append(oge("em", italikYildiz ?? italikAlt));
    else hedef.append(parca);
    son = eslesme.index + parca.length;
  }
  hedef.append(metin.slice(son));
  return hedef;
}

function hucreler(satir) {
  return satir.trim().replace(/^\||(?<!\\)\|$/g, "").split(/(?<!\\)\|/).map((hucre) => hucre.trim());
}

function tabloBaslangici(satir, ayrac) {
  if (!satir.includes("|") || !ayrac) return false;
  const sutunlar = hucreler(ayrac);
  return hucreler(satir).length === sutunlar.length && sutunlar.every((hucre) => /^:?-{3,}:?$/.test(hucre));
}

function tablo(satirlar, i, hedef) {
  const kutu = oge("div", null, "tablo-kutusu");
  const tablo = oge("table");
  const bas = oge("thead");
  const govde = oge("tbody");
  const basliklar = hucreler(satirlar[i]);
  function satir(hucreDizisi, baslik) {
    const tr = oge("tr");
    for (const metin of hucreDizisi) {
      const hucre = satirIci(oge(baslik ? "th" : "td"), metin);
      if (baslik) hucre.scope = "col";
      tr.append(hucre);
    }
    return tr;
  }
  bas.append(satir(basliklar, true));
  i += 2;
  while (satirlar[i]?.includes("|")) {
    const degerler = hucreler(satirlar[i]);
    govde.append(satir(basliklar.map((_, sutun) => degerler[sutun] ?? ""), false));
    i++;
  }
  tablo.append(bas, govde);
  kutu.append(tablo);
  hedef.append(kutu);
  return i;
}

function listeOku(satirlar, i, hedef) {
  const yigin = [];
  while (i < satirlar.length) {
    const eslesme = satirlar[i].match(LISTE);
    if (!eslesme) break;
    const [, bosluk, isaret, metin] = eslesme;
    const girinti = bosluk.replace(/\t/g, "    ").length;
    const sirali = isaret.endsWith(".");
    while (yigin.length && yigin.at(-1).girinti > girinti) yigin.pop();
    const onceki = yigin.at(-1);
    if (!onceki || onceki.girinti < girinti || onceki.sirali !== sirali) {
      const liste = oge(sirali ? "ol" : "ul");
      if (sirali) liste.start = Number.parseInt(isaret, 10);
      if (onceki?.girinti === girinti) yigin.pop();
      (yigin.at(-1)?.madde ?? hedef).append(liste);
      yigin.push({girinti, sirali, liste});
    }
    const duzey = yigin.at(-1);
    duzey.madde = satirIci(oge("li"), metin);
    duzey.liste.append(duzey.madde);
    i++;
  }
  return i;
}

function markdown(metin) {
  if (!metin) return oge("p", yazi("belge_yok"), "bos");
  const govde = oge("div", null, "markdown");
  const satirlar = metin.split(/\r\n?|\n/);
  let i = 0;
  while (i < satirlar.length) {
    const satir = satirlar[i];
    const baslik = satir.match(BASLIK);
    const cit = satir.match(CIT);
    if (!satir.trim()) {
      i++;
    } else if (cit) {
      const kod = [];
      const kapanis = new RegExp("^ {0,3}" + cit[1][0] + "{" + cit[1].length + ",}\\s*$");
      while (++i < satirlar.length && !kapanis.test(satirlar[i])) kod.push(satirlar[i]);
      const pre = oge("pre");
      pre.append(oge("code", kod.join("\n")));
      govde.append(pre);
      i++;
    } else if (baslik) {
      const seviye = Math.min(baslik[1].length + 1, 6);
      govde.append(satirIci(oge("h" + seviye), baslik[2].replace(/\s+#+\s*$/, "")));
      i++;
    } else if (tabloBaslangici(satir, satirlar[i + 1])) {
      i = tablo(satirlar, i, govde);
    } else if (LISTE.test(satir)) {
      i = listeOku(satirlar, i, govde);
    } else if (ALINTI.test(satir)) {
      const alinti = oge("blockquote");
      while (i < satirlar.length) {
        const eslesme = satirlar[i].match(ALINTI);
        if (!eslesme) break;
        if (eslesme[1]) alinti.append(satirIci(oge("p"), eslesme[1]));
        i++;
      }
      govde.append(alinti);
    } else if (AYRAC.test(satir)) {
      govde.append(oge("hr"));
      i++;
    } else {
      const paragraf = [satir];
      while (++i < satirlar.length) {
        const siradaki = satirlar[i];
        if (!siradaki.trim() || CIT.test(siradaki) || BASLIK.test(siradaki) || LISTE.test(siradaki) ||
            ALINTI.test(siradaki) || AYRAC.test(siradaki) || tabloBaslangici(siradaki, satirlar[i + 1])) break;
        paragraf.push(siradaki);
      }
      govde.append(satirIci(oge("p"), paragraf.join(" ")));
    }
  }
  return govde;
}

function sekmeler(veri, secili, degisti) {
  const bolum = oge("section", null, "panel belgeler");
  const cubuk = oge("div", null, "sekmeler");
  cubuk.setAttribute("role", "tablist");
  cubuk.setAttribute("aria-label", yazi("belgeler"));
  // Seçili sekmenin ham Markdown metnini panoya kopyalar.
  const kopyaDurumu = oge("span", null, "ikincil-metin");
  kopyaDurumu.setAttribute("role", "status");
  const kopyaTus = dugme("kopyala", async () => {
    const tamam = await panoyaKopyala(veri[secili] ?? "");
    kopyaDurumu.textContent = yazi(tamam ? "kopyalandi" : "kopyalanamadi");
    setTimeout(() => { kopyaDurumu.textContent = ""; }, 2500);
  }, "kopyala-dugmesi");
  const arac = oge("div", null, "belge-araclari");
  arac.append(kopyaTus, kopyaDurumu);
  const icerik = oge("div", null, "sekme-icerigi");
  icerik.id = "belge-icerigi";
  icerik.tabIndex = 0;
  icerik.setAttribute("role", "tabpanel");
  const tuslar = ["editor_md", "ozet_md", "metin", "son_kabul_md", "gunluk_md"].map((anahtar) => {
    const tus = dugme(anahtar, () => sec(anahtar));
    tus.id = "belge-" + anahtar;
    tus.setAttribute("role", "tab");
    tus.setAttribute("aria-controls", icerik.id);
    tus.dataset.belge = anahtar;
    return tus;
  });

  function sec(anahtar) {
    secili = anahtar;
    kopyaTus.disabled = !veri[anahtar];
    kopyaDurumu.textContent = "";
    for (const tus of tuslar) {
      const etkin = tus.dataset.belge === anahtar;
      tus.setAttribute("aria-selected", String(etkin));
      tus.tabIndex = etkin ? 0 : -1;
    }
    icerik.setAttribute("aria-labelledby", "belge-" + anahtar);
    icerik.replaceChildren(markdown(veri[anahtar]));
    if (anahtar === "metin" && veri.son_metin && veri.son_metin !== veri.metin) {
      const son = oge("details", null, "son-metin");
      son.append(oge("summary", yazi("son_metin")), oge("pre", veri.son_metin));
      icerik.append(son);
    }
    degisti(anahtar);
  }

  cubuk.addEventListener("keydown", (olay) => {
    const i = tuslar.indexOf(olay.target);
    if (i < 0) return;
    const son = tuslar.length - 1;
    const hedef = {ArrowLeft: (i + son) % tuslar.length, ArrowRight: (i + 1) % tuslar.length, Home: 0, End: son};
    if (!Object.hasOwn(hedef, olay.key)) return;
    olay.preventDefault();
    const tus = tuslar[hedef[olay.key]];
    sec(tus.dataset.belge);
    tus.focus();
  });
  cubuk.append(...tuslar);
  bolum.append(cubuk, arac, icerik);
  sec(secili);
  return bolum;
}

async function panoyaKopyala(metin) {
  try {
    await navigator.clipboard.writeText(metin);
    return true;
  } catch {
    const alan = oge("textarea");
    alan.value = metin;
    alan.setAttribute("readonly", "");
    alan.style.position = "fixed";
    alan.style.opacity = "0";
    document.body.append(alan);
    alan.select();
    let tamam = false;
    try {
      tamam = document.execCommand("copy");
    } catch {
      tamam = false;
    }
    alan.remove();
    return tamam;
  }
}

function alan(anahtar, kontrol, sinif) {
  const etiket = oge("label", null, sinif);
  etiket.append(oge("span", yazi(anahtar)), kontrol);
  kontrol.name = anahtar;
  return etiket;
}

function secici(degerler, deger, etiketle = (v) => v) {
  const giris = oge("select");
  for (const v of degerler) {
    const secenek = oge("option", etiketle(v));
    secenek.value = v;
    giris.append(secenek);
  }
  if (deger != null) giris.value = deger;
  return giris;
}

function olcutSecici(olcutler) {
  const varsayilan = dil === "en" ? "general" : "genel";
  const olcut = secici(olcutler, olcutler.includes(varsayilan) ? varsayilan : olcutler[0]);
  olcut.required = true;
  return olcut;
}

const PLAN_ALANLARI = ["decision", "action", "location", "severity", "note", "author_input", "duplicate_of"];
const KULLANICI_ALANLARI = ["action", "location", "title", "severity", "note"];

function kararKarti(madde, kaldir) {
  const kart = oge("article", null, "madde");
  const bas = oge("header", null, "madde-ustu");
  const baslik = oge("h4", madde.title || madde.id || madde.ledger_id || yazi("madde"));
  const rozet = oge("span", null, "rozet");
  bas.append(baslik, rozet);
  kart.append(bas);
  for (const [anahtar, metin] of [["gerekce", madde.rationale], ["soru", madde.author_question]]) {
    if (metin) {
      const aciklama = oge("p", null, "madde-aciklamasi");
      aciklama.append(oge("strong", yazi(anahtar) + " "), metin);
      kart.append(aciklama);
    }
  }

  const alanlar = oge("div", null, "madde-alanlari");
  function bagla(anahtar, giris, sinif, degisti = () => {}) {
    giris.addEventListener("input", () => {
      madde[anahtar] = giris.value;
      degisti();
    });
    alanlar.append(alan(anahtar, giris, sinif));
    return giris;
  }
  function metinGirisi(anahtar, cokSatirli, sinif, degisti) {
    const giris = oge(cokSatirli ? "textarea" : "input");
    if (cokSatirli) giris.rows = 2;
    giris.value = madde[anahtar] ?? "";
    return bagla(anahtar, giris, sinif, degisti);
  }
  if (kaldir) metinGirisi("title", false, "tam-genislik", () => {
    baslik.textContent = madde.title || yazi("madde");
  });
  const action = metinGirisi("action", true, "tam-genislik");
  action.required = Boolean(kaldir);
  metinGirisi("location", false);
  const secenekler = onemler.includes(madde.severity) ? onemler : ["", ...onemler];
  const onem = secici(secenekler, madde.severity ?? "", (v) => v ? yazi(v) : "—");
  function onemGoster() {
    rozet.textContent = onem.value ? yazi(onem.value) : "—";
    rozet.className = "rozet onem-" + onem.value;
  }
  bagla("severity", onem, null, onemGoster);
  onemGoster();
  metinGirisi("note", true, "tam-genislik");
  kart.append(alanlar);

  const eylemler = oge("div", null, "eylemler");
  if (kaldir) {
    eylemler.append(dugme("kaldir", kaldir));
  } else {
    eylemler.classList.add("karar-secimi");
    metinGirisi("author_input", true, "tam-genislik");
    const tekrar = metinGirisi("duplicate_of", false, "tam-genislik", secimiGoster);
    const kabul = dugme("kabul", () => kararVer("kabul"));
    const ret = dugme("ret", () => kararVer("ret"));
    function secimiGoster() {
      if (tekrar.value.trim()) madde.decision = null;
      kart.dataset.karar = madde.decision ?? "";
      kabul.setAttribute("aria-pressed", String(madde.decision === "kabul"));
      ret.setAttribute("aria-pressed", String(madde.decision === "ret"));
    }
    function kararVer(karar) {
      madde.decision = karar;
      if (tekrar.value) madde.duplicate_of = tekrar.value = "";
      secimiGoster();
    }
    secimiGoster();
    eylemler.append(kabul, ret);
  }
  kart.append(eylemler);
  return kart;
}

function raporGerekceleri(metin) {
  // Plan maddelerinin gerekçesi karar dosyasında değil, editör raporunda bulunur.
  const gerekceler = new Map();
  let kimlik;
  for (const satir of (metin ?? "").split(/\r?\n/)) {
    if (BASLIK.test(satir)) kimlik = satir.match(/^### (P-\d+) · I-\d+\b/)?.[1];
    const eslesme = satir.match(/^- \*\*(?:Gerek[cç]e|Rationale):\*\*\s+(.+)$/);
    if (kimlik && eslesme && eslesme[1] !== "—") gerekceler.set(kimlik, eslesme[1]);
  }
  return gerekceler;
}

function kararFormu(kararlar, rapor, kaydet, iseBasla, aciklarlaBitir, taslakAdi) {
  let belge;
  const gerekceler = raporGerekceleri(rapor);
  const form = oge("form", null, "panel kararlar");
  const alanlar = oge("fieldset");
  const kartlar = oge("div", null, "kartlar");
  const hataKutusu = bildirim();
  const durumKutusu = bildirim("status");
  const bildirimler = oge("div", null, "ust-bildirimler");
  bildirimler.append(hataKutusu, durumKutusu);
  const kaydetTus = dugme("kaydet");
  const devamTus = dugme("kaydet_ve_devam", null, "birincil");
  kaydetTus.type = devamTus.type = "submit";
  const bitirTus = aciklarlaBitir && dugme("aciklarla_bitir", () => {
    durumKutusu.textContent = "";
    return eylemCalistir(alanlar, hataKutusu, bitirTus, "bitiriliyor", () => iseBasla("bitir"));
  });

  function kartlariGoster(veri, taslak) {
    belge = {
      round: veri.round,
      plan: (veri.plan ?? []).map((madde) => ({...madde, rationale: madde.rationale ?? gerekceler.get(madde.id)})),
      ask: (veri.ask ?? []).map((madde) => ({...madde})),
      user_items: (veri.user_items ?? []).map((madde) => ({...madde})),
    };
    if (taslak && taslak.round === belge.round) {
      // Kaydedilmemiş taslak aynı tura aitse: maddeler kimlikleriyle eşlenir, kullanıcı maddeleri taslaktan gelir.
      for (const [grup, kimlik] of [["plan", "id"], ["ask", "ledger_id"]]) {
        const taslakta = new Map((taslak[grup] ?? []).map((madde) => [madde[kimlik], madde]));
        for (const madde of belge[grup]) {
          const eski = taslakta.get(madde[kimlik]);
          if (eski) for (const alan of PLAN_ALANLARI) if (Object.hasOwn(eski, alan)) madde[alan] = eski[alan];
        }
      }
      if (Array.isArray(taslak.user_items)) belge.user_items = taslak.user_items.map((madde) => ({...madde}));
    }
    kartlar.replaceChildren();
    if (!belge.plan.length && !belge.ask.length) kartlar.append(oge("p", yazi("madde_yok"), "bos"));
    for (const grup of ["plan", "ask"]) {
      if (!belge[grup].length) continue;
      const bolum = oge("section");
      bolum.append(oge("h3", yazi(grup)));
      for (const madde of belge[grup]) bolum.append(kararKarti(madde));
      kartlar.append(bolum);
    }
    for (const madde of belge.user_items) kartEkle(madde);
  }

  const kullaniciKartlari = oge("div", null, "kullanici-kartlari");
  const kullaniciBaslik = oge("h3", yazi("user_items"));
  const ekleTus = dugme("madde_ekle", () => {
    const madde = {action: "", severity: "minor"};
    belge.user_items.push(madde);
    kartEkle(madde).querySelector("[name=action]").focus();
  });
  function kartEkle(madde) {
    const kart = kararKarti(madde, () => {
      belge.user_items.splice(belge.user_items.indexOf(madde), 1);
      kart.remove();
      ekleTus.focus();
    });
    kullaniciKartlari.append(kart);
    return kart;
  }

  function gidenBelge() {
    function sec(madde, alanlar) {
      return Object.fromEntries(alanlar.filter((alan) => Object.hasOwn(madde, alan))
        .map((alan) => [alan, madde[alan]]));
    }
    return {
      round: belge.round,
      plan: belge.plan.map((madde) => ({id: madde.id, ...sec(madde, PLAN_ALANLARI)})),
      ask: belge.ask.map((madde) => ({ledger_id: madde.ledger_id, ...sec(madde, PLAN_ALANLARI)})),
      user_items: belge.user_items.map((madde) => sec(madde, KULLANICI_ALANLARI)),
    };
  }

  const eylemler = oge("div", null, "eylemler karar-eylemleri");
  eylemler.append(kaydetTus, devamTus);
  if (bitirTus) eylemler.append(bitirTus);
  const taslak = taslakAdi ? taslakOku(taslakAdi) : null;
  kartlariGoster(kararlar, taslak);
  if (taslak && taslak.round === belge.round) {
    kirliTaslaklar.add(taslakAdi);
    const atTus = dugme("taslagi_at", () => {
      taslakSil(taslakAdi);
      kullaniciKartlari.replaceChildren();
      kartlariGoster(kararlar);
      durumKutusu.replaceChildren();
    });
    durumKutusu.replaceChildren(yazi("taslak_geri_yuklendi") + " ", atTus);
  } else if (taslakAdi) {
    taslakSil(taslakAdi);
  }
  let taslakZamani;
  function taslakKaydet() {
    if (!taslakAdi) return;
    clearTimeout(taslakZamani);
    taslakZamani = setTimeout(() => taslakYaz(taslakAdi, gidenBelge()), 300);
  }
  alanlar.addEventListener("input", taslakKaydet);
  alanlar.addEventListener("click", (olay) => {
    if (olay.target.closest(".madde button")) taslakKaydet();
  });
  alanlar.append(kartlar, kullaniciBaslik, kullaniciKartlari, ekleTus, eylemler);
  form.append(oge("h2", yazi("karar_kapisi")), bildirimler, alanlar);
  const gonder = onayliGonderim(form, alanlar, hataKutusu);
  form.addEventListener("submit", (olay) => {
    olay.preventDefault();
    if (alanlar.disabled) return;
    const devam = olay.submitter === devamTus;
    durumKutusu.textContent = "";
    return gonder(gidenBelge(), devam ? devamTus : kaydetTus, "kaydediliyor", async (body) => {
      const yanit = await kaydet(body);
      clearTimeout(taslakZamani);
      if (taslakAdi) taslakSil(taslakAdi);
      kullaniciKartlari.replaceChildren();
      kartlariGoster(yanit.kararlar);
      durumKutusu.textContent = yazi("kaydedildi");
      if (devam) await iseBasla("devam");
    });
  });
  return form;
}

async function eylemCalistir(alanlar, hataKutusu, tus, bekleme, eylem) {
  if (alanlar.disabled) return;
  alanlar.disabled = true;
  const dugmeyiGeriAl = dugmeBekliyor(tus, bekleme);
  hataKutusu.textContent = "";
  try {
    await eylem();
  } catch (hata) {
    hataKutusu.textContent = hata.message;
  } finally {
    dugmeyiGeriAl();
    alanlar.disabled = false;
  }
}

function onayliGonderim(form, alanlar, hataKutusu) {
  const panel = oge("div", null, "uyari veri-onayi");
  const mesaj = oge("p");
  mesaj.setAttribute("role", "alert");
  const onay = oge("input");
  onay.type = "checkbox";
  const etiket = alan("veri_onay", onay, "onay-kutusu");
  etiket.prepend(onay);
  const soru = oge("p");
  panel.append(mesaj, soru, etiket);
  form.append(panel);
  let bekleyenOnay;

  function onayiKaldir() {
    panel.hidden = true;
    onay.checked = false;
    bekleyenOnay = null;
  }

  async function gonder(body, tus, bekleme, eylem) {
    if (alanlar.disabled) return;
    onayiKaldir();
    await eylemCalistir(alanlar, hataKutusu, tus, bekleme, async () => {
      try {
        await eylem(body);
      } catch (hata) {
        if (hata.durum === 422 && hata.kod === "gonderim_onayi" && !body.gonderim_onayi) {
          // İlk gönderimden önce: metnin gideceği sağlayıcılar gösterilir, kullanıcı kutuyu işaretleyince gider.
          const alicilar = (Array.isArray(hata.alicilar) ? hata.alicilar : []).map((a) =>
            "• " + [a.rol, a.adapter, a.model].filter(Boolean).join(" / ") + (a.veri ? " — " + a.veri : ""));
          bekleyenOnay = () => gonder({...body, gonderim_onayi: true}, tus, bekleme, eylem);
          mesaj.textContent = [hata.message, ...alicilar].join("\n");
          soru.textContent = yazi("gonderim_soru");
          etiket.firstElementChild.nextSibling.textContent = yazi("gonderim_onay");
          panel.hidden = false;
          return;
        }
        const onaylanabilir = hata.kod === "veri_koruma_onay";
        if (hata.durum !== 422 || (!onaylanabilir && hata.kod !== "veri_koruma_engel")) throw hata;
        const satirlar = [];
        for (const [ad, numaralar] of Object.entries(hata.satirlar ?? {})) {
          if (!Array.isArray(numaralar) || !numaralar.length) continue;
          const baslik = Object.hasOwn(T[dil], ad) ? yazi(ad) : ad;
          satirlar.push(baslik + " — " + numaralar.join(", "));
        }
        const aciklama = [hata.message, ...satirlar].join("\n");
        if (!onaylanabilir || body.onay) throw new Error(aciklama);
        bekleyenOnay = () => gonder({...body, onay: true}, tus, bekleme, eylem);
        mesaj.textContent = aciklama;
        soru.textContent = yazi("veri_onay_soru");
        etiket.firstElementChild.nextSibling.textContent = yazi("veri_onay");
        panel.hidden = false;
      }
    });
    if (!panel.hidden) onay.focus();
  }

  onayiKaldir();
  alanlar.addEventListener("input", onayiKaldir);
  alanlar.addEventListener("click", (olay) => {
    if (olay.target.closest("button")) onayiKaldir();
  });
  onay.addEventListener("change", () => {
    if (onay.checked) bekleyenOnay?.();
  });
  return gonder;
}

function isiIzle(kutu, ilkIs, signal, bitince) {
  const durum = oge("p", null, "is-durumu");
  durum.setAttribute("role", "status");
  const rozet = oge("span");
  durum.append(rozet);
  const hataKutusu = bildirim();
  const uyanik = oge("p", null, "ikincil-metin");
  uyanik.hidden = true;
  const gunluk = oge("pre", null, "gunluk");
  gunluk.tabIndex = 0;
  gunluk.setAttribute("aria-label", yazi("is_gunlugu"));
  kutu.replaceChildren(oge("h2", yazi("is_gunlugu")), durum, gunluk, uyanik, hataKutusu);
  kutu.hidden = false;
  let zamanlayici;
  signal.addEventListener("abort", () => clearTimeout(zamanlayici), {once: true});

  function goster(is) {
    const anahtar = durumAnahtari(is.durum);
    const etiket = yazi(anahtar === "hata" ? "is_hata" : anahtar);
    const kod = is.cikis_kodu == null ? "" : " · " + yazi("cikis_kodu") + " " + is.cikis_kodu;
    rozet.className = "rozet durum-" + anahtar;
    if (rozet.textContent !== etiket + kod) rozet.textContent = etiket + kod;
    // Uyku engeli: yalnızca iş sürerken ve engel konulmuş/konamamışsa gösterilir.
    const u = is.uyanik;
    const uAnahtari = {tutuluyor: "uyanik_tutuluyor", pil_dusuk: "uyanik_pil_dusuk",
      desteklenmiyor: "uyanik_desteklenmiyor"}[u?.durum];
    const uMetni = is.durum === "calisiyor" && uAnahtari
      ? yazi(uAnahtari).replace("{pil}", u.pil ?? "?").replace("{neden}", u.neden ?? "") : "";
    uyanik.hidden = !uMetni;
    if (uyanik.textContent !== uMetni) uyanik.textContent = uMetni;
    const satirlar = (is.satirlar ?? []).join("\n");
    const metin = satirlar || yazi("gunluk_bos");
    gunluk.dataset.bos = String(!satirlar);
    if (gunluk.textContent !== metin) {
      gunluk.textContent = metin;
      // İlk açılışta kutu henüz belgeye eklenmemiş olabilir.
      requestAnimationFrame(() => {
        if (!signal.aborted) gunluk.scrollTop = gunluk.scrollHeight;
      });
    }
  }

  function planla() {
    zamanlayici = setTimeout(sorgula, 1500);
  }
  async function sorgula() {
    if (signal.aborted) return;
    try {
      const is = await istek("/api/is/" + encodeURIComponent(ilkIs.id), {signal});
      if (signal.aborted) return;
      hataKutusu.textContent = "";
      goster(is);
      if (is.durum === "calisiyor") planla();
      else if (bitince) await bitince(is);
    } catch (hata) {
      if (signal.aborted) return;
      hataKutusu.textContent = hata.message;
      if (hata.durum !== 403 && hata.durum !== 404) planla();
    }
  }

  goster(ilkIs);
  if (ilkIs.durum === "calisiyor") planla();
  else sorgula();
}

function baslatmaFormu(olcutler, iseBasla) {
  const form = oge("form", null, "panel");
  const alanlar = oge("fieldset", null, "eylemler");
  const olcut = olcutSecici(olcutler);
  const baslat = dugme("ilk_turu_baslat", null, "birincil");
  baslat.type = "submit";
  const hataKutusu = bildirim();
  const bildirimler = oge("div", null, "ust-bildirimler");
  bildirimler.append(hataKutusu);
  alanlar.append(alan("olcut", olcut), baslat);
  form.append(bildirimler, alanlar);
  const gonder = onayliGonderim(form, alanlar, hataKutusu);
  form.addEventListener("submit", (olay) => {
    olay.preventDefault();
    return gonder({olcut: olcut.value, onay: false}, baslat, "baslatiliyor", (body) => iseBasla("baslat", body));
  });
  return form;
}

const DURUM_EYLEMLERI = {
  karar_bekliyor: [["aciklarla_bitir", "bitir"]],
  yazar_bilgisi: [["aciklarla_bitir", "bitir"]],
  brief_bekliyor: [["brief_turu_ac", "devam", {brief_round: true}], ["bitir", "bitir"]],
  kisaltma: [["devam_et", "devam"], ["bitir", "bitir"]],
  son_kabul: [["son_kabul_ver", "bitir"], ["dogrulama", "devam", {verify_round: true}]],
};

// Kullanıcıdan karar bekleyen durumlar: bu durumlardan birine girilince açılır pencere çıkar.
const KARAR_DURUMLARI = ["kapida", "karar_bekliyor", "yazar_bilgisi", "brief_bekliyor", "kisaltma", "son_kabul"];

async function kararPenceresi(veri) {
  if (document.querySelector(".pencere-arkasi")) return;
  await onayPenceresi(veri.mesaj || yazi(durumAnahtari(veri.durum)), [["tamam"]], yazi("sira_sizde"));
  const hedef = document.querySelector(".kararlar h2, .calisma-icerigi .eylemler button, .calisma-icerigi button");
  if (hedef) {
    if (hedef.tagName === "H2") hedef.tabIndex = -1;
    hedef.focus();
    hedef.scrollIntoView({block: "start"});
  }
}

const EYLEM_BEKLEME_ETIKETLERI = {
  devam: "baslatiliyor",
  bitir: "bitiriliyor",
};

async function calismaSayfasi(ad, signal) {
  const api = "/api/calisma/" + encodeURIComponent(ad);
  const bolum = oge("div");
  const bas = oge("header", null, "calisma-basligi");
  const isKutusu = oge("section", null, "panel is-kutusu");
  isKutusu.hidden = true;
  const icerik = oge("div", null, "calisma-icerigi");
  const bildirimler = oge("div", null, "ust-bildirimler");
  const hataKutusu = bildirim();
  const eylemHatasi = bildirim();
  const yenileTus = dugme("tekrar_dene", () => yenile());
  yenileTus.hidden = true;
  bildirimler.append(hataKutusu, eylemHatasi, yenileTus);
  bolum.append(bas, bildirimler, isKutusu, icerik);

  let seciliSekme = "editor_md";
  let sonDurum;
  let izlenenIs;
  let yenileZamani;
  signal.addEventListener("abort", () => clearTimeout(yenileZamani), {once: true});
  function goster(veri, olcutler) {
    eylemHatasi.textContent = "";
    const meta = oge("div", null, "calisma-meta");
    meta.append(durumRozeti(veri.durum), oge("span", turBilgisi(veri)),
      baglanti(yazi("ayarlar"), calismaYolu(ad) + "/ayarlar", "ayar-baglantisi"));
    bas.replaceChildren(oge("h1", veri.ad), meta, oge("p", veri.mesaj));

    async function iseBasla(eylem, body) {
      const yanit = await istek(api + "/" + eylem, {method: "POST", body});
      if (signal.aborted) return;
      goster({...veri, durum: "calisiyor", kararlar: null, mesaj: yazi("is_calisiyor")});
      izlenenIs = yanit.is.id;
      isiIzle(isKutusu, yanit.is, signal, yenile);
      isKutusu.querySelector(".gunluk").focus();
    }

    const govde = document.createDocumentFragment();
    if (veri.durum === "hazirlik") {
      govde.append(baslatmaFormu(olcutler, iseBasla));
    } else if (["kapida", "karar_bekliyor", "yazar_bilgisi"].includes(veri.durum) && veri.kararlar) {
      async function kaydet(body) {
        try {
          return await istek(api + "/kararlar", {method: "PUT", body});
        } catch (hata) {
          if (hata.durum === 409) throw new Error(yazi("eski_sekme") + "\n" + hata.message);
          throw hata;
        }
      }
      govde.append(kararFormu(veri.kararlar, veri.editor_md, kaydet, iseBasla, veri.durum !== "kapida",
        "karar:" + ad));
    } else if (Object.hasOwn(DURUM_EYLEMLERI, veri.durum)) {
      const alanlar = oge("fieldset", null, "eylemler");
      const eylemler = DURUM_EYLEMLERI[veri.durum].map(([etiket, eylem, body], sira) => {
        const bekleme = EYLEM_BEKLEME_ETIKETLERI[eylem];
        const tus = dugme(etiket, () => eylemCalistir(alanlar, eylemHatasi, tus, bekleme, () => iseBasla(eylem, body)),
          sira === 0 ? "birincil" : null);
        return tus;
      });
      alanlar.append(...eylemler);
      govde.append(alanlar);
    }
    if (veri.durum === "son_kabul" && sonDurum !== "son_kabul") seciliSekme = "son_kabul_md";
    if (KARAR_DURUMLARI.includes(veri.durum) && sonDurum !== veri.durum) kararPenceresi(veri);
    sonDurum = veri.durum;
    govde.append(sekmeler(veri, seciliSekme, (sekme) => { seciliSekme = sekme; }));
    icerik.replaceChildren(govde);
  }

  async function gosterVeIzle() {
    const veri = await istek(api, {signal});
    const olcutler = veri.durum === "hazirlik" ? (await istek("/api/olcutler", {signal})).olcutler : [];
    if (signal.aborted) return;
    goster(veri, olcutler);
    if (veri.is && veri.is.id !== izlenenIs) {
      izlenenIs = veri.is.id;
      isiIzle(isKutusu, veri.is, signal, veri.is.durum === "calisiyor" ? yenile : null);
    }
    // İş sonucu yazıldıktan hemen sonra çalışma kilidi hâlâ bırakılmamış olabilir.
    if (veri.durum === "calisiyor" && veri.is?.durum !== "calisiyor") {
      yenileZamani = setTimeout(yenile, 1500);
    }
  }

  async function yenile() {
    try {
      await gosterVeIzle();
      if (signal.aborted) return;
      hataKutusu.textContent = "";
      yenileTus.hidden = true;
    } catch (hata) {
      if (signal.aborted) return;
      hataKutusu.textContent = hata.message;
      yenileTus.hidden = false;
    }
  }

  await gosterVeIzle();
  return bolum;
}

async function yeniSayfasi(signal) {
  const [{brief: sablon}, {olcutler}, varsayilanAyarlar] = await Promise.all([
    istek("/api/sablon/brief", {signal}),
    istek("/api/olcutler", {signal}),
    istek("/api/ayarlar/yeni", {signal}),
  ]);
  const sayfa = oge("div");
  const form = oge("form", null, "panel yeni-form");
  const alanlar = oge("fieldset", null, "yeni-alanlar");
  const ad = oge("input");
  ad.required = true;
  const metin = oge("textarea");
  metin.required = true;
  metin.rows = 10;
  const dosya = oge("input");
  dosya.type = "file";
  dosya.accept = ".md,.txt,.tex";
  const uzanti = secici(uzantilar, "md", (v) => "." + v);
  const brief = oge("textarea");
  brief.rows = 9;
  brief.value = sablon;
  const olcut = olcutSecici(olcutler);
  const baslat = oge("input");
  baslat.type = "checkbox";
  baslat.checked = true;
  const baslatEtiket = alan("baslat", baslat, "onay-kutusu tam-genislik");
  baslatEtiket.prepend(baslat);
  const olustur = dugme("ileri_ayarlar", null, "birincil");
  olustur.type = "submit";
  const hataKutusu = bildirim();
  const bildirimler = oge("div", null, "ust-bildirimler");
  bildirimler.append(hataKutusu);
  let okuyucu;

  dosya.addEventListener("change", () => {
    okuyucu?.abort();
    okuyucu = null;
    olustur.disabled = false;
    olustur.textContent = yazi("ileri_ayarlar");
    olustur.removeAttribute("aria-busy");
    hataKutusu.textContent = "";
    const dosyaVerisi = dosya.files[0];
    if (!dosyaVerisi) return;
    const secilenUzanti = dosyaVerisi.name.match(/\.([^.]+)$/)?.[1].toLowerCase();
    if (!uzantilar.includes(secilenUzanti)) {
      hataKutusu.textContent = yazi("uzanti_hatasi");
      dosya.value = "";
      return;
    }
    const okuma = new FileReader();
    okuyucu = okuma;
    olustur.disabled = true;
    const dugmeyiGeriAl = dugmeBekliyor(olustur, "dosya_okunuyor");
    okuma.addEventListener("load", () => {
      if (okuyucu !== okuma || signal.aborted) return;
      metin.value = okuma.result;
      uzanti.value = secilenUzanti;
      taslagiKaydet();
    });
    okuma.addEventListener("error", () => {
      if (okuyucu === okuma) hataKutusu.textContent = yazi("dosya_hatasi");
    });
    okuma.addEventListener("loadend", () => {
      if (okuyucu !== okuma) return;
      okuyucu = null;
      olustur.disabled = false;
      dugmeyiGeriAl();
    });
    okuma.readAsText(dosyaVerisi);
  });
  signal.addEventListener("abort", () => okuyucu?.abort(), {once: true});

  const alt = oge("div", null, "eylemler tam-genislik");
  alt.append(olustur);
  alanlar.append(
    alan("ad", ad, "tam-genislik"), alan("dosya", dosya), alan("uzanti", uzanti),
    alan("metin", metin, "tam-genislik"), alan("brief", brief, "tam-genislik"),
    alan("olcut", olcut), baslatEtiket, alt,
  );
  form.append(oge("h2", yazi("adim_metin")), bildirimler, alanlar);

  // Taslak: yazılanlar tarayıcıda saklanır; sayfadan ayrılıp dönünce geri gelir.
  const TASLAK = "yeni";
  const girisler = {ad, metin, uzanti, brief, olcut};
  function taslakVerisi() {
    return Object.fromEntries(Object.entries(girisler).map(([anahtar, giris]) => [anahtar, giris.value]));
  }
  let taslakZamani;
  function taslagiKaydet() {
    clearTimeout(taslakZamani);
    taslakZamani = setTimeout(() => {
      const veri = taslakVerisi();
      if (veri.ad.trim() || veri.metin.trim() || veri.brief !== sablon) taslakYaz(TASLAK, veri);
      else taslakSil(TASLAK);
    }, 300);
  }
  const eskiTaslak = taslakOku(TASLAK);
  if (eskiTaslak) {
    for (const [anahtar, giris] of Object.entries(girisler)) {
      if (typeof eskiTaslak[anahtar] !== "string") continue;
      if (giris.tagName === "SELECT" && ![...giris.options].some((o) => o.value === eskiTaslak[anahtar])) continue;
      giris.value = eskiTaslak[anahtar];
    }
    kirliTaslaklar.add(TASLAK);
    const atTus = dugme("taslagi_at", () => {
      taslakSil(TASLAK);
      sayfayiAc();
    });
    const not = bildirim("status");
    not.append(yazi("taslak_geri_yuklendi") + " ", atTus);
    bildirimler.append(not);
  }
  alanlar.addEventListener("input", taslagiKaydet);
  alanlar.addEventListener("change", taslagiKaydet);

  // 2. adım: bu çalışmanın ayarları. Başlangıç değerleri son çalışmadan (yoksa genel ayarlardan) gelir.
  const ikinci = oge("section", null, "panel yeni-ayarlar");
  ikinci.hidden = true;
  const kaynak = varsayilanAyarlar.kaynak === "son_calisma"
    ? yazi("ayar_kaynagi_son").replace("{ad}", varsayilanAyarlar.calisma)
    : yazi("ayar_kaynagi_genel");
  const ikinciBildirimler = oge("div", null, "ust-bildirimler");
  const ikinciHata = bildirim();
  ikinciBildirimler.append(ikinciHata);
  const geriTus = dugme("geri", () => {
    ikinci.hidden = true;
    form.hidden = false;
    olustur.focus();
  });
  const gonderimKilidi = oge("fieldset");          // onay akışı için; ayar formu kendi alanlarını kilitler
  let ayarSonrasi;
  const ayarFormuDugumu = ayarFormu(varsayilanAyarlar, signal, (ayarlar) => new Promise((coz) => {
    const veri = {
      ...taslakVerisi(), baslat: baslat.checked, ayarlar,
    };
    ayarSonrasi = coz;
    gonder(veri, ayarFormuDugumu.querySelector("button[type=submit]"), "olusturuluyor", async (body) => {
      const yanit = await istek("/api/calismalar", {method: "POST", body});
      clearTimeout(taslakZamani);
      taslakSil(TASLAK);
      if (!signal.aborted) location.hash = calismaYolu(yanit.ad);
    }).finally(() => ayarSonrasi?.());
  }), (mesaj, hata) => { ikinciHata.textContent = hata ? mesaj : ""; }, null,
  {calismaya: true, tus: "olustur_ve_baslat", geri: geriTus});
  ikinci.append(oge("h2", yazi("adim_ayarlar")), oge("p", kaynak, "ikincil-metin"), ikinciBildirimler,
    ayarFormuDugumu);
  const gonder = onayliGonderim(ikinci, gonderimKilidi, ikinciHata);

  form.addEventListener("submit", (olay) => {
    olay.preventDefault();
    if (okuyucu || alanlar.disabled) return;
    if (!form.reportValidity()) return;
    form.hidden = true;
    ikinci.hidden = false;
    ikinci.querySelector("h2").tabIndex = -1;
    ikinci.querySelector("h2").focus();
  });
  sayfa.append(oge("h1", yazi("yeni_calisma")), form, ikinci);
  return sayfa;
}

// Sunucudaki kuralın aynısı (adapters/evren.py): boş = varsayılan EVREN_API_KEY.
function evrenDegiskenAdiGecerli(deger) {
  const ad = deger.trim();
  return ad === "" || /^EVREN[A-Z0-9_]{0,59}$/.test(ad);
}

function ayarAlani(anahtar, kontrol, etiket = anahtar) {
  const kutu = oge("div", null, "ayar-alani");
  kutu.dataset.ayarAlani = anahtar;
  kutu.append(alan(etiket, kontrol, kontrol.type === "checkbox" ? "onay-kutusu" : null));
  return kutu;
}

function ayarSecici(degerler, deger, etiketle, kullanilamiyor) {
  const giris = secici(degerler, deger, etiketle);
  // Eski yapılandırmadaki bir değer artık seçilemiyorsa düzeltmek için görünür bırak.
  if (deger && !degerler.includes(deger)) {
    const secenek = oge("option", kullanilamiyor + " (" + yazi("kullanilamiyor") + ")");
    secenek.value = deger;
    secenek.disabled = true;
    giris.append(secenek);
    giris.value = deger;
  }
  return giris;
}

function ayarModeli(adaptor, deger) {
  const metin = oge("input");
  const modeller = new Map((adaptor?.modeller ?? []).map(([ad, aciklama, efor]) => [ad, {aciklama, efor}]));
  const ozel = "*"; // Geçerli model adlarında yıldız bulunmaz.
  const secim = deger && !modeller.has(deger) ? ozel : deger ?? "";
  const giris = secici(["", ...modeller.keys(), ozel], secim, (v) => {
    if (!v) return yazi("cli_varsayilani");
    return v === ozel ? yazi("ozel_model") : modeller.get(v)?.aciklama || v;
  });
  const kutu = ayarAlani("model", giris);
  const ozelAlan = alan("ozel_model_adi", metin);
  metin.value = secim === ozel ? deger : "";
  ozelAlan.hidden = secim !== ozel;
  giris.addEventListener("change", () => {
    ozelAlan.hidden = giris.value !== ozel;
    if (!ozelAlan.hidden) metin.focus();
  });
  kutu.append(ozelAlan);
  const oku = () => (giris.value === ozel ? metin.value : giris.value) || null;
  return {kutu, oku, gomuluEfor: () => modeller.get(oku())?.efor || null};
}

const BOS_AYAR_ROLU = {adapter: "", model: null, effort: null};

function ayarRolu(rol, katalog, secenekler) {
  const adlar = ["", ...secenekler.map((adaptor) => adaptor.ad)];
  const secili = rol?.adapter ?? "";
  const adaptorAdi = (ad) => katalog.get(ad)?.marka ?? ad;
  const adaptor = ayarSecici(adlar, secili, (v) => v ? adaptorAdi(v) : yazi("adaptor_sec"), adaptorAdi(secili));
  const kutu = oge("div", null, "ayar-rolu");
  const ayrinti = oge("div", null, "ayar-alanlari");
  kutu.append(ayarAlani("adapter", adaptor), ayrinti);
  let model;
  let efor;

  function goster(onceki) {
    ayrinti.replaceChildren();
    if (!adaptor.value) return;
    const bilgi = katalog.get(adaptor.value);
    model = ayarModeli(bilgi, onceki?.model);
    const eforlar = bilgi?.eforlar ?? [];
    const yasaklar = bilgi?.yasak_eforlar ?? [];
    const izinli = eforlar.filter((v) => !yasaklar.includes(v));
    const eforDegeri = onceki?.effort ?? "";
    if (eforlar.length) {
      efor = ayarSecici(["", ...izinli], eforDegeri, (v) => v || yazi("cli_varsayilani"), eforDegeri);
    } else {
      efor = oge("input");
      efor.value = eforDegeri;
      efor.placeholder = yazi("cli_varsayilani");
    }
    const eforAlani = ayarAlani("effort", efor);
    const eforNotu = oge("small", null, "ikincil-metin");
    eforNotu.hidden = true;
    eforAlani.append(eforNotu);
    let serbestEfor = efor.value;
    let gomuluSecenek;

    function eforuGuncelle() {
      const gomulu = model.gomuluEfor();
      if (gomulu === (efor.disabled ? efor.value : null)) return;
      if (!efor.disabled) serbestEfor = efor.value;
      // Modeldeki efor, ayrı olarak seçilebilen eforlar arasında olmayabilir.
      gomuluSecenek?.remove();
      gomuluSecenek = null;
      if (gomulu && efor.options && !Array.from(efor.options).some((secenek) => secenek.value === gomulu)) {
        gomuluSecenek = oge("option", gomulu);
        gomuluSecenek.value = gomulu;
        efor.append(gomuluSecenek);
      }
      efor.value = gomulu || serbestEfor;
      efor.disabled = Boolean(gomulu);
      eforNotu.hidden = !gomulu;
      eforNotu.textContent = gomulu ? yazi("modeldeki_efor") + ": " + gomulu : "";
    }

    model.kutu.addEventListener("input", eforuGuncelle);
    model.kutu.addEventListener("change", eforuGuncelle);
    eforuGuncelle();
    ayrinti.append(model.kutu);
    if (bilgi?.efor_var !== false) {
      ayrinti.append(eforAlani);
    } else {
      efor.value = "";                               // eforu olmayan adaptör (ör. EVREN): alan gösterilmez
      efor.disabled = true;
    }
    if (bilgi?.model_listesi_notu) {
      // Model listesi sağlayıcıdan alınamadı: neden yazılır (ör. anahtar değişkeni bu terminalde tanımlı değil).
      ayrinti.append(oge("p", bilgi.model_listesi_notu, "uyari tam-genislik"));
    }
    if (bilgi?.veri_notu) {
      // Ortamda sağlayıcı adresi değiştirilmişse (ör. ANTHROPIC_BASE_URL) not uyarı olarak gösterilir.
      ayrinti.append(oge(bilgi.uc_nokta ? "p" : "small", bilgi.veri_notu,
        bilgi.uc_nokta ? "uyari tam-genislik" : "ikincil-metin tam-genislik"));
    }
  }

  adaptor.addEventListener("change", () => goster(null));
  goster(rol);
  return {kutu, oku: () => adaptor.value ? {
    adapter: adaptor.value, model: model.oku(), effort: efor.disabled ? null : efor.value || null,
  } : null};
}

function hakemKimlikleriniTamamla(hakemler) {
  const kimlikler = new Set(hakemler.map((hakem) => hakem.id));
  for (const hakem of hakemler) {
    if (hakem.id.trim() || !hakem.adapter) continue;
    const taban = "hakem-" + hakem.adapter;
    let id = taban;
    for (let sira = 2; kimlikler.has(id); sira++) id = taban + "-" + sira;
    hakem.id = id;
    kimlikler.add(id);
  }
  return hakemler;
}

function ayarBolumu(anahtar) {
  const bolum = oge("section", null, "panel");
  bolum.dataset.ayarAlani = anahtar;
  bolum.append(oge("h2", yazi(anahtar)));
  return bolum;
}

// secenekler.tus: gönder düğmesinin yazısı; secenekler.calismaya: true ise arayüz dili gibi genel alanlar gösterilmez.
function ayarFormu({ayarlar, adaptorler}, signal, kaydet, bildir, basariMesaji, secenekler = {}) {
  const formSecenekleri = secenekler;
  const form = oge("form");
  form.noValidate = true; // Doğrulama mesajları API'den ilgili alanla birlikte gelir.
  const denetimler = oge("fieldset");
  const duzen = oge("div", null, "ayar-duzeni");
  const dugmeBildirimi = oge("p", basariMesaji, "bildirim ayar-dugme-bildirimi");
  const alanHatasi = oge("p", null, "ayar-alan-hatasi");
  alanHatasi.id = "ayar-alan-hatasi";
  alanHatasi.tabIndex = -1;
  alanHatasi.setAttribute("role", "alert");
  const katalog = new Map(adaptorler.map((bilgi) => [bilgi.ad, bilgi]));
  const kurulu = adaptorler.filter((bilgi) => bilgi.kurulu);
  const hakemBolumu = ayarBolumu("reviewers");
  const hakemListesi = oge("div", null, "ayar-hakemleri");
  const hakemler = [];
  let hataliKontrol;

  function hatayiTemizle() {
    alanHatasi.remove();
    hataliKontrol?.removeAttribute("aria-invalid");
    hataliKontrol?.removeAttribute("aria-describedby");
    hataliKontrol = null;
  }

  function degisti() {
    hatayiTemizle();
    dugmeBildirimi.textContent = "";
    bildir("");
  }

  const ekle = dugme("hakem_ekle", () => {
    const adapter = kurulu[0]?.ad ?? "";
    hakemEkle({adapter, enabled: true}).focus();
    degisti();
  }, "hakem-ekle");

  function hakemEkle(hakem) {
    const kart = oge("fieldset", null, "ayar-hakemi");
    kart.setAttribute("aria-label", yazi("reviewer"));
    const ust = oge("div", null, "ayar-alanlari");
    const kimlik = oge("input");
    kimlik.value = hakem.id ?? "";
    kimlik.placeholder = yazi("hakem_kimlik_ornegi");
    const etkin = oge("input");
    etkin.type = "checkbox";
    etkin.checked = hakem.enabled;
    const rol = ayarRolu(hakem, katalog, kurulu);
    const kayit = {oku: () => ({
      id: kimlik.value, enabled: etkin.checked,
      ...(rol.oku() ?? BOS_AYAR_ROLU),
    })};
    const sil = dugme("hakem_sil", () => {
      hakemler.splice(hakemler.indexOf(kayit), 1);
      kart.remove();
      degisti();
      ekle.focus();
    });
    const eylemler = oge("div", null, "eylemler");
    eylemler.append(ayarAlani("enabled", etkin), sil);
    ust.append(ayarAlani("id", kimlik), eylemler);
    kart.append(ust, rol.kutu);
    hakemListesi.append(kart);
    hakemler.push(kayit);
    return kimlik;
  }

  ayarlar.reviewers.forEach(hakemEkle);
  hakemBolumu.append(hakemListesi, oge("p", yazi("hakem_yok"), "bos"), ekle);
  duzen.append(hakemBolumu);

  // Kapalı bir son sınav rolü, çalışma bazında açılabilmesi için yapılandırılmış kalabilir.
  const sonSinavDurumu = secici(["off", "on"], ayarlar.holdout?.enabled ? "on" : "off",
    (v) => yazi(v === "on" ? "enabled" : "kapali"));
  const roller = {};
  for (const anahtar of ["editor", "reviser", "holdout"]) {
    const secenekler = anahtar === "reviser" ? kurulu.filter((bilgi) => bilgi.revizor_olabilir) : kurulu;
    const rol = ayarRolu(ayarlar[anahtar], katalog, secenekler);
    const bolum = ayarBolumu(anahtar);
    if (anahtar === "holdout") {
      const durumAlani = ayarAlani("enabled", sonSinavDurumu, "durum");
      durumAlani.classList.add("son-sinav-durumu");
      bolum.append(durumAlani);
    }
    bolum.append(rol.kutu);
    roller[anahtar] = rol;
    duzen.append(bolum);
  }

  const genel = ayarBolumu("genel");
  const genelAlanlar = oge("div", null, "ayar-alanlari");
  const genelDegerler = {};
  for (const [anahtar, secenekler] of [
    ["max_rounds"], ["min_reviewers"], ["gate", ["manual", "auto"]], ["report_language", ["tr", "en"]],
    ...(formSecenekleri.calismaya ? [] : [["ui_language", ["tr", "en", "auto"]]]), ["keep_awake", ["acik", "kapali"]],
  ]) {
    const deger = anahtar === "keep_awake" ? (ayarlar.keep_awake === false ? "kapali" : "acik") : ayarlar[anahtar];
    const giris = secenekler ? secici(secenekler, deger, yazi) : oge("input");
    if (!secenekler) {
      giris.type = "number";
      giris.value = ayarlar[anahtar] ?? "";
      giris.min = 1;
      if (anahtar === "max_rounds") giris.max = 20;
    }
    genelAlanlar.append(ayarAlani(anahtar, giris));
    genelDegerler[anahtar] = giris;
  }
  genel.append(genelAlanlar);
  duzen.append(genel);

  // EVREN: adres ve anahtar DEĞİŞKENİNİN ADI. Anahtarın değeri sunucudan hiç gelmez, buradan hiç gitmez.
  const evrenBilgisi = katalog.get("evren");
  const evrenAlanlari = {};
  if (evrenBilgisi) {
    const bolum = ayarBolumu("evren");
    bolum.append(oge("p", yazi("evren_aciklama"), "ikincil-metin"));
    const alanlar = oge("div", null, "ayar-alanlari");
    for (const anahtar of ["base_url", "api_key_env"]) {
      const giris = oge("input");
      giris.value = ayarlar.evren?.[anahtar] ?? "";
      giris.autocomplete = "off";
      giris.spellcheck = false;
      if (anahtar === "base_url") giris.type = "url";
      if (anahtar === "api_key_env") giris.placeholder = "EVREN_API_KEY";
      alanlar.append(ayarAlani(anahtar, giris));
      evrenAlanlari[anahtar] = giris;
    }
    bolum.append(alanlar);
    // Değişken adı kutusuna anahtarın kendisi yapıştırılırsa: uyar, kutuyu temizle, gönderme.
    const adUyarisi = oge("p", yazi("anahtar_degil_ad"), "uyari");
    adUyarisi.setAttribute("role", "alert");
    adUyarisi.hidden = true;
    bolum.append(adUyarisi);
    evrenAlanlari.adUyarisi = adUyarisi;
    evrenAlanlari.api_key_env.addEventListener("input", () => {
      adUyarisi.hidden = evrenDegiskenAdiGecerli(evrenAlanlari.api_key_env.value);
    });
    const durum = evrenBilgisi.yapilandirma;
    const kullaniliyor = [...ayarlar.reviewers.filter((r) => r.enabled), ayarlar.editor, ayarlar.reviser,
      ayarlar.holdout].some((r) => r?.adapter === "evren");
    if (durum && kullaniliyor) {
      if (durum.ready) {
        bolum.append(oge("p", yazi("evren_hazir"), "ikincil-metin"));
      } else {
        const liste = oge("ul", null, "uyari");
        for (const sorun of durum.problems) liste.append(oge("li", sorun));
        bolum.append(liste);
      }
    }
    duzen.append(bolum);
  }

  const eksikler = adaptorler.filter((bilgi) => !bilgi.kurulu);
  if (eksikler.length) {
    const bolum = ayarBolumu("kurulu_degil");
    const liste = oge("ul", null, "ayar-kurulumlari");
    for (const bilgi of eksikler) {
      const satir = oge("li");
      satir.append(oge("strong", bilgi.marka));
      if (bilgi.kurulum) satir.append(oge("p", bilgi.kurulum));
      if (bilgi.veri_notu) satir.append(oge("small", bilgi.veri_notu, "ikincil-metin"));
      liste.append(satir);
    }
    bolum.append(liste);
    duzen.append(bolum);
  }

  function hatayiGoster(hata) {
    dugmeBildirimi.classList.replace("bildirim", "hata");
    dugmeBildirimi.textContent = hata.message;
    bildir(hata.message, true);
    if (hata.durum !== 422 || typeof hata.alan !== "string") return;
    const yol = hata.alan.replace(/\[(\d+)\]/g, ".$1").replace(/^ayarlar\./, "").split(".");
    let hedef = form;
    for (const parca of yol) {
      const sonraki = hedef === hakemBolumu && /^\d+$/.test(parca)
        ? hakemListesi.children[Number(parca)]
        : Array.from(hedef.querySelectorAll("[data-ayar-alani]"))
          .find((kutu) => kutu.dataset.ayarAlani === parca);
      if (!sonraki) break;
      hedef = sonraki;
    }
    if (hedef === form) return;
    if (hedef.classList.contains("ayar-alani")) {
      hataliKontrol = hedef.querySelector("label:not([hidden]) input") ?? hedef.querySelector("select");
      hataliKontrol.setAttribute("aria-invalid", "true");
      hataliKontrol.setAttribute("aria-describedby", alanHatasi.id);
    }
    alanHatasi.textContent = hata.message;
    hedef.append(alanHatasi);
    (hataliKontrol ?? alanHatasi).focus();
  }

  const tus = dugme(formSecenekleri.tus ?? "kaydet", null, "birincil");
  tus.type = "submit";
  const eylemler = oge("div", null, "eylemler ayar-kayit-eylemleri");
  if (formSecenekleri.geri) eylemler.append(formSecenekleri.geri);
  eylemler.append(tus, dugmeBildirimi);
  duzen.append(eylemler);
  denetimler.append(duzen);
  form.append(denetimler);
  form.addEventListener("input", degisti);
  form.addEventListener("change", degisti);
  form.addEventListener("submit", async (olay) => {
    olay.preventDefault();
    if (denetimler.disabled || signal.aborted) return;
    degisti();
    const holdout = roller.holdout.oku();
    const sonSinavAcik = sonSinavDurumu.value === "on";
    const body = {
      reviewers: hakemKimlikleriniTamamla(hakemler.map((hakem) => hakem.oku())),
      editor: roller.editor.oku(), reviser: roller.reviser.oku(),
      holdout: holdout || sonSinavAcik ? {...(holdout ?? BOS_AYAR_ROLU), enabled: sonSinavAcik} : null,
    };
    for (const [anahtar, giris] of Object.entries(genelDegerler)) {
      body[anahtar] = giris.type === "number" ? giris.valueAsNumber
        : anahtar === "keep_awake" ? giris.value === "acik" : giris.value;
    }
    if (evrenAlanlari.api_key_env && !evrenDegiskenAdiGecerli(evrenAlanlari.api_key_env.value)) {
      evrenAlanlari.api_key_env.value = "";          // anahtar olabilir: sayfada ve istekte kalmasın
      evrenAlanlari.adUyarisi.hidden = false;
      evrenAlanlari.api_key_env.focus();
      return;
    }
    if (evrenAlanlari.base_url) {
      body.evren = {base_url: evrenAlanlari.base_url.value.trim() || null,
        api_key_env: evrenAlanlari.api_key_env.value.trim() || null};
    }
    denetimler.disabled = true;
    const dugmeyiGeriAl = dugmeBekliyor(tus, "kaydediliyor");
    let hata;
    try {
      await kaydet(body);
    } catch (sorun) {
      hata = sorun;
    } finally {
      dugmeyiGeriAl();
      denetimler.disabled = false;
    }
    if (hata && !signal.aborted) hatayiGoster(hata);
  });
  return form;
}

async function ayarlarSayfasi(signal) {
  const veri = await istek("/api/ayarlar", {signal});
  const sayfa = oge("div");
  const baslik = oge("h1");
  const ayarYolu = oge("p", null, "ikincil-metin ayar-yolu");
  const ustBildirimler = oge("div", null, "ust-bildirimler");
  const basariKutusu = bildirim("status");
  const hataKutusu = bildirim();
  ustBildirimler.append(basariKutusu, hataKutusu);
  const icerik = oge("div");
  sayfa.append(baslik, ayarYolu, ustBildirimler, icerik);

  function bildir(mesaj, hata = false) {
    basariKutusu.textContent = hata ? "" : mesaj;
    hataKutusu.textContent = hata ? mesaj : "";
  }

  function goster(guncel, basariMesaji) {
    baslik.textContent = yazi("ayarlar");
    ayarYolu.textContent = guncel.yol ?? "";
    ayarYolu.hidden = !guncel.yol;
    const form = ayarFormu(guncel, signal, async (ayarlar) => {
      const yanit = await istek("/api/ayarlar", {method: "PUT", body: {ayarlar}, signal});
      if (signal.aborted) return;
      if (yanit.ayarlar.ui_language !== guncel.ayarlar.ui_language) {
        // Etkin dili, otomatik seçim ve ortam değişkeni de hesaba katılarak sunucu belirler.
        const durum = await istek("/api/durum", {signal}).catch(() => null);
        if (signal.aborted) return;
        if (durum) arayuzDiliniGoster(durum.dil, location.hash);
      }
      const yol = yanit.yol || guncel.yol;
      const mesaj = yazi("ayarlar_kaydedildi") + (yol ? " — " + yol : ".");
      const yeniForm = goster(yanit, mesaj);
      bildir(mesaj);
      yeniForm.querySelector("button[type=submit]").focus();
    }, bildir, basariMesaji);
    icerik.replaceChildren(form);
    return form;
  }

  goster(veri);
  return sayfa;
}

async function calismaAyarSayfasi(ad, signal) {
  const api = "/api/calisma/" + encodeURIComponent(ad) + "/ayarlar";
  const veri = await istek(api, {signal});
  const sayfa = oge("div");
  const ustBildirimler = oge("div", null, "ust-bildirimler");
  const basariKutusu = bildirim("status");
  const hataKutusu = bildirim();
  ustBildirimler.append(basariKutusu, hataKutusu);
  const icerik = oge("div");
  const geri = baglanti(yazi("calismaya_don"), calismaYolu(ad));
  sayfa.append(oge("h1", yazi("calisma_ayarlari") + " — " + ad),
    oge("p", yazi("calisma_ayarlari_notu"), "ikincil-metin"), ustBildirimler, icerik, geri);

  function bildir(mesaj, hata = false) {
    basariKutusu.textContent = hata ? "" : mesaj;
    hataKutusu.textContent = hata ? mesaj : "";
  }

  function goster(guncel, basariMesaji) {
    const form = ayarFormu(guncel, signal, async (ayarlar) => {
      const yanit = await istek(api, {method: "PUT", body: {ayarlar}, signal});
      if (signal.aborted) return;
      const mesaj = yazi("ayarlar_kaydedildi") + (yanit.yol ? " — " + yanit.yol : ".");
      const yeniForm = goster(yanit, mesaj);
      bildir(mesaj);
      yeniForm.querySelector("button[type=submit]").focus();
    }, bildir, basariMesaji, {calismaya: true});
    if (guncel.kilitli) {
      form.querySelector("fieldset").disabled = true;
      const uyari = oge("p", yazi("ayarlar_kilitli"), "uyari");
      uyari.setAttribute("role", "status");
      icerik.replaceChildren(uyari, form);
    } else {
      icerik.replaceChildren(form);
    }
    return form;
  }

  goster(veri);
  return sayfa;
}

function ayarlariAcilan(yol) {
  const eslesme = yol.match(/^#\/calisma\/([^/]+)\/ayarlar$/);
  return eslesme ? calismaAdi("#/calisma/" + eslesme[1]) : null;
}

function calismaAdi(yol) {
  if (!yol.startsWith("#/calisma/")) return null;
  try {
    const ad = decodeURIComponent(yol.slice("#/calisma/".length));
    return /^[A-Za-z0-9._-]+$/.test(ad) && ad !== "." && !ad.includes("..") ? ad : null;
  } catch {
    return null;
  }
}

function belirteciAl() {
  const parca = location.hash;
  const belirtecParcasi = parca.startsWith("#t=");
  const yeni = belirtecParcasi && new URLSearchParams(parca.slice(1)).get("t");
  try {
    if (yeni) {
      belirtec = yeni;
      sessionStorage.setItem("theaipanel-belirtec", belirtec);
    } else if (!belirtec) {
      belirtec = sessionStorage.getItem("theaipanel-belirtec");
    }
  } catch {
    // Depolama erişimi kapalıysa URL'den alınan belirteç sayfanın belleğinde kalır.
  } finally {
    if (belirtecParcasi) history.replaceState(null, "", location.pathname + location.search);
  }
}

function arayuzDiliniGoster(etkinDil, yol) {
  dil = etkinDil === "en" ? "en" : "tr";
  document.documentElement.lang = dil;
  for (const [dugum, anahtar, hedef] of [
    [anaBaglanti, "calismalar", "#/"], [yeniBaglanti, "yeni_calisma", "#/yeni"],
  ]) {
    dugum.textContent = yazi(anahtar);
    if (yol === hedef) dugum.setAttribute("aria-current", "page");
    else dugum.removeAttribute("aria-current");
  }
}

async function sayfayiAc() {
  etkinSayfa?.abort();
  etkinSayfa = new AbortController();
  const {signal} = etkinSayfa;
  kok.setAttribute("aria-busy", "true");
  const yukleniyor = oge("p", yazi("yukleniyor"), "bos");
  yukleniyor.setAttribute("role", "status");
  kok.replaceChildren(yukleniyor);
  try {
    belirteciAl();
    if (!belirtec) {
      kok.replaceChildren(oge("p", yazi("oturum_yok"), "uyari"));
      return;
    }
    const yol = location.hash || "#/";
    const durum = await istek("/api/durum", {signal});
    if (signal.aborted) return;
    arayuzDiliniGoster(durum.dil, yol);
    const ad = calismaAdi(yol);
    let sayfa;
    if (yol === "#/") sayfa = await listeSayfasi(signal, durum.rol_tanimli);
    else if (yol === "#/nasil") sayfa = nasilSayfasi();
    else if (yol === "#/yeni") sayfa = await yeniSayfasi(signal);
    else if (yol === "#/arsiv") sayfa = await arsivSayfasi(signal);
    else if (yol === "#/cop") sayfa = await copSayfasi(signal);
    else if (ayarlariAcilan(yol)) sayfa = await calismaAyarSayfasi(ayarlariAcilan(yol), signal);
    else if (ad) sayfa = await calismaSayfasi(ad, signal);
    else {
      sayfa = oge("div");
      sayfa.append(oge("h1", yazi("bulunamadi")), baglanti(yazi("calismalar"), "#/", "birincil"));
    }
    if (!signal.aborted) kok.replaceChildren(sayfa);
  } catch (hata) {
    if (signal.aborted) return;
    const sorun = bildirim();
    sorun.textContent = hata.message;
    kok.replaceChildren(sorun, dugme("tekrar_dene", sayfayiAc, "birincil"));
  } finally {
    if (!signal.aborted) {
      kok.setAttribute("aria-busy", "false");
      kok.focus();
    }
  }
}

window.addEventListener("hashchange", sayfayiAc);
sayfayiAc();
