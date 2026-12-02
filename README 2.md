# Dynamic workflow UI

A workflow queue where every **workflow type** has a **config** (stored in the
database) that describes its card: which widgets it shows, in a card or grid
layout, bound to the item's data. React + Material UI renders the config. A
**designer** lets people create a new workflow type (from a template, a copy, or
an AI draft) and add, change or remove widgets and fields at any time.

- **Backend:** Python, FastAPI, Pydantic v2, SQLAlchemy 2 (SQLite by default, Postgres ready)
- **Frontend:** React 19 (plain JavaScript/JSX), Material UI 9, TanStack Query, Vite

| Queue: grid layout | Queue: card layout |
|---|---|
| ![grid](docs/queue-grid-layout.png) | ![card](docs/queue-card-layout.png) |

![designer](docs/designer.png)

---

## Contents

1. [Quick start](#1-quick-start)
2. [Project structure](#2-project-structure)
3. [How it works](#3-how-it-works)
   - [3.1 The big picture](#31-the-big-picture)
   - [3.2 The config](#32-the-config)
   - [3.3 The widget catalog](#33-the-widget-catalog-single-source-of-truth)
   - [3.4 Rendering a card](#34-rendering-a-card)
   - [3.5 Data binding](#35-data-binding)
   - [3.6 Actions (button clicks)](#36-actions-button-clicks)
   - [3.7 Data sources](#37-data-sources)
   - [3.8 The designer](#38-the-designer)
   - [3.9 Templates and new workflow types](#39-templates-and-new-workflow-types)
   - [3.10 Generate with AI](#310-generate-with-ai)
   - [3.11 Storage](#311-storage)
4. [How-to guides](#4-how-to-guides)
5. [API reference](#5-api-reference)
6. [Troubleshooting](#6-troubleshooting)
7. [Before going to production](#7-before-going-to-production)

---

## 1. Quick start

Requirements: Python 3.11+, Node 20+.

```bash
# 1) Backend  ->  http://localhost:8000   (interactive API docs at /docs)
cd backend
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000

# 2) Frontend  ->  http://localhost:5173  (forwards /api to the backend)
cd frontend
npm install
npm run dev
```

On first start the backend creates `backend/workflows.db` (SQLite) and fills it with:
- 4 templates;
- 3 workflow types: **Access request** (grid), **Content review** (card), **Deployment** (grid);
- 7 queue items.

Delete the file to start fresh.

**Tests**
```bash
cd backend  && pytest -q      # 11 tests: validation, saving, actions, data sources, AI loop
cd frontend && npm test       # registry contract + binding rules
```

**Optional: use Postgres**
```bash
export DATABASE_URL=postgresql+psycopg://user:password@localhost:5432/workflows
uvicorn app.main:app --reload --port 8000
```

**Optional: turn on "Generate with AI"**
```bash
export ANTHROPIC_API_KEY=sk-ant-...
export LLM_MODEL=claude-sonnet-5-5          # optional, this is the default
uvicorn app.main:app --reload --port 8000
```

---

## 2. Project structure

```
backend/
  app/
    schema_base.py       Shared building blocks: binding paths, Condition, Span, WidgetBase
    catalog.py           THE WIDGET CATALOG: one Pydantic model per widget type
    config_schema.py     WorkflowConfig (layout, statuses, actions, data_sources, widgets)
                         + validate_config(): the one validator used everywhere
    engine.py            Data paths, visible_when conditions, form validation models
    actions.py           apply_action(): the rules for a button click (server is the authority)
    data_sources.py      Named server functions that supply extra data (counts, lookups)
    models.py / db.py    SQLAlchemy tables and database setup
    ai.py / llm.py       AI generation: prompt built from the catalog, validate-and-fix loop
    seed.py              Templates, example workflow types and items
    routes/              HTTP endpoints (catalog, workflow types, items, AI)
  scripts/export_widget_types.py   Writes the widget type list for the frontend contract test
  tests/

frontend/src/
  api/client.js          Every call to the backend
  renderer/
    WorkflowCard.jsx     Renders a config: card or grid layout, visibility, error boundaries
    registry.js          Widget type -> React component
    binding.js           getPath / conditions / formatting (same rules as the backend)
    widgets/             One MUI component per widget type
  queue/QueuePage.jsx    The workflow queue
  designer/
    DesignerPage.jsx     Create / edit a workflow type
    schemaToFields.js    Backend JSON Schema -> editable fields
    PropertyEditor.jsx   Draws MUI inputs for those fields
    WidgetList.jsx       Add / reorder / duplicate / remove widgets
    PreviewPane.jsx      Live preview of the unsaved draft
    NewTypeDialog.jsx    New type from template / copy / AI
  generated/widget-types.json      Written by the backend script (contract)
```

---

## 3. How it works

### 3.1 The big picture

```
                 ┌──────────────── Designer (React) ────────────────┐
                 │  edit config  ·  live validation  ·  preview     │
                 └───────────────┬──────────────────────────────────┘
                                 │ PUT /api/workflow-types/{key}  (config + revision)
                                 ▼
 ┌──────────────── FastAPI ─────────────────────────────┐      ┌──────── Database ────────┐
 │ validate_config()  ← Pydantic models (catalog.py)    │ ───► │ workflow_type  (config)  │
 │ view: config + item + data + sources                 │ ◄─── │ workflow_item  (data)    │
 │ apply_action(): status / visibility / form checks    │ ───► │ workflow_item_event      │
 └──────────────────────────────┬───────────────────────┘      │ workflow_template        │
                                │ GET /api/items/{id}/view     └──────────────────────────┘
                                ▼
                 ┌──────────────── Queue (React) ───────────────────┐
                 │ WorkflowCard → layout → registry → MUI widgets   │
                 │ button click → POST /api/items/{id}/actions/...  │
                 └──────────────────────────────────────────────────┘
```

Three ideas carry the whole design:
1. **The config is data, never code.** No expressions, no HTML, no SQL, no component names outside the catalog.
2. **The widget catalog is defined once, in Python.** Validation, the designer's forms, the AI prompt and the frontend contract test all come from it.
3. **The server is the authority.** The browser decides what to *show*; the server re-checks every action.

### 3.2 The config

One config per workflow type. Here's a trimmed version of `access_request`:

```json
{
  "key": "access_request",
  "name": "Access request",
  "layout": { "variant": "grid" },
  "statuses": ["pending", "approved", "rejected"],
  "data_sources": ["access_counts", "requester_profile"],
  "widgets": [
    { "type": "stats", "id": "counts", "title": "This system",
      "items": [ { "label": "Open requests", "bind": "sources.access_counts.open", "color": "warning" } ] },

    { "type": "info", "id": "request", "title": "Request", "span": { "xs": 12, "md": 7 },
      "fields": [ { "label": "Requester", "bind": "data.requester" },
                  { "label": "System", "bind": "data.system", "format": "chip" } ] },

    { "type": "form", "id": "decision", "title": "Grant access", "bind": "data.decision",
      "fields": [ { "name": "access_level", "label": "Access level", "kind": "select",
                    "required": true, "options": ["read", "write", "admin"] } ],
      "submit_action": "approve",
      "visible_when": [ { "path": "item.status", "op": "eq", "value": "pending" } ] }
  ],
  "actions": [
    { "id": "approve", "label": "Approve", "color": "success",
      "transition_to": "approved", "allowed_statuses": ["pending"] }
  ]
}
```

| Key | Meaning |
|---|---|
| `layout.variant` | `grid`: each widget is its own card tile. `card`: one MUI Card with the widgets as sections. |
| `widgets[].span` | Width in a 12-column grid: `xs` on phones, `md` on desktop (MUI `Grid size={{ xs, md }}`). |
| `widgets[].type` | Must be a widget from the catalog (§3.3). |
| `bind`, `...bind` | A **path** to a value, never the value itself (§3.5). |
| `visible_when` | Show the widget only while all conditions match. |
| `statuses` | The item's possible statuses; the first is where new items start. |
| `actions` | Buttons: label and colour, the status the item moves to, the statuses where it's allowed, and optional confirmation text. |
| `data_sources` | Server data this card may show under `sources.*` (§3.7). |

### 3.3 The widget catalog (single source of truth)

`backend/app/catalog.py` has one Pydantic model per widget. Every part of a model has a job:

```python
class StatsWidget(WidgetBase):
    """A row of big numbers. Use for counts and KPIs, e.g. open requests or failed tests."""   # (1)

    model_config = _cfg("Counters", {"type": "stats", "id": "counts", "title": "Counts",     # (2) (3)
                                     "items": [{"label": "Total", "bind": "data.total"}]})
    type: Literal["stats"] = "stats"                                                           # (4)
    items: list[StatItem] = Field(min_length=1, title="Counters",                              # (5)
                                  description="One entry per number shown")
```

1. **Docstring:** when to use the widget. Shown in the designer's *Add widget* menu and in the AI prompt.
2. **Label:** the name people see in the designer.
3. **Example:** what *Add widget* inserts, and an example for the AI.
4. **`type`:** the name used in configs and in the React registry.
5. **Fields:** validation rules. Their `title` and `description` become the designer's form labels and help text.

Designer hints go in `json_schema_extra`, for example `editor("path")` gives a field binding-path autocomplete. They're listed in §3.8.

**The widgets in this project**

| Type | Shows | Main properties |
|---|---|---|
| `status` | Coloured chip, message, optional stepper | `bind`, `styles`, `steps`, `message_bind` |
| `stats` | Row of big numbers | `items[label, bind, color, format]` |
| `info` | Label/value grid | `columns`, `fields[label, bind, format]` |
| `markdown` | Formatted text; editable while its save action is allowed | `bind`, `editable`, `save_action` |
| `form` | Inputs + submit button | `bind`, `fields[name, label, kind, required, options...]`, `submit_action` |
| `actions` | Row of buttons | `actions`, `align` |
| `alert` | Coloured message box | `severity`, `text` or `bind` |

**Why widgets and not raw MUI components?** A widget like `form` already contains its MUI pieces (`Typography` title, `TextField`s, a `Button`) arranged once by a developer. The config only supplies the words, the fields and which action to run. Configs therefore stay short, cards look consistent, and both people and the AI can edit them safely.

### 3.4 Rendering a card

1. The queue calls `GET /api/items/{id}/view` and gets back `{ config, revision, item, data, sources }`.
2. `<WorkflowCard config ctx onAction>` does the following (`frontend/src/renderer/WorkflowCard.jsx`):
   - drops widgets whose `visible_when` doesn't match (`isVisible`);
   - lays them out with MUI `Grid` using each widget's `span`;
   - for `layout.variant = "card"`, wraps everything in one MUI `Card`; for `"grid"`, gives each widget its own outlined tile;
   - looks up each widget's component in `registry.js` (`"stats"` → `StatsWidget`);
   - wraps each widget in an **error boundary**, so one broken widget can't blank the card, and in `Suspense` for lazy-loaded widgets;
   - shows a warning instead of crashing if a widget type is unknown (for example, a backend newer than the frontend).
3. Each widget is a normal MUI component that reads values with `getPath(ctx, path)`.

```jsx
// frontend/src/renderer/widgets/StatsWidget.jsx (simplified)
export default function StatsWidget({ widget, ctx }) {
  return widget.items.map((s) => (
    <Box key={s.bind}>
      <Typography variant="h4" sx={{ color: `${s.color}.main` }}>
        {formatValue(getPath(ctx, s.bind), s.format)}       {/* "sources.access_counts.open" → 2 */}
      </Typography>
      <Typography variant="body2">{s.label}</Typography>
    </Box>
  ));
}
```

### 3.5 Data binding

A config stores **paths**; the item supplies the values. Every path starts at one of three roots:

| Root | Contains | Writable? |
|---|---|---|
| `item.*` | Fixed fields: `id`, `title`, `status`, `assignee`, `created_at` | No (status changes only through actions) |
| `data.*` | The item's own JSON data | Yes, only by forms and editable markdown |
| `sources.*` | Values from server data sources | No |

`getPath(ctx, "data.tests.failed")` walks `ctx → data → tests → failed`. If a step is missing it returns `undefined`, and the widget shows "—".

Kinds of binding:
- **Value:** stats, info and alert widgets show the value at a path.
- **Lookup:** the status widget turns the value into a label and colour using `styles`.
- **Conditional:** `visible_when` decides whether a widget is shown at all.
- **Two-way:** a form **reads** its initial values from `bind`, keeps edits in local state, and **writes** them back by running its submit action. The server saves the values under `bind` and returns the new data.

The rules are implemented twice with identical meaning: `binding.js` in the browser and `engine.py` on the server. Both have tests.

### 3.6 Actions (button clicks)

```
Button → POST /api/items/{id}/actions/{action}  { source_widget, values }
       → apply_action()          checks: action exists · allowed in current status ·
                                         source widget is visible · form values valid
       → save data + status + audit event (one transaction, row locked)
       → return the new view → React re-renders the card
```

- Form values are validated by a Pydantic model **built at runtime from the form's own field list** (`engine.build_form_model`): required fields, choices, dates, numbers and max length are all checked.
- On failure the server returns `422 {"errors": [{"loc": ["access_level"], "msg": "Required"}]}`, and the form shows each message under its field.
- Forms can only write under `data.*`, and the item's status changes only through `transition_to`.
- Every action is recorded in `workflow_item_event`, along with the config revision that was live at the time.

### 3.7 Data sources

Some cards need data that isn't in the item, such as "how many open requests are there for this system?". Developers write a function once and register it by name:

```python
# backend/app/data_sources.py
RESOLVERS = {
    "access_counts": Resolver(
        fn=_access_counts,                                    # (ctx, db) -> dict
        description="Access-request counts for the system named in data.system",
        returns={"open": "int", "approved_30d": "int", "members": "int"},
        example={"open": 4, "approved_30d": 17, "members": 212},
    ),
}
```

A config lists the names it needs (`"data_sources": ["access_counts"]`) and binds to `sources.access_counts.open`. The view endpoint runs only the listed sources. If one fails, it's logged and its values show as "—"; the rest of the card still works.

The validator checks that every `sources.<name>.*` path has its source listed. The `description`, `returns` and `example` are shown to the AI and used in the designer's preview.

### 3.8 The designer

Open the **Designer** tab:

| Area | What it does |
|---|---|
| Toolbar | Pick a workflow type, **New type**, status chips (*Unsaved changes*, *Valid* / *N problems*), **Discard**, **Save** |
| *Edit with AI* box | Shown only when AI is enabled: describe a change, and it's applied to the draft for you to review |
| **Widgets** tab | Widget list (add from the catalog, reorder, duplicate, remove) + a property form for the selected widget |
| **Settings** tab | Key, name, description, arrangement (grid / card), statuses, data sources, actions |
| **JSON** tab | Raw config editing |
| Preview | The real `<WorkflowCard>` rendering the unsaved draft. *Preview as status* tests `visible_when` rules, *Sample data* edits the test data, and buttons work (§ below). |

**Property forms are generated, not hand-written.** `GET /api/catalog` returns each widget's JSON Schema, generated from the Pydantic models. `schemaToFields.js` turns it into fields, and `PropertyEditor.jsx` draws them:

| Schema | Input drawn |
|---|---|
| `string` | Text field (`x-editor: "textarea"` for multi-line) |
| `integer` / `number` | Number field with min/max |
| `boolean` | Switch |
| `enum` | Select |
| `x-editor: "path"` | Autocomplete of data paths from the sample data and the chosen data sources |
| `x-editor: "action"` / `"status"` | Select of the card's actions or statuses |
| `x-editor: "actionList"` / `"statusList"` / `"dataSourceList"` / `"stringList"` | Multi-select chips |
| array of objects | Collapsible list with add, reorder and remove; `x-summary` sets the row text |
| nested object (e.g. `span`) | Grouped sub-form |
| `x-show-if: {"kind": ["select"]}` | Only shown when a sibling field has one of those values |

So **adding a property to a widget in Python makes it editable in the designer with no frontend change.**

**Live validation.** While you edit, the draft is sent to `POST /api/workflow-types/validate`, which runs the same `validate_config()` used when saving. Problems appear as clickable links that jump to the widget concerned.

**Preview actions.** Buttons in the preview call `POST /api/preview/action` with the draft config and the sample. The real `apply_action` rules run on a copy, so validation errors and status changes behave exactly as they will in the queue, and **nothing is saved**.

**Saving: one config per type, edited in place.**
- Save sends `PUT /api/workflow-types/{key}` with the config and the `revision` you loaded.
- The database updates the row only if the revision still matches. Otherwise you get **409** ("someone else saved, reload"). This isn't versioning, just protection against two people overwriting each other.
- Saved changes are live immediately.
- Removing a field from a config doesn't delete data already stored in items; the card just stops showing it.

### 3.9 Templates and new workflow types

**New type** in the designer offers three starting points:
- **From a template:** Blank, Approval, Document review, or Status tracker (stored in `workflow_template`; add your own, see §4).
- **Copy existing:** start from another workflow type's config.
- **Generate with AI:** describe the workflow in plain words (§3.10).

All three produce an **unsaved draft**. You review it in the preview, adjust it, then click **Save**.

### 3.10 Generate with AI

The AI writes **the same config people edit**, so its output is immediately editable in the designer.

**How the model knows what's available** (`backend/app/ai.py`):
- **The widget menu,** generated from the catalog by `catalog_for_llm()`: each widget's docstring, properties and example.
- **The data sources** and the fields they return (`data_sources_for_llm()`).
- **The rules:** id format, how bindings work, card versus grid.
- **A template** as a starting point, if you pick one.
- **The JSON Schema of `WorkflowConfig`** as the tool's input schema, so the answer must take the config's shape.

**Validate-and-fix loop.** The answer is checked with `validate_config()`. If there are problems (for example an unknown widget type or a missing action), they're sent back to the model, which tries again, up to 3 times. The result is returned to the designer **without being saved**.

**Edit with AI** works the same way: the current config plus an instruction goes in, and a full updated config comes out, validated, with the same key.

**Using another LLM provider:** implement `generate_json(system, messages, schema, tool_name)` in `backend/app/llm.py` and return your client from `get_llm()`.

### 3.11 Storage

| Table | Contents |
|---|---|
| `workflow_template` | Starter configs for new types |
| `workflow_type` | `key`, `name`, `config` (JSON / JSONB on Postgres), `revision`, `updated_by`, `updated_at` |
| `workflow_item` | `id`, `workflow_type`, `title`, `status`, `assignee`, `data` (JSON) |
| `workflow_item_event` | Audit log: action, actor, from/to status, values, config revision |

Tables are created on startup (`Base.metadata.create_all`). For production, use Alembic migrations (§7).

---

## 4. How-to guides

### Add a new widget type (example: `checklist`)

**1. Backend: add the model** in `backend/app/catalog.py`:
```python
class ChecklistWidget(WidgetBase):
    """A list of items with checkmarks. Use to show which steps are done."""
    model_config = _cfg("Checklist", {"type": "checklist", "id": "steps", "title": "Steps",
                                      "bind": "data.steps"})
    type: Literal["checklist"] = "checklist"
    bind: str = Field(pattern=PATH, title="List path",
                      description="A list of {label, done} objects", json_schema_extra=editor("path"))
```
Add it to `WIDGET_MODELS` and to the `Widget` union in the same file. If it needs cross-checks, add them to `semantic_errors` in `config_schema.py`.

**2. Update the contract file:**
```bash
cd backend && python scripts/export_widget_types.py
```

**3. Frontend: add the component** `frontend/src/renderer/widgets/ChecklistWidget.jsx`:
```jsx
import { Checkbox, FormControlLabel, Stack } from "@mui/material";
import { getPath } from "../binding";

export default function ChecklistWidget({ widget, ctx }) {
  const steps = getPath(ctx, widget.bind) ?? [];
  return (
    <Stack>
      {steps.map((s, i) => <FormControlLabel key={i} control={<Checkbox checked={!!s.done} disabled />} label={s.label} />)}
    </Stack>
  );
}
```
Then register it in `frontend/src/renderer/registry.js`: `checklist: ChecklistWidget`.

**4. Run the tests.** `npm test` fails if step 3 is missing, and `pytest` fails if step 2 is missing.

The designer's *Add widget* menu, its property form and the AI prompt pick up the new widget automatically.

### Add a property to an existing widget
Add a field to the widget's model in `catalog.py`, with a `title` (and a `description` / `editor(...)` hint if useful), then use it in the React component. The designer shows it automatically.

### Add a data source
Write `def my_source(ctx, db) -> dict` in `backend/app/data_sources.py` and register it in `RESOLVERS` with `description`, `returns` and `example`. It then appears in the designer's *Data sources* picker and in the AI prompt.

### Add a template
Add an entry to `TEMPLATES` in `backend/app/seed.py` (it's validated on startup), or insert a row into `workflow_template` with a valid config.

### Switch to Postgres
Set `DATABASE_URL=postgresql+psycopg://...`. JSON columns become JSONB automatically, and `psycopg` is already in `requirements.txt`.

### Hook up real authentication
Replace `current_user` and `require_designer` in `backend/app/deps.py`. Saving a config and the AI endpoints use `require_designer`; actions use `current_user`.

---

## 5. API reference

Interactive docs: http://localhost:8000/docs

| Method & path | Purpose |
|---|---|
| `GET /api/catalog` | Widgets (with JSON Schema and example), settings schema, data sources |
| `GET /api/templates`, `GET /api/templates/{id}` | Templates for new workflow types |
| `GET /api/workflow-types` | List workflow types |
| `GET /api/workflow-types/{key}` | One type: `config` + `revision` |
| `POST /api/workflow-types/validate` | `{config}` → `{valid, errors}` |
| `POST /api/workflow-types` | Create (`{config}`); 409 if the key exists |
| `PUT /api/workflow-types/{key}` | Update in place (`{config, revision}`); 409 if someone saved first |
| `GET /api/items?workflow_type=` | Queue items with status chips |
| `POST /api/items` | Create a test item (`{workflow_type, title, data}`) |
| `GET /api/items/{id}/view` | `{config, revision, item, data, sources}` for rendering |
| `POST /api/items/{id}/actions/{action}` | Run an action (`{source_widget, values}`); 422 with field errors |
| `GET /api/items/{id}/events` | Audit trail |
| `POST /api/preview/action` | Designer preview: run an action on sample data, nothing saved |
| `GET /api/ai/status` | Is AI configured? |
| `POST /api/ai/generate` | `{description, key, name, template_id?}` → `{config, attempts}` (not saved) |
| `POST /api/ai/edit` | `{config, instruction}` → `{config, attempts}` (not saved) |

---

## 6. Troubleshooting

| Symptom | Cause / fix |
|---|---|
| "Unknown widget type …" on a card | The config uses a type the frontend doesn't know. Deploy the frontend that has the new widget before saving configs that use it. |
| A value shows "—" | The path doesn't exist in this item's data, or a data source failed (check the backend log). |
| Save says "Someone else saved…" | Another person saved after you opened it. Click **Reload** and re-apply your change. |
| Designer shows "N problems" and Save is disabled | Click a problem to jump to the widget, or read the message (e.g. "unknown action 'x'"). |
| "Generate with AI" is greyed out | Set `ANTHROPIC_API_KEY` for the backend and restart it. |
| AI returns 422 after 3 tries | The description was too vague, or it asks for something no widget can do. Pick a starting template or add a widget type. |
| `npm test` fails on the registry | A widget type exists in Python but not in `registry.js`, or `widget-types.json` is out of date (run the export script). |

---

## 7. Before going to production

- **Authentication and roles:** wire `deps.py` to your identity provider. Only designers may save configs or use AI.
- **Migrations:** replace `create_all` with Alembic. Add a test that loads **every stored config** and runs `validate_config`, so a catalog change never breaks existing types.
- **Config format changes:** add `schema_version` handling (an `upgrade_vN()` function per change) when you rename or remove widget properties.
- **Deploy order:** frontend (new widget components) first, then publish configs that use them.
- **Caching:** configs change rarely, so cache them per `(key, revision)`. Views are per item; TanStack Query caches them in the browser.
- **Audit:** `workflow_item_event` already records every action. Add a `workflow_type_history` table if you also want a history of config edits.
- **AI:** keep a person in the loop (AI output is never saved automatically), log prompts and results, and set provider rate limits.
