/**
 * All calls to the backend. Errors carry the server's field errors, if any:
 *   err.issues = [{ loc: ["access_level"], msg: "Required" }, ...]
 */
export class ApiError extends Error {
  constructor(status, message, issues = []) {
    super(message);
    this.status = status;
    this.issues = issues;
  }
}

async function request(path, options = {}) {
  const res = await fetch(`/api${path}`, {
    ...options,
    headers: { "Content-Type": "application/json", ...(options.headers ?? {}) },
  });
  const body = await res.json().catch(() => ({}));
  if (!res.ok) {
    const d = body.detail;
    if (d && typeof d === "object") {
      throw new ApiError(res.status, d.message ?? (d.errors ?? []).map((e) => e.msg).join("; "), d.errors ?? []);
    }
    throw new ApiError(res.status, typeof d === "string" ? d : `HTTP ${res.status}`);
  }
  return body;
}

const send = (method) => (path, data) => request(path, { method, body: JSON.stringify(data) });
const post = send("POST");
const put = send("PUT");

export const api = {
  // catalog & templates
  catalog: () => request("/catalog"),
  templates: () => request("/templates"),
  template: (id) => request(`/templates/${id}`),

  // workflow types (one config each, edited in place)
  types: () => request("/workflow-types"),
  type: (key) => request(`/workflow-types/${key}`),
  validate: (config) => post("/workflow-types/validate", { config }),
  createType: (config) => post("/workflow-types", { config }),
  updateType: (key, config, revision) => put(`/workflow-types/${key}`, { config, revision }),

  // queue
  items: (type) => request(`/items${type ? `?workflow_type=${type}` : ""}`),
  view: (id) => request(`/items/${id}/view`),
  runAction: (id, actionId, body) => post(`/items/${id}/actions/${actionId}`, body),
  createItem: (body) => post("/items", body),

  // designer preview: runs the real rules on a copy of the sample, saves nothing
  previewAction: (config, sample, actionId, body) =>
    post("/preview/action", { config, sample, action_id: actionId, ...body }),

  // AI (optional; needs ANTHROPIC_API_KEY on the backend)
  aiStatus: () => request("/ai/status"),
  aiGenerate: (body) => post("/ai/generate", body),
  aiEdit: (config, instruction) => post("/ai/edit", { config, instruction }),
};

/** A view from the API -> what widgets read from: { item, data, sources } */
export const toContext = (view) => ({ item: view.item, data: view.data, sources: view.sources });
