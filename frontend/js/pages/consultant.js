// Design consultant chat for one saved project (?project=<id>). Only messages returned by the API are shown.
import { api, apiStream, requireSession, signOut } from "../api.js";
import { messageState } from "../design-logic.js";
import { planThumbnail } from "../thumbnail.js";
import { $, formatDate, h, run, showStudio } from "../ui.js";

const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
const requested = new URLSearchParams(location.search).get("project");
const projectId = UUID.test(requested ?? "") ? requested : null; // anything else (like "..") is not used in an API path
const base = `/v1/projects/${encodeURIComponent(projectId)}`;
const WHO = { user: "You", assistant: "Design consultant" };

// Message text is user and model output: it is set with textContent only, and CSS keeps its line breaks.
function messageNode(message) {
  const role = message.role === "user" ? "user" : "assistant";
  const who = h("span", { class: "who" });
  who.textContent = WHO[role];
  const when = h("time", { class: "code" });
  when.dateTime = message.created_at ?? "";
  when.textContent = message.created_at ? formatDate(message.created_at) : "";
  const text = h("p", { class: "msg-text" });
  text.textContent = message.content;
  return h("li", { class: `msg ${role}` }, h("div", { class: "msg-head" }, who, when), text);
}

function append(messages) {
  $("#thread").append(...messages.map(messageNode));
  $("#thread-empty").hidden = $("#thread").children.length > 0;
  $("#thread").lastElementChild?.scrollIntoView({ block: "nearest" });
}

async function reloadThread() {
  const messages = await api(`${base}/consultant/messages`);
  $("#thread").replaceChildren();
  append(messages);
}

function refreshComposer() {
  const { counter, canSend } = messageState($("#message").value);
  $("#message-counter").textContent = counter;
  $("#send").disabled = !canSend || $("#message").readOnly;
}

const FAILED = "The design consultant could not answer. Please try again.";

// The question and an empty answer bubble are shown at once; the bubble grows with each streamed piece of text.
// While it grows the conversation log is marked busy, so screen readers announce the reply once, not word by word.
async function send() {
  const box = $("#message");
  const { canSend } = messageState(box.value);
  if (!canSend || box.readOnly) return;
  const question = box.value.trim();
  // readOnly (not disabled) while sending: the text stays readable and focus is not lost.
  box.readOnly = true;
  refreshComposer();
  $("#chat-error").textContent = "";
  $("#chat-status").textContent = "The consultant is writing a reply…";

  const log = $("#thread").parentElement;
  const pending = [messageNode({ role: "user", content: question }), messageNode({ role: "assistant", content: "" })];
  const [, bubble] = pending;
  const bubbleText = bubble.querySelector(".msg-text");
  bubble.setAttribute("aria-busy", "true");
  log.setAttribute("aria-busy", "true");
  $("#thread").append(...pending);
  $("#thread-empty").hidden = true;
  bubble.scrollIntoView({ block: "nearest" });

  let stored = null;
  let failure = null;
  try {
    await apiStream(`${base}/consultant/messages/stream`, { message: question }, {
      onEvent: ({ event, data }) => {
        if (stored || failure) return;
        if (event === "delta" && typeof data?.text === "string") {
          bubbleText.textContent += data.text; // model output: text only, never markup
          bubble.scrollIntoView({ block: "nearest" });
        } else if (event === "done" && Array.isArray(data?.messages)) {
          stored = data.messages;
        } else if (event === "error") {
          failure = typeof data?.message === "string" && data.message ? data.message : FAILED;
        }
      },
    });
    if (stored) {
      pending.forEach((node) => node.remove());
      append(stored);
      box.value = "";
      $("#chat-status").textContent = "Reply complete";
    } else {
      // An error event, or a stream that ended without its final event. The question is already stored (a failed
      // answer may have been billed), so the thread is reloaded to show what was kept and the box is cleared.
      $("#chat-error").textContent = failure ?? FAILED;
      await reloadThread().catch(() => pending.forEach((node) => node.remove()));
      box.value = "";
      $("#chat-status").textContent = "";
    }
  } catch (error) {
    // The request was refused before any answer: 429 / 502 / 503 carry a friendly sentence. After a 429 or 503
    // nothing was stored, so the typed text stays. After a 502 the question is already stored, so the thread is
    // reloaded to show it and the box is cleared, instead of sending a duplicate.
    pending.forEach((node) => node.remove());
    $("#thread-empty").hidden = $("#thread").children.length > 0;
    $("#chat-error").textContent = error.message || "Something went wrong.";
    $("#chat-status").textContent = "";
    if (error.status === 502) {
      await reloadThread().catch(() => {});
      box.value = "";
    }
  } finally {
    bubble.removeAttribute("aria-busy");
    log.removeAttribute("aria-busy");
    box.readOnly = false;
    refreshComposer();
    box.focus();
  }
}

run(async () => {
  if (!projectId) return location.replace("projects.html");
  await requireSession();
  $("#sign-out").addEventListener("click", signOut);

  const [project, versions, messages] = await Promise.all([api(base), api(`${base}/versions`), api(`${base}/consultant/messages`)]);
  const query = `?project=${encodeURIComponent(projectId)}`;
  document.title = `${project.name} · Design consultant`;
  $("#project-name").textContent = project.name;
  $("#crumb-name").textContent = project.name;
  showStudio(project.studio.name);
  $("#nav-projects").href = project.my_role === "designer" ? "studio.html" : "projects.html";
  for (const id of ["#nav-editor", "#plan-link"]) $(id).href = `editor.html${query}`;
  for (const id of ["#nav-design", "#brief-link"]) $(id).href = `design.html${query}`;
  $("#nav-consultant").href = `consultant.html${query}`;

  if (versions.length) {
    const latest = await api(`${base}/versions/latest`);
    const rooms = latest.geometry.rooms.length;
    const items = latest.geometry.furniture.length;
    $("#plan-figure").replaceChildren(planThumbnail(latest.geometry, `Floor plan of ${project.name}`));
    $("#plan-summary").textContent = `Version ${latest.version_no} · ${rooms} ${rooms === 1 ? "room" : "rooms"} · ${items} furniture ${items === 1 ? "item" : "items"}`;
  } else {
    $("#plan-summary").textContent = "No saved plan yet. The consultant can still discuss your brief.";
  }

  append(messages);
  $("#thread-empty").hidden = messages.length > 0;
  $("#message").addEventListener("input", refreshComposer);
  $("#message").addEventListener("keydown", (event) => {
    if (event.key !== "Enter" || event.shiftKey || event.isComposing) return;
    event.preventDefault();
    send();
  });
  $("#composer").addEventListener("submit", (event) => {
    event.preventDefault();
    send();
  });
  refreshComposer();
  $("#consult").hidden = false;
  $("#composer").scrollIntoView({ block: "nearest" });
});
