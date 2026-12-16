// Push-to-talk helpdesk page. Everything the model writes is shown with textContent,
// never innerHTML, so a poisoned answer is displayed, not run.
"use strict";

const $ = (id) => document.getElementById(id);
let token = null; // kept in memory only: reloading the page logs you out
let stream = null;
let recorder = null;
let chunks = [];
let pressedAt = 0;

function show(role, text, tag) {
  const item = document.createElement("li");
  item.className = role;
  if (tag) {
    const label = document.createElement("span");
    label.className = "tag";
    label.textContent = tag;
    item.append(label);
  }
  item.append(document.createTextNode(text));
  $("messages").append(item);
  item.scrollIntoView({ block: "end", behavior: "smooth" });
}

function status(text) { $("status").textContent = text; }

function busy(on) {
  for (const id of ["talk", "message"]) $(id).disabled = on;
  $("text-form").querySelector("button").disabled = on;
}

async function call(path, options) {
  const response = await fetch(path, {
    ...options,
    headers: { ...(options.headers || {}), Authorization: `Bearer ${token}` },
  });
  const body = await response.json().catch(() => ({}));
  if (response.status === 401 && token) logOut("Your session ended. Please log in again.");
  if (!response.ok) throw new Error(body.detail || `Request failed (${response.status})`);
  return body;
}

$("login-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  $("login-error").textContent = "";
  const response = await fetch("/api/login", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ employee_id: $("employee-id").value }),
  });
  const body = await response.json().catch(() => ({}));
  if (!response.ok) { $("login-error").textContent = body.detail || "Login failed."; return; }
  token = body.token;
  $("who").textContent = `Logged in as ${body.employee_id} (${body.role})`;
  $("login-form").hidden = true;
  $("chat").hidden = false;
  $("messages").replaceChildren();
  status("Hold the button and ask a question, or type one.");
  $("talk").focus();
});

function logOut(message) {
  token = null;
  if (stream) { stream.getTracks().forEach((track) => track.stop()); stream = null; }
  $("chat").hidden = true;
  $("login-form").hidden = false;
  $("who").textContent = "";
  $("login-error").textContent = message || "";
}
$("logout").addEventListener("click", () => logOut());

$("text-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const message = $("message").value.trim();
  if (!message) return;
  $("message").value = "";
  show("user", message);
  busy(true);
  status("Thinking…");
  try {
    const body = await call("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message }),
    });
    show("agent", body.answer);
    status("");
  } catch (error) {
    status(error.message);
  } finally {
    busy(false);
    $("message").focus();
  }
});

// Browsers record in different formats; Whisper reads the format from the file name.
function recordingFormat() {
  const options = [["audio/webm;codecs=opus", "webm"], ["audio/webm", "webm"], ["audio/mp4", "m4a"], ["audio/ogg", "ogg"]];
  return options.find(([type]) => MediaRecorder.isTypeSupported(type)) || ["", "webm"];
}

async function startRecording() {
  if (recorder || $("talk").disabled) return;
  pressedAt = Date.now();
  try {
    stream = stream || await navigator.mediaDevices.getUserMedia({ audio: true });
  } catch {
    status("Microphone access was refused. Allow it in the browser, or type instead.");
    return;
  }
  if (!pressedAt) return; // released while the browser was asking for permission
  const [type] = recordingFormat();
  recorder = new MediaRecorder(stream, type ? { mimeType: type } : {});
  chunks = [];
  recorder.ondataavailable = (event) => chunks.push(event.data);
  recorder.start();
  $("talk").classList.add("recording");
  $("talk").textContent = "Listening… release to send";
  status("");
}

function stopRecording() {
  const heldFor = Date.now() - pressedAt;
  pressedAt = 0;
  if (!recorder) return;
  const active = recorder;
  recorder = null;
  $("talk").classList.remove("recording");
  $("talk").textContent = "Hold to talk";
  active.onstop = () => {
    if (heldFor < 400) { status("Hold the button while you speak."); return; }
    sendRecording(new Blob(chunks, { type: active.mimeType }));
  };
  active.stop();
}

async function sendRecording(blob) {
  const [, extension] = recordingFormat();
  const form = new FormData();
  form.append("audio", blob, `question.${extension}`);
  busy(true);
  status("Listening to your question…");
  try {
    const body = await call("/api/voice", { method: "POST", body: form });
    if (body.question) show("user", body.question, "Spoken");
    show("agent", body.answer);
    status(body.audio_base64 ? "" : "Speech is unavailable right now; here is the text.");
    if (body.audio_base64) play(body.audio_base64);
  } catch (error) {
    status(error.message);
  } finally {
    busy(false);
  }
}

function play(base64) {
  const bytes = Uint8Array.from(atob(base64), (c) => c.charCodeAt(0));
  const url = URL.createObjectURL(new Blob([bytes], { type: "audio/wav" }));
  const audio = new Audio(url);
  audio.onended = () => URL.revokeObjectURL(url);
  audio.play().catch(() => status("The browser blocked playback; the answer is above."));
}

// Mouse, touch and pen all send pointer events; Space or Enter works from the keyboard.
const talk = $("talk");
talk.addEventListener("pointerdown", (event) => { talk.setPointerCapture(event.pointerId); startRecording(); });
talk.addEventListener("pointerup", stopRecording);
talk.addEventListener("pointercancel", stopRecording);
talk.addEventListener("keydown", (event) => {
  if ((event.key === " " || event.key === "Enter") && !event.repeat) { event.preventDefault(); startRecording(); }
});
talk.addEventListener("keyup", (event) => {
  if (event.key === " " || event.key === "Enter") { event.preventDefault(); stopRecording(); }
});
