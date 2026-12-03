/* Medicine Strip Guardian - Frontend PWA Logic */

const I18N = {
  en: {
    appTitle: "Medicine Strip Guardian",
    appSubtitle: "Safe Medicine Reader & Reminder",
    elderModeBtn: "Elder Mode",
    tabScan: "Scan",
    tabMedicines: "My Medicines",
    tabReminders: "Reminders",
    tabHistory: "History",
    scanHeading: "Take or Upload Strip Photo",
    scanHelper: "Hold the medicine strip in bright light so the name, salt, and EXP date are clear.",
    btnTakePhoto: "Take Photo (Camera)",
    btnUploadPhoto: "Upload Photo",
    btnAnalyze: "Read Medicine Strip",
    loadingText: "Reading strip safely...",
    manualHeading: "Or Type Medicine Name / Salt",
    btnLookup: "Check Medicine",
    myMedsHeading: "My Saved Medicines",
    privacyNote: "Stored only on your device and local database.",
    reminderHeading: "Set Medicine Reminder",
    labelMedName: "Medicine Name",
    labelTimesPerDay: "Times Per Day",
    btnSaveReminder: "Save Reminder",
    btnEnableNotif: "Enable Notifications",
    activeRemindersHeading: "Active Reminders",
    missedGuidanceHeading: "If You Miss a Dose (Label Guidance)",
    historyHeading: "Dose History (Taken / Skipped / Missed)",
    btnTaken: "TAKEN",
    btnSkip: "SKIP",
    btnMute: "Mute Sound",
    btnSpeak: "Listen (Voice Output)",
    btnStopSpeak: "Stop Voice",
    btnSaveMed: "Save to My Medicines",
    btnSetRem: "Set Reminder",
    whyTitle: "Why did the AI say this? (Database Source)",
    notSureTitle: "I am not sure",
    noSaved: "No saved medicines yet. Scan or look up a medicine to save it.",
    noReminders: "No reminders set yet.",
    noHistory: "No dose logs yet."
  },
  hi: {
    appTitle: "मेडिसिन स्ट्रिप गार्जियन",
    appSubtitle: "सुरक्षित दवा जानकारी और रिमाइंडर",
    elderModeBtn: "बुजुर्ग मोड",
    tabScan: "स्कैन",
    tabMedicines: "मेरी दवाइयां",
    tabReminders: "रिमाइंडर",
    tabHistory: "इतिहास",
    scanHeading: "दवा की स्ट्रिप की फोटो लें या अपलोड करें",
    scanHelper: "साफ रोशनी में फोटो लें ताकि नाम, सॉल्ट और एक्सपायरी तारीख साफ दिखे।",
    btnTakePhoto: "फोटो लें (कैमरा)",
    btnUploadPhoto: "फोटो अपलोड करें",
    btnAnalyze: "दवा की स्ट्रिप पढ़ें",
    loadingText: "दवा की जानकारी सुरक्षित रूप से पढ़ी जा रही है...",
    manualHeading: "या दवा का नाम / सॉल्ट लिखें",
    btnLookup: "दवा जांचें",
    myMedsHeading: "मेरी सहेजी गई दवाइयां",
    privacyNote: "डेटा केवल आपके डिवाइस और लोकल डेटाबेस में सुरक्षित रहता है।",
    reminderHeading: "दवा का रिमाइंडर सेट करें",
    labelMedName: "दवा का नाम",
    labelTimesPerDay: "दिन में समय",
    btnSaveReminder: "रिमाइंडर सेव करें",
    btnEnableNotif: "नोटिफिकेशन चालू करें",
    activeRemindersHeading: "सक्रिय रिमाइंडर",
    missedGuidanceHeading: "यदि खुराक छूट जाए (लेबल निर्देश)",
    historyHeading: "खुराक का इतिहास (ली गई / छोड़ी गई)",
    btnTaken: "दवा ले ली",
    btnSkip: "छोड़ें",
    btnMute: "आवाज़ बंद करें",
    btnSpeak: "सुनें (आवाज़ में)",
    btnStopSpeak: "आवाज़ रोकें",
    btnSaveMed: "मेरी दवाइयों में सेव करें",
    btnSetRem: "रिमाइंडर सेट करें",
    whyTitle: "AI ने यह क्यों कहा? (डेटाबेस स्रोत)",
    notSureTitle: "मुझे पूरा यकीन नहीं है",
    noSaved: "अभी कोई दवा सेव नहीं है। दवा स्कैन करके सेव करें।",
    noReminders: "अभी कोई रिमाइंडर नहीं है।",
    noHistory: "अभी कोई खुराक रिकॉर्ड नहीं है।"
  }
};

let currentLang = localStorage.getItem("guardian_lang") || "en";
let elderMode = localStorage.getItem("guardian_elder") === "true";
let selectedFile = null;
let lastResult = null;
let alarmInterval = null;
let activeAlarmReminder = null;
let triggeredKeys = new Set();

// ---------- Initialization ----------
document.addEventListener("DOMContentLoaded", () => {
  if ("serviceWorker" in navigator) {
    navigator.serviceWorker.register("/sw.js").catch(() => {});
  }

  applyLanguage(currentLang);
  applyElderMode(elderMode);
  setupTabs();
  setupControls();
  loadSavedMedicines();
  loadReminders();
  loadHistory();

  // Check reminders every 20 seconds
  setInterval(checkDueReminders, 20000);
});

function t(key) {
  return (I18N[currentLang] && I18N[currentLang][key]) || I18N.en[key] || key;
}

function applyLanguage(lang) {
  currentLang = lang;
  localStorage.setItem("guardian_lang", lang);
  document.getElementById("appTitle").textContent = t("appTitle");
  document.getElementById("appSubtitle").textContent = t("appSubtitle");
  document.querySelectorAll("[data-i18n]").forEach((el) => {
    const key = el.getAttribute("data-i18n");
    el.textContent = t(key);
  });
  document.getElementById("langToggleBtn").textContent = lang === "en" ? "हिंदी में देखें" : "Switch to English";
  if (lastResult) {
    renderResult(lastResult);
  }
  loadSavedMedicines();
  loadHistory();
}

function applyElderMode(enabled) {
  elderMode = enabled;
  localStorage.setItem("guardian_elder", String(enabled));
  document.body.classList.toggle("elder-mode", enabled);
  document.getElementById("elderToggleBtn").setAttribute("aria-pressed", String(enabled));
}

function setupTabs() {
  document.querySelectorAll(".tab-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      const target = btn.getAttribute("data-tab");
      document.querySelectorAll(".tab-btn").forEach((b) => b.classList.remove("active"));
      document.querySelectorAll(".tab-panel").forEach((p) => p.classList.remove("active"));
      btn.classList.add("active");
      document.getElementById(`tab-${target}`).classList.add("active");
      if (target === "medicines") loadSavedMedicines();
      if (target === "reminders") loadReminders();
      if (target === "history") loadHistory();
    });
  });
}

function setupControls() {
  document.getElementById("langToggleBtn").addEventListener("click", () => {
    applyLanguage(currentLang === "en" ? "hi" : "en");
  });

  document.getElementById("elderToggleBtn").addEventListener("click", () => {
    applyElderMode(!elderMode);
  });

  const handleFileSelect = (file) => {
    if (!file) return;
    selectedFile = file;
    const reader = new FileReader();
    reader.onload = (e) => {
      document.getElementById("previewImg").src = e.target.result;
      document.getElementById("previewBox").classList.remove("hidden");
    };
    reader.readAsDataURL(file);
  };

  document.getElementById("cameraInput").addEventListener("change", (e) => handleFileSelect(e.target.files[0]));
  document.getElementById("uploadInput").addEventListener("change", (e) => handleFileSelect(e.target.files[0]));

  document.getElementById("analyzeBtn").addEventListener("click", analyzeUploadedStrip);
  document.getElementById("manualLookupBtn").addEventListener("click", manualLookup);
  document.getElementById("saveReminderBtn").addEventListener("click", saveReminder);
  document.getElementById("enableNotifBtn").addEventListener("click", requestNotificationPermission);

  document.getElementById("alarmTakenBtn").addEventListener("click", () => handleAlarmAction("taken"));
  document.getElementById("alarmSkipBtn").addEventListener("click", () => handleAlarmAction("skipped"));
  document.getElementById("alarmStopSoundBtn").addEventListener("click", stopAlarmSound);
}

// ---------- Strip Analysis & Lookup ----------
async function analyzeUploadedStrip() {
  if (!selectedFile) return;
  const loading = document.getElementById("loadingBox");
  const resultEl = document.getElementById("resultContainer");
  loading.classList.remove("hidden");
  resultEl.classList.add("hidden");

  try {
    const formData = new FormData();
    formData.append("file", selectedFile);
    formData.append("language", currentLang);

    const resp = await fetch("/api/analyze", { method: "POST", body: formData });
    const data = await resp.json();
    lastResult = data;
    renderResult(data);
  } catch (err) {
    alert("Could not reach the server. Please check if the app is running.");
  } finally {
    loading.classList.add("hidden");
  }
}

async function manualLookup() {
  const name = document.getElementById("manualName").value.trim();
  const expiry = document.getElementById("manualExpiry").value.trim();
  if (!name) {
    alert(currentLang === "hi" ? "कृपया दवा का नाम लिखें।" : "Please enter a medicine name.");
    return;
  }

  const loading = document.getElementById("loadingBox");
  loading.classList.remove("hidden");
  try {
    const resp = await fetch("/api/lookup", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name, expiry, language: currentLang }),
    });
    const data = await resp.json();
    lastResult = data;
    renderResult(data);
  } finally {
    loading.classList.add("hidden");
  }
}

function renderResult(data) {
  const container = document.getElementById("resultContainer");
  container.classList.remove("hidden");
  const isHi = currentLang === "hi";

  const confPct = Math.round(((data.extracted && data.extracted.confidence) || 0) * 100);
  const matchPct = Math.round((data.match_score || 0) * 100);

  let html = `<div class="card">`;

  if (data.fallback_used && data.fallback_notice) {
    html += `<div class="warning-banner">${escapeHtml(data.fallback_notice)}</div>`;
  }

  // "I am not sure" safe mode
  if (data.status === "not_sure" || !data.medicine) {
    html += `
      <div class="warning-banner">
        <h2>${t("notSureTitle")}</h2>
        <p>${escapeHtml(data.explanation)}</p>
        <p><strong>Confidence:</strong> ${confPct}% | <strong>DB Match:</strong> ${matchPct}%</p>
      </div>
      <div class="disclaimer-box">
        ${escapeHtml(data.disclaimer_en)}<br/>${escapeHtml(data.disclaimer_hi)}
      </div>
    </div>`;
    container.innerHTML = html;
    return;
  }

  const med = data.medicine;
  const exp = data.expiry || {};
  const badgeClass = `badge-${exp.color || "gray"}`;

  html += `
    <div class="result-header">
      <span class="badge ${badgeClass}">${escapeHtml(isHi ? exp.label_hi : exp.label_en)}</span>
      <span class="badge badge-gray">Confidence: ${confPct}% | Match: ${matchPct}%</span>
      <h2>${escapeHtml(med.brand_examples)}</h2>
      <p><strong>${escapeHtml(med.salt)}</strong> (${escapeHtml(med.strength)})</p>
    </div>

    <button id="speakResultBtn" class="btn voice-btn" type="button">${t("btnSpeak")}</button>
  `;

  if (data.safety_check && data.safety_check.blocked) {
    html += `<div class="warning-banner">Safety checker blocked an unverified AI phrase and reverted to exact database facts.</div>`;
  }

  // Extra warnings (Rx, Child, Elder, Pregnancy, Unverified)
  if (data.extra_warnings && data.extra_warnings.length > 0) {
    data.extra_warnings.forEach((w) => {
      const cls = w.type === "prescription" || w.type === "pregnancy" ? "danger-banner" : "warning-banner";
      html += `<div class="${cls}"><strong>${escapeHtml(w.title)}:</strong> ${escapeHtml(w.text)}</div>`;
    });
  }

  html += `
    <div class="info-grid">
      <div class="info-item">
        <span class="info-label">${isHi ? "उपयोग (किस काम आती है)" : "Purpose"}</span>
        ${escapeHtml(isHi ? (med.purpose_hi || med.purpose_en) : med.purpose_en)}
      </div>
      <div class="info-item">
        <span class="info-label">${isHi ? "उम्र समूह (कौन ले सकता है)" : "Age Group"}</span>
        ${isHi ? "बच्चे" : "Child"}: ${escapeHtml(med.age_child || "Ask doctor")} |
        ${isHi ? "वयस्क" : "Adult"}: ${escapeHtml(med.age_adult || "Ask doctor")} |
        ${isHi ? "बुजुर्ग" : "Elder"}: ${escapeHtml(med.age_elder || "Ask doctor")}
      </div>
      <div class="info-item">
        <span class="info-label">${isHi ? "सामान्य मात्रा (डोज़)" : "Usual Amount (Dose)"}</span>
        ${escapeHtml(med.dose_text || "Ask doctor")}
      </div>
      <div class="info-item">
        <span class="info-label">${isHi ? "कब और कैसे लें" : "When & Food Instruction"}</span>
        ${escapeHtml(med.timing || "-")} | ${escapeHtml(med.food_instruction || "-")}
      </div>
      <div class="info-item">
        <span class="info-label">${isHi ? "मुख्य चेतावनी" : "Key Warnings"}</span>
        ${escapeHtml(med.warnings || "-")}
      </div>
    </div>

    <div class="btn-row">
      <button id="saveMedBtn" class="btn btn-primary btn-lg" type="button">${t("btnSaveMed")}</button>
      <button id="quickRemBtn" class="btn btn-secondary btn-lg" type="button">${t("btnSetRem")}</button>
    </div>

    <details class="why-panel">
      <summary>${t("whyTitle")}</summary>
      <p><strong>Matched Salt:</strong> ${escapeHtml(data.why_source.salt)} (${escapeHtml(data.why_source.strength)})</p>
      <p><strong>Brands:</strong> ${escapeHtml(data.why_source.brand_examples)}</p>
      <p><strong>Verified by Pharmacist:</strong> ${escapeHtml(data.why_source.verified)}</p>
      <p><strong>Source:</strong> <a href="${escapeHtml(data.why_source.source_url)}" target="_blank" rel="noopener">${escapeHtml(data.why_source.source_name)}</a></p>
    </details>

    <div class="disclaimer-box">
      ${escapeHtml(data.disclaimer_en)}<br/>${escapeHtml(data.disclaimer_hi)}
    </div>
  </div>`;

  container.innerHTML = html;

  document.getElementById("speakResultBtn").addEventListener("click", () => speakText(data.explanation));
  document.getElementById("saveMedBtn").addEventListener("click", () => saveCurrentMedicine(data));
  document.getElementById("quickRemBtn").addEventListener("click", () => {
    document.getElementById("remMedName").value = `${med.brand_examples.split(",")[0].trim()} (${med.salt})`;
    document.querySelector('[data-tab="reminders"]').click();
  });

  if (elderMode) {
    // Voice-first convenience in Elder Mode
    speakText(data.explanation);
  }
}

// ---------- Voice Output (Web Speech API) ----------
function speakText(text) {
  if (!("speechSynthesis" in window)) {
    alert("Voice output is not supported in this browser.");
    return;
  }
  window.speechSynthesis.cancel();
  const utter = new SpeechSynthesisUtterance(text);
  utter.lang = currentLang === "hi" ? "hi-IN" : "en-IN";
  utter.rate = elderMode ? 0.88 : 0.95;
  window.speechSynthesis.speak(utter);
}

// ---------- My Medicines ----------
async function saveCurrentMedicine(data) {
  const med = data.medicine;
  await fetch("/api/saved", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      medicine_id: med.id,
      display_name: med.brand_examples.split(",")[0].trim(),
      salt: med.salt,
      strength: med.strength,
      expiry_raw: (data.extracted && data.extracted.expiry) || "",
      expiry_status: (data.expiry && data.expiry.status) || "unknown",
    }),
  });
  alert(currentLang === "hi" ? "दवा सेव हो गई!" : "Medicine saved to My Medicines!");
  loadSavedMedicines();
}

async function loadSavedMedicines() {
  const resp = await fetch("/api/saved");
  const data = await resp.json();
  const alertsBox = document.getElementById("interactionAlertsBox");
  const listEl = document.getElementById("savedMedsList");
  const isHi = currentLang === "hi";

  let alertsHtml = "";
  (data.duplicate_salts || []).forEach((d) => {
    alertsHtml += `<div class="danger-banner">${escapeHtml(isHi ? d.warning_hi : d.warning_en)}</div>`;
  });
  (data.interactions || []).forEach((i) => {
    alertsHtml += `
      <div class="danger-banner">
        <strong>${escapeHtml(i.salt_a)} + ${escapeHtml(i.salt_b)} (${escapeHtml(i.severity)}):</strong>
        ${escapeHtml(isHi ? (i.warning_hi || i.warning_en) : i.warning_en)}
        <br/><small>Source: <a href="${escapeHtml(i.source_url)}" target="_blank" rel="noopener">${escapeHtml(i.source_name)}</a></small>
      </div>`;
  });
  alertsBox.innerHTML = alertsHtml;

  const meds = data.saved_medicines || [];
  if (meds.length === 0) {
    listEl.innerHTML = `<p class="helper-text">${t("noSaved")}</p>`;
    return;
  }

  listEl.innerHTML = meds
    .map(
      (m) => `
      <div class="list-item">
        <div>
          <strong>${escapeHtml(m.display_name)}</strong> (${escapeHtml(m.strength)})<br/>
          <span>${escapeHtml(m.salt)}</span>
          ${m.expiry_raw ? `<br/><small>EXP: ${escapeHtml(m.expiry_raw)} (${escapeHtml(m.expiry_status)})</small>` : ""}
        </div>
        <button class="btn btn-danger" onclick="deleteSaved(${m.id})">${isHi ? "हटाएं" : "Remove"}</button>
      </div>`
    )
    .join("");
}

window.deleteSaved = async function (id) {
  await fetch(`/api/saved/${id}`, { method: "DELETE" });
  loadSavedMedicines();
};

// ---------- Reminders & Alarms ----------
async function requestNotificationPermission() {
  if (!("Notification" in window)) {
    alert("Browser notifications are not supported here.");
    return;
  }
  const perm = await Notification.requestPermission();
  alert(`Notification permission: ${perm}`);
}

async function saveReminder() {
  const medName = document.getElementById("remMedName").value.trim();
  const times = [
    document.getElementById("remTime1").value,
    document.getElementById("remTime2").value,
    document.getElementById("remTime3").value,
  ].filter(Boolean);

  if (!medName || times.length === 0) {
    alert(currentLang === "hi" ? "कृपया दवा का नाम और कम से कम एक समय चुनें।" : "Enter medicine name and at least one time.");
    return;
  }

  await fetch("/api/reminders", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ medicine_name: medName, times }),
  });

  document.getElementById("remMedName").value = "";
  loadReminders();
}

async function loadReminders() {
  const resp = await fetch("/api/reminders");
  const data = await resp.json();
  const listEl = document.getElementById("remindersList");
  const rems = data.reminders || [];

  if (rems.length === 0) {
    listEl.innerHTML = `<p class="helper-text">${t("noReminders")}</p>`;
    return;
  }

  listEl.innerHTML = rems
    .map(
      (r) => `
      <div class="list-item">
        <div>
          <strong>${escapeHtml(r.medicine_name)}</strong><br/>
          <span>Times: ${escapeHtml((r.times || []).join(", "))}</span>
        </div>
        <div class="btn-row">
          <button class="btn btn-success" onclick="logDoseNow(${r.id}, '${escapeJs(r.medicine_name)}', '${escapeJs((r.times || [])[0] || "now")}', 'taken')">${t("btnTaken")}</button>
          <button class="btn btn-warning" onclick="logDoseNow(${r.id}, '${escapeJs(r.medicine_name)}', '${escapeJs((r.times || [])[0] || "now")}', 'skipped')">${t("btnSkip")}</button>
          <button class="btn btn-danger" onclick="deleteReminder(${r.id})">X</button>
        </div>
      </div>`
    )
    .join("");
}

window.deleteReminder = async function (id) {
  await fetch(`/api/reminders/${id}`, { method: "DELETE" });
  loadReminders();
};

window.logDoseNow = async function (reminderId, medicineName, scheduledTime, status) {
  await fetch("/api/dose-logs", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      reminder_id: reminderId,
      medicine_name: medicineName,
      scheduled_time: scheduledTime,
      status,
    }),
  });
  loadHistory();
  alert(status === "taken" ? "Marked TAKEN!" : "Marked SKIPPED.");
};

async function checkDueReminders() {
  try {
    const resp = await fetch("/api/reminders");
    const data = await resp.json();
    const now = new Date();
    const hhmm = `${String(now.getHours()).padStart(2, "0")}:${String(now.getMinutes()).padStart(2, "0")}`;
    const todayStr = now.toISOString().slice(0, 10);

    for (const r of data.reminders || []) {
      for (const tm of r.times || []) {
        const key = `${r.id}_${todayStr}_${tm}`;
        if (tm === hhmm && !triggeredKeys.has(key)) {
          triggeredKeys.add(key);
          triggerAlarm(r, tm);
        }
      }
    }
  } catch (_) {}
}

function triggerAlarm(reminder, timeStr) {
  activeAlarmReminder = { id: reminder.id, name: reminder.medicine_name, time: timeStr };
  document.getElementById("alarmMedName").textContent = `${reminder.medicine_name} (${timeStr})`;
  document.getElementById("alarmBanner").classList.remove("hidden");

  playAlarmSound();
  if ("Notification" in window && Notification.permission === "granted") {
    navigator.serviceWorker.ready.then((reg) => {
      reg.showNotification("Medicine Strip Guardian", {
        body: `Time to take: ${reminder.medicine_name} (${timeStr})`,
        icon: "/static/icons/icon-192.svg",
      });
    }).catch(() => {});
  }
}

function playAlarmSound() {
  stopAlarmSound();
  const beep = () => {
    try {
      const ctx = new (window.AudioContext || window.webkitAudioContext)();
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();
      osc.type = "sine";
      osc.frequency.value = 660;
      gain.gain.value = 0.25;
      osc.connect(gain);
      gain.connect(ctx.destination);
      osc.start();
      osc.stop(ctx.currentTime + 0.35);
    } catch (_) {}
  };
  beep();
  alarmInterval = setInterval(beep, 2500);
}

function stopAlarmSound() {
  if (alarmInterval) {
    clearInterval(alarmInterval);
    alarmInterval = null;
  }
}

async function handleAlarmAction(status) {
  stopAlarmSound();
  document.getElementById("alarmBanner").classList.add("hidden");
  if (!activeAlarmReminder) return;
  await window.logDoseNow(
    activeAlarmReminder.id,
    activeAlarmReminder.name,
    activeAlarmReminder.time,
    status
  );
  activeAlarmReminder = null;
}

// ---------- History ----------
async function loadHistory() {
  const resp = await fetch("/api/dose-logs");
  const data = await resp.json();
  const isHi = currentLang === "hi";
  const guidance = data.missed_dose_guidance || {};
  document.getElementById("missedGuidanceText").textContent = isHi ? guidance.hi : guidance.en;

  const listEl = document.getElementById("historyList");
  const logs = data.logs || [];
  if (logs.length === 0) {
    listEl.innerHTML = `<p class="helper-text">${t("noHistory")}</p>`;
    return;
  }

  listEl.innerHTML = logs
    .map((l) => {
      const badgeCls = l.status === "taken" ? "badge-green" : l.status === "skipped" ? "badge-yellow" : "badge-red";
      return `
        <div class="list-item">
          <div>
            <strong>${escapeHtml(l.medicine_name)}</strong> (${escapeHtml(l.scheduled_time)})<br/>
            <small>${escapeHtml(l.logged_at)}</small>
          </div>
          <span class="badge ${badgeCls}">${escapeHtml(l.status.toUpperCase())}</span>
        </div>`;
    })
    .join("");
}

function escapeHtml(str) {
  return String(str || "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function escapeJs(str) {
  return String(str || "").replace(/'/g, "\\'");
}
