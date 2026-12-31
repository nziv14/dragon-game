// The online part of the website: sign-in (students, teachers, the admin, guests), the teacher and admin
// dashboards, and saving the game in Firebase. The game itself runs in index.html (window.dragonEngine).
import { initializeApp } from "https://www.gstatic.com/firebasejs/12.7.0/firebase-app.js";
import {
  getAuth, onAuthStateChanged, signInWithEmailAndPassword, signInAnonymously, createUserWithEmailAndPassword,
  signOut, sendEmailVerification, sendPasswordResetEmail,
} from "https://www.gstatic.com/firebasejs/12.7.0/firebase-auth.js";
import {
  getFirestore, doc, getDoc, setDoc, updateDoc, deleteDoc, collection, query, where, getDocs,
  serverTimestamp, increment,
} from "https://www.gstatic.com/firebasejs/12.7.0/firebase-firestore.js";
import { firebaseConfig, ADMIN_EMAIL } from "./firebase-config.js";

const app = initializeApp(firebaseConfig);
const auth = getAuth(app);
const db = getFirestore(app);
const ui = document.getElementById("cloud");
const GUEST_NAME = "אורח";
const SAVE_DELAY_MS = 5000;
const TICK_SECONDS = 60;

// ---------------------------------------------------------------- small helpers
function h(tag, attrs = {}, ...children) {
  const el = document.createElement(tag);
  for (const [key, value] of Object.entries(attrs)) {
    if (key === "class") el.className = value;
    else if (key.startsWith("on")) el.addEventListener(key.slice(2), value);
    else if (value !== false && value != null) el.setAttribute(key, value === true ? "" : value);
  }
  for (const child of children.flat()) {
    if (child != null && child !== false) el.append(child instanceof Node ? child : String(child));
  }
  return el;
}

function show(...children) {
  ui.replaceChildren(...children);
  ui.style.display = "block";
  ui.scrollTop = 0;
}

function hideUi() {
  ui.style.display = "none";
  ui.replaceChildren();
}

// The sign-in pages: the painted garden with the dragon and its pets, floating treats, math bubbles, a hen flying
// by, coins and sparkles, the three games, and a card with the form. Tapping the dragon asks a quick question.
const FLOATING_FOODS = ["apple", "strawberry", "cupcake", "donut", "cherries"];
const MATH_BUBBLES = ["3×4", "7×8", "12", "56", "½", "9×6", "24:6", "¾", "5×5", "42", "8×7", "36:4"];
const DRAGON_SAYS = ["בואו לשחק איתי!", "אני רעב לכפל! 🍎", "תעזרו לי לגדול! 🥚➜🐉", "יש לי כתר בחנות 👑",
  "מי ינצח את התרנגולות? 🐔", "נכין יחד פיצה? 🍕", "לחצו עליי! 😄"];
const GAMES = [["food_cake", "המשתה"], ["chicken", "התרנגולות"], ["food_pizza", "הפיצרייה"]];
const SPARKLES = 7;

function randomPick(list) {
  return list[Math.floor(Math.random() * list.length)];
}

function screen(title, ...body) {
  const say = h("div", { class: "say" }, DRAGON_SAYS[0]);
  const dragon = h("img", { class: "dragon", src: "sprites/dragon_young_green.png", alt: "", title: "לחצו עליי!" });
  const pals = h("div", { class: "pals" },
    h("img", { class: "pet flip", src: "sprites/pet_cat.png", alt: "" }),
    dragon,
    h("img", { class: "pet", src: "sprites/pet_dog.png", alt: "" }),
    say,
    Array.from({ length: SPARKLES }, (_, i) => h("span", { class: "spark", style: `--i:${i}` }, "✦")));
  let quiz = null, said = 0;
  const talk = setInterval(() => {
    if (!say.isConnected) {
      clearInterval(talk);
      return;
    }
    if (quiz) return;
    said = (said + 1) % DRAGON_SAYS.length;
    say.classList.remove("pop");
    void say.offsetWidth;  // restart the pop animation
    say.textContent = DRAGON_SAYS[said];
    say.classList.add("pop");
  }, 3500);
  dragon.addEventListener("click", () => {
    const a = 2 + Math.floor(Math.random() * 8), b = 2 + Math.floor(Math.random() * 8);
    quiz = `\u2066${a} × ${b}\u2069`;  // kept left-to-right inside the Hebrew sentence
    dragon.classList.remove("jump");
    void dragon.offsetWidth;
    dragon.classList.add("jump");
    say.textContent = `כמה זה ${quiz}? 🤔`;
    for (let i = 0; i < 8; i++) {
      const heart = h("span", { class: "heart", style: `--x:${Math.random() * 160 - 80}px;--d:${i * 60}ms` },
        randomPick(["💜", "⭐", "💚", "✨"]));
      pals.append(heart);
      setTimeout(() => heart.remove(), 1400);
    }
    const asked = quiz;
    setTimeout(() => {
      if (quiz !== asked || !say.isConnected) return;
      say.textContent = `\u2066${asked} = ${a * b}\u2069! 🎉`;
      setTimeout(() => { if (quiz === asked) quiz = null; }, 1800);
    }, 2200);
  });

  return h("div", { class: "home" },
    FLOATING_FOODS.map((food, i) => h("img", { class: `float f${i + 1}`, src: `sprites/food_${food}.png`, alt: "" })),
    MATH_BUBBLES.map((text, i) => h("span", {
      class: "bubble",
      style: `left:${4 + (i * 83) % 92}%;animation-delay:${-i * 1.7}s;animation-duration:${11 + (i * 7) % 8}s`,
    }, text)),
    h("img", { class: "hen", src: "sprites/chicken.png", alt: "" }),
    h("div", { class: "coin c1" }, "★"), h("div", { class: "coin c2" }, "★"), h("div", { class: "coin c3" }, "★"),
    h("div", { class: "hero" },
      h("h1", {}, [..."דרקון הכפל"].map((ch, i) => h("span", { style: `--i:${i}` }, ch))),
      h("div", { class: "tag" }, "מגדלים דרקון בעזרת כפל, חילוק ושברים!"),
      pals,
      h("div", { class: "games" }, GAMES.map(([img, name]) =>
        h("div", { class: "game" }, h("img", { src: `sprites/${img}.png`, alt: "" }), h("span", {}, name))))),
    h("div", { class: "card" }, h("h2", {}, title), ...body));
}

function message(text, kind = "info") {
  return h("div", { class: "msg " + kind }, text);
}

function field(label, input) {
  return h("label", { class: "field" }, h("span", {}, label), input);
}

function button(text, onclick, kind = "") {
  return h("button", { class: "btn " + kind, type: "button", onclick }, text);
}

// Runs an action, showing "working" on the button and any error in `out`.
async function busy(btn, out, action) {
  btn.disabled = true;
  out.replaceChildren();
  try {
    await action();
  } catch (error) {
    console.error(error);
    out.replaceChildren(message(explain(error), "error"));
  } finally {
    btn.disabled = false;
  }
}

function explain(error) {
  const code = error && error.code || "";
  const known = {
    "auth/invalid-credential": "הסיסמה לא נכונה",
    "auth/wrong-password": "הסיסמה לא נכונה",
    "auth/user-not-found": "לא מצאנו את המשתמש",
    "auth/invalid-email": "כתובת המייל לא תקינה",
    "auth/weak-password": "הסיסמה צריכה להיות לפחות 6 תווים",
    "auth/email-already-in-use": "כבר יש חשבון עם המייל הזה",
    "auth/too-many-requests": "יותר מדי ניסיונות. נסו שוב בעוד כמה דקות",
    "auth/network-request-failed": "אין חיבור לאינטרנט",
    "permission-denied": "אין הרשאה לפעולה הזאת",
    "unavailable": "אין חיבור לאינטרנט",
  };
  return known[code] || (error && error.message) || "משהו השתבש";
}

const NAME_RE = /^[\p{L}\p{N} _.\-]{2,12}$/u;

function normName(text) {
  return text.trim().replace(/\s+/g, " ").toLowerCase();
}

function checkName(name) {
  if (!NAME_RE.test(name)) throw new Error("שם משתמש: 2 עד 12 אותיות או ספרות");
}

// Accounts sign in with a username: each one gets a made-up email of its own (never used for mail).
function emailFor(name) {
  const hex = [...new TextEncoder().encode(name)].map(b => b.toString(16).padStart(2, "0")).join("");
  return `u${hex}.${Date.now().toString(36)}@${firebaseConfig.authDomain}`;
}

function newPassword() {
  const words = ["dragon", "tiger", "panda", "koala", "zebra", "eagle", "lion", "otter", "shark", "whale"];
  return words[Math.floor(Math.random() * words.length)] + (10 + Math.floor(Math.random() * 90));
}

function minutes(seconds) {
  const m = Math.round((seconds || 0) / 60);
  return m < 60 ? `${m} דק'` : `${Math.floor(m / 60)} שע' ${m % 60} דק'`;
}

function when(ts) {
  if (!ts || !ts.toDate) return "—";
  return ts.toDate().toLocaleString("he-IL", { day: "numeric", month: "numeric", hour: "2-digit", minute: "2-digit" });
}

// ---------------------------------------------------------------- accounts
let creatorApp = null;

// A new sign-in made on the side, so whoever creates it (a teacher or the admin) stays signed in.
async function createLogin(email, password) {
  creatorApp = creatorApp || initializeApp(firebaseConfig, "creator");
  const creatorAuth = getAuth(creatorApp);
  const cred = await createUserWithEmailAndPassword(creatorAuth, email, password);
  await signOut(creatorAuth);
  return cred.user.uid;
}

async function createAccount({ username, password, role, teacherUid = null, classId = null }) {
  const name = normName(username);
  checkName(name);
  if ((await getDoc(doc(db, "usernames", name))).exists()) throw new Error("שם המשתמש הזה כבר תפוס");
  const email = emailFor(name);
  const uid = await createLogin(email, password);
  await setDoc(doc(db, "users", uid), {
    username: name, role, active: true, teacherUid, classId, createdAt: serverTimestamp(),
    createdBy: auth.currentUser.uid,
  });
  await setDoc(doc(db, "usernames", name), { email, uid, role, teacherUid });
  return name;
}

// Firebase can't change someone else's password on the free plan, so a "new password" is a new sign-in
// for the same username, and the account (progress, class, students) moves to it.
async function resetPassword(uid, password) {
  const user = (await getDoc(doc(db, "users", uid))).data();
  const progress = await getDoc(doc(db, "progress", uid));
  const email = emailFor(user.username);
  const newUid = await createLogin(email, password);
  await setDoc(doc(db, "users", newUid), { ...user, createdAt: serverTimestamp() });
  if (progress.exists()) await setDoc(doc(db, "progress", newUid), progress.data());
  if (user.role === "teacher") {
    for (const c of (await getDocs(query(collection(db, "classes"), where("teacherUid", "==", uid)))).docs) {
      await updateDoc(c.ref, { teacherUid: newUid });
    }
    for (const s of (await getDocs(query(collection(db, "users"), where("teacherUid", "==", uid)))).docs) {
      await updateDoc(s.ref, { teacherUid: newUid });
      await updateDoc(doc(db, "usernames", s.data().username), { teacherUid: newUid });
    }
  }
  await setDoc(doc(db, "usernames", user.username), {
    email, uid: newUid, role: user.role, teacherUid: user.teacherUid || null,
  });
  if (progress.exists()) await deleteDoc(doc(db, "progress", uid));
  await deleteDoc(doc(db, "users", uid));
}

async function deleteAccount(uid) {
  const user = (await getDoc(doc(db, "users", uid))).data();
  if (user.role === "teacher") {
    const students = await getDocs(query(collection(db, "users"), where("teacherUid", "==", uid)));
    if (!students.empty) throw new Error("קודם צריך למחוק או להעביר את התלמידים של המורה");
  }
  await deleteDoc(doc(db, "progress", uid)).catch(() => {});
  await deleteDoc(doc(db, "usernames", user.username)).catch(() => {});
  await deleteDoc(doc(db, "users", uid));
}

async function setActive(uid, active) {
  await updateDoc(doc(db, "users", uid), { active });
}

// ---------------------------------------------------------------- sign in
function showLogin(note) {
  const name = h("input", { autocomplete: "username", dir: "auto" });
  const pass = h("input", { type: "password", autocomplete: "current-password" });
  const out = h("div");
  const go = button("כניסה", () => busy(go, out, async () => {
    const snap = await getDoc(doc(db, "usernames", normName(name.value)));
    if (!snap.exists()) throw new Error("לא מצאנו את שם המשתמש");
    await signInWithEmailAndPassword(auth, snap.data().email, pass.value);
  }), "primary");
  pass.addEventListener("keydown", e => { if (e.key === "Enter") go.click(); });
  const guest = button("משחק כאורח", () => busy(guest, out, () => signInAnonymously(auth)), "green");
  show(screen("כניסה למשחק",
    note ? message(note) : null,
    field("שם משתמש", name),
    field("סיסמה", pass),
    go, out,
    h("div", { class: "or" }, "או"),
    guest,
    h("p", { class: "small" }, "תלמידים מקבלים שם משתמש וסיסמה מהמורה."),
    h("a", { class: "link", href: "#", onclick: e => { e.preventDefault(); showAdminLogin(); } }, "כניסת מנהל"),
  ));
  name.focus();
}

function showAdminLogin() {
  const email = h("input", { type: "email", autocomplete: "email", dir: "ltr", value: ADMIN_EMAIL });
  const pass = h("input", { type: "password", autocomplete: "current-password" });
  const out = h("div");
  const go = button("כניסה", () => busy(go, out, () => signInWithEmailAndPassword(auth, email.value.trim(), pass.value)),
    "primary");
  const create = button("יצירת חשבון מנהל (בפעם הראשונה)", () => busy(create, out, async () => {
    if (email.value.trim().toLowerCase() !== ADMIN_EMAIL) throw new Error("רק " + ADMIN_EMAIL + " יכול להיות מנהל");
    const cred = await createUserWithEmailAndPassword(auth, email.value.trim(), pass.value);
    await sendEmailVerification(cred.user);
  }));
  const forgot = button("שכחתי סיסמה", () => busy(forgot, out, async () => {
    await sendPasswordResetEmail(auth, email.value.trim());
    out.replaceChildren(message("שלחנו מייל לאיפוס הסיסמה", "ok"));
  }));
  show(screen("כניסת מנהל", field("מייל", email), field("סיסמה", pass), go, out, create, forgot,
    h("a", { class: "link", href: "#", onclick: e => { e.preventDefault(); showLogin(); } }, "חזרה")));
}

function showVerify(user) {
  const out = h("div");
  const check = button("אישרתי את המייל", () => busy(check, out, async () => {
    await user.reload();
    await user.getIdToken(true);
    if (!auth.currentUser.emailVerified) throw new Error("המייל עוד לא אושר");
    await route(auth.currentUser);
  }), "primary");
  const again = button("לשלוח שוב", () => busy(again, out, async () => {
    await sendEmailVerification(user);
    out.replaceChildren(message("נשלח שוב", "ok"));
  }));
  show(screen("אישור מייל",
    message(`שלחנו מייל ל-${user.email}. לוחצים על הקישור שבו ואז על "אישרתי את המייל".`),
    check, again, out, button("יציאה", () => signOut(auth))));
}

async function route(user) {
  if (!user) {
    stopPlaying();
    showLogin();
    return;
  }
  if (user.isAnonymous) {
    const ref = doc(db, "users", user.uid);
    if (!(await getDoc(ref)).exists()) {
      await setDoc(ref, { username: GUEST_NAME, role: "guest", active: true, createdAt: serverTimestamp() });
    }
    await play(user, GUEST_NAME);
    return;
  }
  if (user.email === ADMIN_EMAIL) {
    if (!user.emailVerified) {
      showVerify(user);
      return;
    }
    const ref = doc(db, "users", user.uid);
    if (!(await getDoc(ref)).exists()) {
      await setDoc(ref, { username: "מנהל", role: "admin", active: true, createdAt: serverTimestamp() });
    }
    await showAdmin();
    return;
  }
  const snap = await getDoc(doc(db, "users", user.uid));
  if (!snap.exists()) {
    await signOut(auth);
    showLogin("החשבון לא נמצא. פנו למורה.");
    return;
  }
  const me = snap.data();
  if (!me.active) {
    await signOut(auth);
    showLogin(me.role === "student" ? "החשבון הושבת. פנו למורה." : "החשבון הושבת. פנו למנהל.");
    return;
  }
  if (me.role === "teacher") await showTeacher(me);
  else await play(user, me.username);
}

onAuthStateChanged(auth, user => route(user).catch(error => {
  console.error(error);
  show(screen("אופס", message(explain(error), "error"), button("לנסות שוב", () => location.reload(), "primary")));
}));

// ---------------------------------------------------------------- playing (students, guests, teachers, the admin)
let pending = null, saveTimer = null, tickTimer = null, playingUid = null;

async function flush() {
  clearTimeout(saveTimer);
  saveTimer = null;
  if (!pending || !playingUid) return;
  const data = pending;
  pending = null;
  await setDoc(doc(db, "progress", playingUid), data, { merge: true });
}

function stopPlaying() {
  clearInterval(tickTimer);
  tickTimer = null;
}

async function play(user, name) {
  const ref = doc(db, "progress", user.uid);
  const snap = await getDoc(ref);
  let save = snap.exists() && snap.data().save || null;
  if (!save) save = await askToImport(name);
  hideUi();
  playingUid = user.uid;
  const stats = { sessions: increment(1), lastPlayed: serverTimestamp() };
  if (!(snap.exists() && snap.data().stats && snap.data().stats.firstPlayed)) stats.firstPlayed = serverTimestamp();
  setDoc(ref, { stats }, { merge: true }).catch(console.error);
  tickTimer = setInterval(() => {
    if (document.visibilityState === "visible") {
      setDoc(ref, { stats: { playSeconds: increment(TICK_SECONDS), lastPlayed: serverTimestamp() } }, { merge: true })
        .catch(console.error);
    }
  }, TICK_SECONDS * 1000);
  await window.dragonEngine.start({
    name,
    save,
    onSave(saveJson, summaryJson) {
      pending = { save: saveJson, summary: JSON.parse(summaryJson), savedAt: serverTimestamp() };
      clearTimeout(saveTimer);
      saveTimer = setTimeout(() => flush().catch(console.error), SAVE_DELAY_MS);
    },
    async signOut() {
      await flush().catch(console.error);
      stopPlaying();
      await signOut(auth);
      location.reload();
    },
  });
}

document.addEventListener("visibilitychange", () => {
  if (document.visibilityState === "hidden") flush().catch(console.error);
});

// A new account on a device that already has players: offer to continue with one of them.
function askToImport(name) {
  let local = null;
  try {
    local = JSON.parse(localStorage.getItem("dragon_game_save") || "null");
  } catch (error) {
    local = null;
  }
  const players = local && local.players ? Object.values(local.players) : [];
  if (!players.length) return Promise.resolve(null);
  return new Promise(resolve => {
    const choices = players.map(p => button(`${p.name} (${p.total_score} נקודות)`, () => {
      resolve(JSON.stringify(Object.assign({}, p, { name })));
    }));
    show(screen("להמשיך מהתקדמות שמורה?",
      h("p", {}, "במכשיר הזה כבר שיחקו. אפשר להעביר את ההתקדמות של אחד השחקנים לחשבון שלך:"),
      ...choices,
      button("להתחיל מההתחלה", () => resolve(null), "primary")));
  });
}

// ---------------------------------------------------------------- dashboards
async function loadProgress(uids) {
  const out = {};
  await Promise.all(uids.map(async uid => {
    const snap = await getDoc(doc(db, "progress", uid)).catch(() => null);
    out[uid] = snap && snap.exists() ? snap.data() : {};
  }));
  return out;
}

function topBar(name) {
  return h("div", { class: "topbar" },
    h("h1", {}, `שלום, ${name}`),
    h("div", {},
      button("לשחק", () => play(auth.currentUser, name).catch(console.error), "primary"),
      button("יציאה", () => signOut(auth))));
}

const STUDENT_COLUMNS = ["שם משתמש", "כיתה", "פעיל", "כניסות", "זמן משחק", "משחק אחרון", "נקודות", "דרגה",
  "שליטה בלוח", "דיוק", "טעויות פתוחות", "טעויות שתוקנו", ""];

function studentRow(uid, user, progress, className, actions) {
  const s = progress.summary || {};
  const st = progress.stats || {};
  return h("tr", { class: user.active ? "" : "off" },
    h("td", {}, h("b", {}, user.username)),
    h("td", {}, className || "—"),
    h("td", {}, user.active ? "✔" : "✖"),
    h("td", {}, st.sessions || 0),
    h("td", {}, minutes(st.playSeconds)),
    h("td", {}, when(st.lastPlayed)),
    h("td", {}, s.score ?? 0),
    h("td", {}, s.rank || "—"),
    h("td", {}, s.mastered != null ? `${s.mastered}/${s.mastered_of}` : "—"),
    h("td", {}, s.answered ? s.accuracy + "%" : "—"),
    h("td", {}, (s.open_mistakes || []).length),
    h("td", {}, (s.fixed_mistakes || []).length),
    h("td", { class: "actions" }, actions));
}

function table(columns, rows) {
  return h("div", { class: "tablewrap" }, h("table", {},
    h("thead", {}, h("tr", {}, columns.map(c => h("th", {}, c)))),
    h("tbody", {}, rows.length ? rows : h("tr", {}, h("td", { colspan: columns.length }, "אין עדיין")))));
}

function details(user, progress) {
  const s = progress.summary || {};
  const st = progress.stats || {};
  const stars = (s.stars || []).map((n, i) => h("li", {}, `${s.levels[i]}: ${"★".repeat(n)}${"☆".repeat(3 - n)}`));
  const list = (items, empty) => items && items.length ? h("div", { class: "chips" }, items.map(t => h("span", {}, t)))
    : h("p", { class: "small" }, empty);
  return h("div", { class: "details" },
    h("h2", {}, `פרטים: ${user.username}`),
    h("div", { class: "grid" },
      h("div", {}, h("b", {}, "כניסות: "), st.sessions || 0),
      h("div", {}, h("b", {}, "זמן משחק: "), minutes(st.playSeconds)),
      h("div", {}, h("b", {}, "משחק ראשון: "), when(st.firstPlayed)),
      h("div", {}, h("b", {}, "משחק אחרון: "), when(st.lastPlayed)),
      h("div", {}, h("b", {}, "סיבובים: "), s.rounds ?? 0),
      h("div", {}, h("b", {}, "תשובות נכונות: "), `${s.correct ?? 0} מתוך ${s.answered ?? 0}`),
      h("div", {}, h("b", {}, "רצף שיא: "), s.best_streak ?? 0),
      h("div", {}, h("b", {}, "שיא נגד השעון: "), s.best_time_attack ?? 0),
      h("div", {}, h("b", {}, "ימים ברצף: "), s.day_streak ?? 0),
      h("div", {}, h("b", {}, "הישגים: "), s.achievements ?? 0)),
    h("h3", {}, "שלבים"), stars.length ? h("ul", { class: "stars" }, stars) : h("p", { class: "small" }, "עוד לא שיחק"),
    h("h3", {}, "טעויות שעוד צריך לתרגל"), list(s.open_mistakes, "אין טעויות פתוחות"),
    h("h3", {}, "טעויות שתוקנו"), list(s.fixed_mistakes, "עוד אין"));
}

// Buttons shared by the teacher and admin tables.
function accountActions(uid, user, progress, refresh, detailBox) {
  const out = detailBox;
  const actions = [
    button("פרטים", () => { out.replaceChildren(details(user, progress)); out.scrollIntoView({ behavior: "smooth" }); }),
    button("סיסמה חדשה", async e => {
      const password = prompt(`סיסמה חדשה ל-${user.username} (לפחות 6 תווים):`, newPassword());
      if (!password) return;
      await busy(e.target, out, async () => {
        await resetPassword(uid, password);
        await refresh(message(`הסיסמה החדשה של ${user.username}: ${password}`, "ok"));
      });
    }),
    button(user.active ? "השבתה" : "הפעלה", e => busy(e.target, out, async () => {
      await setActive(uid, !user.active);
      await refresh();
    })),
    button("מחיקה", e => {
      if (!confirm(`למחוק את ${user.username} ואת כל ההתקדמות שלו?`)) return;
      busy(e.target, out, async () => {
        await deleteAccount(uid);
        await refresh(message(`${user.username} נמחק`, "ok"));
      });
    }, "danger"),
  ];
  return actions;
}

async function showTeacher(me, note, classId) {
  const uid = auth.currentUser.uid;
  const classes = (await getDocs(query(collection(db, "classes"), where("teacherUid", "==", uid)))).docs
    .map(d => ({ id: d.id, ...d.data() })).sort((a, b) => a.name.localeCompare(b.name, "he"));
  const students = (await getDocs(query(collection(db, "users"), where("teacherUid", "==", uid)))).docs
    .map(d => ({ uid: d.id, ...d.data() })).sort((a, b) => a.username.localeCompare(b.username, "he"));
  const progress = await loadProgress(students.map(s => s.uid));
  const selected = classes.find(c => c.id === classId) || classes[0];
  const refresh = n => showTeacher(me, n, selected && selected.id);
  const out = h("div");
  const detailBox = h("div");

  const className = h("input", { placeholder: "למשל: ד'2" });
  const addClass = button("כיתה חדשה", () => busy(addClass, out, async () => {
    if (!className.value.trim()) throw new Error("צריך לכתוב שם לכיתה");
    const ref = doc(collection(db, "classes"));
    await setDoc(ref, { name: className.value.trim(), teacherUid: uid, createdAt: serverTimestamp() });
    await showTeacher(me, message("הכיתה נוצרה", "ok"), ref.id);
  }));
  const tabs = h("div", { class: "tabs" }, classes.map(c =>
    button(`${c.name} (${students.filter(s => s.classId === c.id).length})`,
      () => showTeacher(me, null, c.id), c === selected ? "primary" : "")));

  let body = h("p", {}, "מתחילים ביצירת כיתה, ואז מוסיפים אליה תלמידים.");
  if (selected) {
    const user = h("input", { autocomplete: "off", dir: "auto" });
    const pass = h("input", { autocomplete: "off", dir: "ltr", value: newPassword() });
    const add = button("הוספת תלמיד", () => busy(add, out, async () => {
      const name = await createAccount({
        username: user.value, password: pass.value, role: "student", teacherUid: uid, classId: selected.id,
      });
      await refresh(message(`התלמיד נוסף! שם משתמש: ${name} · סיסמה: ${pass.value} (כדאי לרשום ולמסור לתלמיד)`, "ok"));
    }), "primary");
    const inClass = students.filter(s => s.classId === selected.id);
    const rows = inClass.map(s => studentRow(s.uid, s, progress[s.uid], selected.name,
      accountActions(s.uid, s, progress[s.uid], refresh, detailBox)));
    body = h("div", {},
      h("h2", {}, `כיתה ${selected.name}`),
      h("div", { class: "row" }, field("שם משתמש לתלמיד", user), field("סיסמה", pass), add),
      table(STUDENT_COLUMNS, rows));
  }
  show(h("div", { class: "dash" },
    topBar(me.username),
    note || null, out,
    h("div", { class: "row" }, tabs, field("שם כיתה", className), addClass),
    body, detailBox));
}

async function showAdmin(note, tab = "teachers") {
  const [users, classes, progressDocs] = await Promise.all([
    getDocs(collection(db, "users")), getDocs(collection(db, "classes")), getDocs(collection(db, "progress"))]);
  const all = users.docs.map(d => ({ uid: d.id, ...d.data() }));
  const byUid = Object.fromEntries(all.map(u => [u.uid, u]));
  const classNames = Object.fromEntries(classes.docs.map(d => [d.id, d.data().name]));
  const progress = Object.fromEntries(progressDocs.docs.map(d => [d.id, d.data()]));
  const refresh = (n, t = tab) => showAdmin(n, t);
  const out = h("div");
  const detailBox = h("div");
  const tabs = h("div", { class: "tabs" }, [["teachers", "מורים"], ["users", "כל התלמידים"], ["guests", "אורחים"]]
    .map(([key, title]) => button(title, () => showAdmin(null, key), key === tab ? "primary" : "")));

  let body;
  if (tab === "teachers") {
    const user = h("input", { autocomplete: "off", dir: "auto" });
    const pass = h("input", { autocomplete: "off", dir: "ltr", value: newPassword() });
    const add = button("הוספת מורה", () => busy(add, out, async () => {
      const name = await createAccount({ username: user.value, password: pass.value, role: "teacher" });
      await refresh(message(`המורה נוסף! שם משתמש: ${name} · סיסמה: ${pass.value}`, "ok"));
    }), "primary");
    const teachers = all.filter(u => u.role === "teacher").sort((a, b) => a.username.localeCompare(b.username, "he"));
    const rows = teachers.map(t => h("tr", { class: t.active ? "" : "off" },
      h("td", {}, h("b", {}, t.username)),
      h("td", {}, t.active ? "✔" : "✖"),
      h("td", {}, classes.docs.filter(c => c.data().teacherUid === t.uid).map(c => c.data().name).join(", ") || "—"),
      h("td", {}, all.filter(u => u.teacherUid === t.uid).length),
      h("td", { class: "actions" }, accountActions(t.uid, t, progress[t.uid] || {}, n => refresh(n), detailBox).slice(1))));
    body = h("div", {},
      h("div", { class: "row" }, field("שם משתמש למורה", user), field("סיסמה", pass), add),
      table(["מורה", "פעיל", "כיתות", "תלמידים", ""], rows));
  } else if (tab === "users") {
    const students = all.filter(u => u.role === "student")
      .sort((a, b) => a.username.localeCompare(b.username, "he"));
    const rows = students.map(s => studentRow(s.uid, s, progress[s.uid] || {},
      `${classNames[s.classId] || "—"} (${(byUid[s.teacherUid] || {}).username || "?"})`,
      accountActions(s.uid, s, progress[s.uid] || {}, n => refresh(n, "users"), detailBox)));
    body = table(STUDENT_COLUMNS, rows);
  } else {
    const guests = all.filter(u => u.role === "guest");
    const stats = guests.map(g => (progress[g.uid] || {}).stats || {});
    const total = (key) => stats.reduce((sum, st) => sum + (st[key] || 0), 0);
    const rows = guests.map(g => {
      const p = progress[g.uid] || {};
      return h("tr", {}, h("td", {}, when(g.createdAt)), h("td", {}, (p.stats || {}).sessions || 0),
        h("td", {}, minutes((p.stats || {}).playSeconds)), h("td", {}, when((p.stats || {}).lastPlayed)),
        h("td", {}, (p.summary || {}).score ?? 0),
        h("td", {}, button("פרטים", () => detailBox.replaceChildren(details({ username: GUEST_NAME }, p)))));
    });
    body = h("div", {},
      h("div", { class: "grid totals" },
        h("div", {}, h("b", {}, "אורחים: "), guests.length),
        h("div", {}, h("b", {}, "כניסות: "), total("sessions")),
        h("div", {}, h("b", {}, "זמן משחק: "), minutes(total("playSeconds")))),
      table(["נוצר", "כניסות", "זמן משחק", "משחק אחרון", "נקודות", ""], rows));
  }
  show(h("div", { class: "dash" },
    topBar("מנהל"),
    h("div", { class: "grid totals" },
      h("div", {}, h("b", {}, "מורים: "), all.filter(u => u.role === "teacher").length),
      h("div", {}, h("b", {}, "תלמידים: "), all.filter(u => u.role === "student").length),
      h("div", {}, h("b", {}, "אורחים: "), all.filter(u => u.role === "guest").length),
      h("div", {}, h("b", {}, "כיתות: "), classes.size)),
    note || null, out, tabs, body, detailBox));
}
