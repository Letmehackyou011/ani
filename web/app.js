"use strict";

const messenger = document.querySelector("#messenger");
const messages = document.querySelector("#messages");
const composer = document.querySelector("#composer");
const input = document.querySelector("#message");
const status = document.querySelector("#status");
const serviceDialog = document.querySelector("#service-dialog");
const serviceTitle = document.querySelector("#service-title");
const serviceOptions = document.querySelector("#service-options");
const settingsDialog = document.querySelector("#settings-dialog");
const attachmentDialog = document.querySelector("#attachment-dialog");
const switchAccount = document.querySelector("#switch");
const sidebarSwitch = document.querySelector("#sidebar-switch");
const controls = [document.querySelector("#reset"), switchAccount, sidebarSwitch,
  document.querySelector("#send"), document.querySelector("#suggestions")];
const clock = new Intl.DateTimeFormat(undefined, { hour: "numeric", minute: "2-digit" });

let state = {};
let busy = false;
let latestReply;

function element(tag, className, value) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (value) node.textContent = value;
  return node;
}

function timestamp(outgoing = false) {
  const now = new Date();
  const time = element("time", "", clock.format(now));
  time.dateTime = now.toISOString();
  if (outgoing) {
    const indicator = element("span", "", "\u2713");
    indicator.setAttribute("aria-label", "Sent");
    time.append(indicator);
  }
  return time;
}

function todayLabel() {
  const date = element("div", "chat-date", "Today");
  return date;
}

function choiceButton(label, onClick) {
  const button = element("button", "", label);
  button.type = "button";
  button.addEventListener("click", onClick);
  return button;
}

function sendChoice(choice, prompt) {
  return send(choice.id, choice.label, { focus: true, prompt });
}

function showServiceList(title, choices, prompt) {
  serviceTitle.textContent = title;
  serviceOptions.replaceChildren(...choices.map(choice => choiceButton(choice.label, () => {
    serviceDialog.close();
    sendChoice(choice, prompt);
  })));
  serviceDialog.showModal();
}

function addOptions(card, buttons) {
  const options = element("div", "options");
  options.append(...buttons);
  card.append(options);
}

function render(reply) {
  const group = element("div", "message-group");
  const card = element("article", "bubble received");
  card.append(element("h3", "", reply.title), element("p", "", reply.body));
  if (reply.report) {
    const link = element("a", "report", "Download sample PDF");
    link.href = reply.report;
    link.download = "";
    card.append(link);
  }
  card.append(timestamp());
  group.append(card);
  if (reply.options.length > 3) {
    const label = reply.state.screen === "menu" ? "Main Menu" :
      reply.state.screen === "accounts" ? "Choose an account" : "View options";
    const listButton = choiceButton(label, () => showServiceList(reply.title, reply.options, reply));
    listButton.setAttribute("aria-label", label);
    listButton.setAttribute("aria-haspopup", "dialog");
    addOptions(card, [listButton]);
  } else if (reply.options.length) {
    addOptions(card, reply.options.map(choice => choiceButton(choice.label, () => sendChoice(choice, reply))));
  }
  messages.append(group);
  return group;
}

async function send(message, label, { reset = false, focus = false, prompt = null } = {}) {
  if (busy) return false;
  busy = true;
  status.hidden = true;
  controls.forEach(control => control.disabled = true);
  messages.setAttribute("aria-busy", "true");
  const activeOptions = [...messages.querySelectorAll(".options button:enabled")];
  activeOptions.forEach(button => button.disabled = true);
  try {
    const response = await fetch("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message, state: reset ? {} : state }),
    });
    if (!response.ok) throw new Error("Chat request failed");
    const reply = await response.json();
    if (reset || !messages.children.length) messages.replaceChildren(todayLabel());
    if (label) {
      const outgoing = element("div", "bubble sent");
      if (prompt) {
        const quote = element("blockquote", "quoted");
        quote.append(element("strong", "", prompt.title), element("span", "", prompt.body));
        outgoing.append(quote);
      }
      outgoing.append(element("p", "", label), timestamp(true));
      messages.append(outgoing);
    }
    const group = render(reply);
    latestReply = reply;
    state = reply.state;
    refreshSearch();
    document.querySelector("#chat-subtitle").textContent = reply.profile
      ? reply.profile + " \u00b7 Sample account"
      : "ABCDE Bank \u00b7 Demo";
    document.querySelector("#sidebar-profile").textContent = reply.profile || "Sample account";
    sidebarSwitch.textContent = switchAccount.textContent = reply.profile
      ? "Switch sample account" : "Choose a sample account";
    messages.scrollTop = messages.scrollHeight;
    if (focus) group.querySelector("button")?.focus({ preventScroll: true });
    return true;
  } catch {
    activeOptions.forEach(button => button.disabled = false);
    status.textContent = "Could not reach the demo server. Try again.";
    status.hidden = false;
    return false;
  } finally {
    busy = false;
    controls.forEach(control => control.disabled = false);
    messages.setAttribute("aria-busy", "false");
  }
}

composer.addEventListener("submit", async event => {
  event.preventDefault();
  const message = input.value.trim();
  if (!message || busy) return;
  input.value = "";
  const delivered = await send(message, message);
  if (!delivered && !input.value) input.value = message;
});

const back = document.querySelector("#back");
const openChat = document.querySelector("#open-chat");
back.addEventListener("click", () => {
  messenger.dataset.view = "inbox";
  openChat.focus();
});
openChat.addEventListener("click", () => {
  messenger.dataset.view = "chat";
  document.querySelector("#open-settings").focus();
  messages.scrollTop = messages.scrollHeight;
});

document.querySelector("#open-settings").addEventListener("click", () => settingsDialog.showModal());
document.querySelector("#open-attachment").addEventListener("click", () => attachmentDialog.showModal());
document.querySelectorAll("[data-close]").forEach(button => {
  button.addEventListener("click", () => button.closest("dialog").close());
});
document.querySelector("#reset").addEventListener("click", () => {
  settingsDialog.close();
  send("Hi", "Hi", { reset: true, focus: true });
});
for (const button of [switchAccount, sidebarSwitch]) {
  button.addEventListener("click", () => {
    settingsDialog.close();
    messenger.dataset.view = "chat";
    send("switch-account", "Choose a sample account", { focus: true });
  });
}

const attachment = document.querySelector("#attachment");
const attachmentStatus = document.querySelector("#attachment-status");
const attachmentDownload = document.querySelector("#attachment-download");
let selection = 0;
let compressedUrl;

attachment.addEventListener("change", async () => {
  const id = ++selection;
  attachmentDownload.hidden = true;
  if (compressedUrl) {
    URL.revokeObjectURL(compressedUrl);
    compressedUrl = undefined;
  }
  const file = attachment.files[0];
  if (!file) {
    attachmentStatus.textContent = "";
    return;
  }
  if (!["image/jpeg", "image/png", "image/webp"].includes(file.type) || file.size > 10 * 1024 * 1024) {
    attachmentStatus.textContent = "Choose a JPEG, PNG, or WebP image up to 10 MB.";
    return;
  }
  attachmentStatus.textContent = "Preparing image…";
  try {
    const bitmap = await createImageBitmap(file);
    const scale = Math.min(1, 1280 / Math.max(bitmap.width, bitmap.height));
    const canvas = document.createElement("canvas");
    canvas.width = Math.max(1, Math.round(bitmap.width * scale));
    canvas.height = Math.max(1, Math.round(bitmap.height * scale));
    const context = canvas.getContext("2d", { alpha: false });
    context.fillStyle = "#ffffff";
    context.fillRect(0, 0, canvas.width, canvas.height);
    context.drawImage(bitmap, 0, 0, canvas.width, canvas.height);
    bitmap.close();
    const compressed = await new Promise(resolve => canvas.toBlob(resolve, "image/jpeg", .75));
    if (id !== selection) return;
    if (!compressed) throw new Error("Image conversion failed");
    if (compressed.size >= file.size) {
      attachmentStatus.textContent = "The original image is already smaller than the compressed copy.";
      return;
    }
    compressedUrl = URL.createObjectURL(compressed);
    attachmentDownload.href = compressedUrl;
    attachmentDownload.hidden = false;
    attachmentStatus.textContent = `${Math.round(file.size / 1024)} KB → ${Math.round(compressed.size / 1024)} KB`;
  } catch {
    if (id === selection) attachmentStatus.textContent = "Could not decode the selected image.";
  }
});

document.querySelector("#suggestions").addEventListener("click", () => {
  if (latestReply) showServiceList("Suggestions", latestReply.options, latestReply);
});

const findBar = document.querySelector("#find-bar");
const findText = document.querySelector("#find-text");
const findCount = document.querySelector("#find-count");
let matches = [];
let matchIndex = 0;
function showMatch() {
  messages.querySelector(".found")?.classList.remove("found");
  if (!matches.length) {
    findCount.textContent = findText.value.trim() ? "0 results" : "";
    return;
  }
  const match = matches[matchIndex];
  match.classList.add("found");
  match.scrollIntoView({ block: "nearest" });
  findCount.textContent = (matchIndex + 1) + " / " + matches.length;
}
function refreshSearch() {
  const term = findText.value.trim().toLowerCase();
  matches = term ? Array.from(messages.querySelectorAll(".bubble")).filter(bubble =>
    bubble.textContent.toLowerCase().includes(term)) : [];
  matchIndex = 0;
  showMatch();
}
document.querySelector("#search").addEventListener("click", () => {
  findBar.hidden = false;
  findText.focus();
});
findText.addEventListener("input", refreshSearch);
findBar.addEventListener("submit", event => {
  event.preventDefault();
  if (matches.length) matchIndex = (matchIndex + 1) % matches.length;
  showMatch();
});
document.querySelector("#find-close").addEventListener("click", () => {
  findText.value = "";
  refreshSearch();
  findBar.hidden = true;
  document.querySelector("#search").focus();
});

send("Hi", "Hi");
