import { config } from "./config.js";
import { parseSse } from "./design-logic.js";

// supabase-js is served from frontend/vendor (loaded by a <script> tag before this module), so no
// third-party script runs on the page. It is used for sign-in and session refresh only; all data
// goes through the backend API.
export const supabase = globalThis.supabase.createClient(config.supabaseUrl, config.supabasePublishableKey);

export async function getSession() {
  const { data } = await supabase.auth.getSession();
  return data.session;
}

// Only same-folder pages are accepted, so a crafted link cannot redirect elsewhere after sign-in.
export const safeNext = (next) => (/^[a-z]+\.html(\?[\w=&%.-]*)?$/.test(next ?? "") ? next : null);

export async function requireSession() {
  const session = await getSession();
  if (session) return session;
  const here = location.pathname.split("/").pop() + location.search;
  location.replace(`auth.html?next=${encodeURIComponent(here)}`);
  return new Promise(() => {}); // navigation is under way; stop the page script here
}

export async function signOut() {
  await supabase.auth.signOut();
  location.replace("index.html");
}

// POSTs a JSON body to an endpoint that answers with server-sent events and calls onEvent({ event, data }) for
// each frame as it arrives. A non-2xx answer throws the same error as api() (message and status), before any event.
// Returns when the stream ends; whether it ended properly is for the caller to judge from the events it saw.
export async function apiStream(path, body, { onEvent }) {
  const session = await getSession();
  const headers = {
    "Content-Type": "application/json",
    Accept: "text/event-stream",
    ...(session ? { Authorization: `Bearer ${session.access_token}` } : {}),
  };
  let response;
  try {
    response = await fetch(config.apiUrl + path, { method: "POST", headers, body: JSON.stringify(body) });
  } catch {
    throw new Error("Cannot reach the server. Check your connection and try again.");
  }
  if (!response.ok || !response.body) {
    const payload = await response.json().catch(() => null);
    const error = new Error(payload?.error ?? `Request failed (${response.status})`);
    error.status = response.status;
    throw error;
  }
  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
  let rest = "";
  for (;;) {
    let chunk;
    try {
      chunk = await reader.read();
    } catch {
      break; // the connection dropped mid-answer: the caller sees a stream without its final event
    }
    if (chunk.done) break;
    const parsed = parseSse(rest + chunk.value);
    rest = parsed.rest;
    parsed.events.forEach(onEvent);
  }
  parseSse(`${rest}\n\n`).events.forEach(onEvent);
}

export async function api(path, { method = "GET", body } = {}) {
  const session = await getSession();
  // A FormData body (file upload) is sent as is: the browser sets the multipart Content-Type and boundary.
  const isForm = body instanceof FormData;
  const headers = {
    ...(body && !isForm ? { "Content-Type": "application/json" } : {}),
    ...(session ? { Authorization: `Bearer ${session.access_token}` } : {}),
  };
  let response;
  try {
    response = await fetch(config.apiUrl + path, { method, headers, body: isForm ? body : body ? JSON.stringify(body) : undefined });
  } catch {
    throw new Error("Cannot reach the server. Check your connection and try again.");
  }
  const payload = await response.json().catch(() => null);
  if (!response.ok || !payload?.success) {
    const error = new Error(payload?.error ?? `Request failed (${response.status})`);
    error.status = response.status;
    throw error;
  }
  return payload.data;
}
