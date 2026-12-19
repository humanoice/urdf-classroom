import { basicSetup } from "codemirror";
import { xml } from "@codemirror/lang-xml";
import { EditorView } from "@codemirror/view";
import { EditorState } from "@codemirror/state";
import { setDiagnostics } from "@codemirror/lint";
import { HighlightStyle, syntaxHighlighting } from "@codemirror/language";
import { tags } from "@lezer/highlight";
import { createViewer } from "./viewer.js";

const $ = (id) => document.getElementById(id);
const model = $("model");
const originals = new Map();
let viewer, editor, active, timer;
let revision = 0;
const theme = HighlightStyle.define([
  {
    tag: [tags.tagName, tags.angleBracket],
    color: "#bd114a",
    fontWeight: "700",
  },
  { tag: tags.attributeName, color: "#703384" },
  { tag: tags.attributeValue, color: "#10655a" },
  { tag: tags.comment, color: "#78645d", fontStyle: "italic" },
]);

async function api(path, options) {
  const response = await fetch(path, options);
  if (response.status === 401 && path !== "/start") {
    sessionStorage.clear();
    location.reload();
    throw new Error("Session expired");
  }
  if (response.status >= 500) throw new Error("Service unavailable");
  const data = await response.json();
  if (!response.ok) {
    const error = new Error(data.detail || data.error || "Request failed");
    error.line = data.line;
    throw error;
  }
  return data;
}

function message(text, error = false) {
  $("message").textContent = text;
  $("message").classList.toggle("error", error);
  $("password").setAttribute("aria-invalid", error);
  $("enter").disabled = false;
}

function feedback(text, status, retry = false) {
  $("status").textContent = status;
  $("feedback").textContent = text;
  $("feedback").classList.toggle("error", status === "Paused");
  $("retry").hidden = !retry;
}

async function preview(version) {
  const current = () => version === revision;
  const body = editor.state.doc.toString();
  try {
    const { xml } = await api("/api/validate", {
      method: "POST",
      headers: { "Content-Type": "application/xml" },
      body,
    });
    if (!current()) return;
    editor.dispatch(setDiagnostics(editor.state, []));
    await viewer.update(xml, active, current, (n, total) => {
      feedback("Loading meshes…", n + " / " + total);
    });
    if (current()) feedback("✓ Valid URDF", "Live");
  } catch (error) {
    if (!current()) return;
    if (error.line) {
      const line = editor.state.doc.line(
        Math.min(error.line, editor.state.doc.lines),
      );
      editor.dispatch(
        setDiagnostics(editor.state, [
          {
            from: line.from,
            to: line.to,
            severity: "error",
            message: error.message,
          },
        ]),
      );
      feedback("Line " + line.number + " · " + error.message, "Paused");
    } else {
      feedback(error.message, "Paused", true);
    }
  }
}

function schedule() {
  clearTimeout(timer);
  const version = ++revision;
  sessionStorage.setItem(active, editor.state.doc.toString());
  feedback("Checking XML…", "Checking");
  timer = setTimeout(() => preview(version), 500);
}

function load(reset = false) {
  const id = model.value;
  const original = originals.get(id);
  if (
    reset &&
    !confirm(
      "Restore the original " +
        id +
        ".urdf? Your edits to this model will be lost.",
    )
  )
    return;
  clearTimeout(timer);
  if (reset) sessionStorage.removeItem(id);
  active = id;
  sessionStorage.setItem("model", active);
  viewer.clear();
  const state = EditorState.create({
    doc: sessionStorage.getItem(id) ?? original,
    extensions: [
      basicSetup,
      xml(),
      syntaxHighlighting(theme),
      EditorView.contentAttributes.of({ "aria-label": "URDF XML" }),
      EditorView.lineWrapping,
      EditorView.updateListener.of((update) => {
        if (update.docChanged) schedule();
      }),
    ],
  });
  if (editor) editor.setState(state);
  else editor = new EditorView({ state, parent: $("editor") });
  editor.scrollDOM.scrollTop = 0;
  feedback("Checking XML…", "Loading");
  preview(++revision);
}

async function start(sid) {
  if (!sid) {
    message("Waiting for class password");
    return;
  }
  if (sessionStorage.getItem("session") !== sid) sessionStorage.clear();
  sessionStorage.setItem("session", sid);
  const models = await api("/api/models");
  await Promise.all(
    Object.keys(models).map(async (id) => {
      const { xml } = await api("/api/models/" + id);
      originals.set(id, xml);
    }),
  );
  for (const [id, name] of Object.entries(models))
    model.add(new Option(name, id));
  model.value = sessionStorage.getItem("model") || "pendulum";
  $("password").value = "";
  $("gate").hidden = true;
  $("toolbar").hidden = $("lab").hidden = false;
  try {
    viewer = createViewer();
  } catch {
    feedback(
      "WebGL 2 is unavailable. Enable graphics acceleration and reload.",
      "Paused",
    );
    return;
  }
  load();
}

$("login").onsubmit = async (event) => {
  event.preventDefault();
  $("enter").disabled = true;
  $("message").textContent = "Opening classroom…";
  try {
    const data = await api("/start", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ password: $("password").value }),
    });
    await start(data.session);
  } catch (error) {
    message(error.message, true);
  }
};
$("end").onclick = async () => {
  try {
    await api("/stop", { method: "POST" });
    sessionStorage.clear();
    location.reload();
  } catch (error) {
    feedback(error.message, "Paused");
  }
};
model.onchange = () => load();
$("reset").onclick = () => load(true);
$("retry").onclick = () => preview(++revision);
api("/session")
  .then((data) => start(data.session))
  .catch((error) => message(error.message, true));
