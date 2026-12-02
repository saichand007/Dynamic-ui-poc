/**
 * THE DESIGNER: create a workflow type or edit an existing one.
 *
 *   toolbar   pick type · New type · status chips · Discard · Save
 *   left      Widgets (list + property form) | Settings (name, layout, statuses, sources, actions) | JSON
 *   right     live preview with the real renderer
 *
 * Property forms come from the backend's JSON Schema (GET /api/catalog), so the
 * designer never needs changes when a widget gains a property.
 * There's one config per type: Save updates it in place and it's live immediately.
 */
import AddIcon from "@mui/icons-material/Add";
import AutoAwesomeIcon from "@mui/icons-material/AutoAwesome";
import {
  Alert, Box, Button, Chip, CircularProgress, Grid, Link, MenuItem, Paper, Stack, Tab, Tabs, TextField, Typography,
} from "@mui/material";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useCallback, useEffect, useMemo, useState } from "react";
import { api, toContext } from "../api/client";
import { collectPaths } from "../renderer/binding";
import NewTypeDialog from "./NewTypeDialog";
import PreviewPane from "./PreviewPane";
import { PropertyEditor } from "./PropertyEditor";
import { schemaToFields } from "./schemaToFields";
import WidgetList from "./WidgetList";

/** Key-order independent JSON, so re-ordered keys don't count as "unsaved changes". */
const stable = (v) =>
  Array.isArray(v) ? `[${v.map(stable).join(",")}]`
    : v && typeof v === "object" ? `{${Object.keys(v).filter((k) => v[k] !== undefined).sort().map((k) => `${JSON.stringify(k)}:${stable(v[k])}`).join(",")}}`
      : JSON.stringify(v);

const locText = (loc) => loc.reduce((s, p) => (typeof p === "number" ? `${s}[${p}]` : s ? `${s}.${p}` : String(p)), "");

function exampleSources(names, catalog) {
  return Object.fromEntries(names.map((n) => [n, catalog.data_sources.find((d) => d.name === n)?.example ?? {}]));
}

function defaultSample(config, catalog) {
  return {
    item: { id: "PREVIEW-1", workflow_type: config.key, title: "Sample item", status: config.statuses[0] ?? "open",
      assignee: "you", created_at: new Date().toISOString() },
    data: {},
    sources: exampleSources(config.data_sources ?? [], catalog),
  };
}

export default function DesignerPage() {
  const qc = useQueryClient();
  const catalog = useQuery({ queryKey: ["catalog"], queryFn: api.catalog });
  const types = useQuery({ queryKey: ["types"], queryFn: api.types });
  const templates = useQuery({ queryKey: ["templates"], queryFn: api.templates });
  const ai = useQuery({ queryKey: ["ai"], queryFn: api.aiStatus });

  const [loaded, setLoaded] = useState(null);   // { key: string | null (new), revision, config }
  const [draft, setDraft] = useState(null);
  const [sample, setSample] = useState(null);
  const [baseSample, setBaseSample] = useState(null);
  const [tab, setTab] = useState("widgets");
  const [selected, setSelected] = useState(null);
  const [issues, setIssues] = useState(null);
  const [message, setMessage] = useState(null);
  const [busy, setBusy] = useState(false);
  const [newOpen, setNewOpen] = useState(false);
  const [instruction, setInstruction] = useState("");
  const [aiBusy, setAiBusy] = useState(false);

  /* ---------- load a type (and a real item of it as preview data) ---------- */
  const open = useCallback(async (key) => {
    const t = await api.type(key);
    setLoaded({ key: t.key, revision: t.revision, config: t.config });
    setDraft(t.config);
    setSelected(null);
    setMessage(null);
    const items = await api.items(key).catch(() => []);
    const ctx = items.length ? toContext(await api.view(items[0].id)) : defaultSample(t.config, catalog.data);
    setSample(ctx);
    setBaseSample(ctx);
  }, [catalog.data]);

  useEffect(() => {
    if (!loaded && types.data?.length && catalog.data) void open(types.data[0].key);
  }, [types.data, catalog.data, loaded, open]);

  /* ---------- live validation with the server's validator ---------- */
  useEffect(() => {
    if (!draft) return;
    setIssues(null);
    const t = setTimeout(() => api.validate(draft).then((r) => setIssues(r.errors)).catch(() => {}), 350);
    return () => clearTimeout(t);
  }, [draft]);

  /* ---------- newly added data sources get example values in the preview ---------- */
  useEffect(() => {
    if (!draft || !sample || !catalog.data) return;
    const missing = (draft.data_sources ?? []).filter((n) => !(n in (sample.sources ?? {})));
    if (missing.length) setSample({ ...sample, sources: { ...sample.sources, ...exampleSources(missing, catalog.data) } });
  }, [draft, sample, catalog.data]);

  const editorCtx = useMemo(() => {
    if (!draft || !sample || !catalog.data) return null;
    const sourcePaths = (draft.data_sources ?? []).flatMap((n) =>
      Object.keys(catalog.data.data_sources.find((d) => d.name === n)?.returns ?? {}).map((f) => `sources.${n}.${f}`));
    return {
      paths: [...new Set([...collectPaths(sample), ...sourcePaths])].sort(),
      actionIds: draft.actions.map((a) => a.id),
      statuses: draft.statuses,
      dataSources: catalog.data.data_sources.map((d) => d.name),
    };
  }, [draft, sample, catalog.data]);

  const widgetFields = useMemo(() => Object.fromEntries(
    (catalog.data?.widgets ?? []).map((w) => [w.type, schemaToFields(w.schema)])), [catalog.data]);
  const settingsFields = useMemo(() =>
    catalog.data ? schemaToFields(catalog.data.settings_schema) : [], [catalog.data]);

  if (catalog.error) return <Alert severity="error">Can’t reach the backend: {catalog.error.message}</Alert>;
  if (!draft || !loaded || !sample || !editorCtx) return <Typography color="text.secondary">Loading designer…</Typography>;

  /* ---------- derived state ---------- */
  const isNew = loaded.key === null;
  const dirty = isNew || stable(draft) !== stable(loaded.config);
  const valid = issues !== null && issues.length === 0;
  const selectedWidget = selected !== null ? draft.widgets[selected] : null;
  const { widgets: _w, schema_version: _v, ...settings } = draft;
  const setWidgets = (widgets) => setDraft({ ...draft, widgets });

  /* ---------- actions ---------- */
  const save = async () => {
    setBusy(true);
    setMessage(null);
    try {
      const res = isNew ? await api.createType(draft) : await api.updateType(draft.key, draft, loaded.revision);
      setLoaded({ key: res.key, revision: res.revision, config: res.config });
      setDraft(res.config);
      qc.invalidateQueries({ queryKey: ["types"] });
      qc.invalidateQueries({ queryKey: ["items"] });
      qc.invalidateQueries({ queryKey: ["view"] });
      setMessage({ severity: "success", text: "Saved. The queue uses this config now." });
    } catch (e) {
      if (e.issues?.length) setIssues(e.issues);
      setMessage({ severity: "error", text: e.message, reload: e.status === 409 });
    } finally {
      setBusy(false);
    }
  };

  const startNew = (config) => {
    setLoaded({ key: null, revision: null, config });
    setDraft(config);
    const ctx = defaultSample(config, catalog.data);
    setSample(ctx);
    setBaseSample(ctx);
    setSelected(null);
    setTab("widgets");
    setNewOpen(false);
    setMessage({ severity: "info", text: "New workflow type. Review it in the preview, adjust it, then Save." });
  };

  const aiEdit = async () => {
    setAiBusy(true);
    try {
      const res = await api.aiEdit(draft, instruction);
      setDraft(res.config);
      setInstruction("");
      setMessage({ severity: "info", text: "AI changes applied to the draft. Check the preview, then Save (or Discard)." });
    } catch (e) {
      setMessage({ severity: "error", text: e.message });
    } finally {
      setAiBusy(false);
    }
  };

  const jumpTo = (loc) => {
    if (loc[0] === "widgets" && typeof loc[1] === "number") { setTab("widgets"); setSelected(loc[1]); } else setTab("settings");
  };

  return (
    <Stack spacing={2}>
      {/* ------------------------------ toolbar ------------------------------ */}
      <Paper variant="outlined" sx={{ p: 2 }}>
        <Box sx={{ display: "flex", gap: 1.5, alignItems: "center", flexWrap: "wrap" }}>
          <TextField select size="small" label="Workflow type" sx={{ minWidth: 220 }}
            value={isNew ? "" : loaded.key} onChange={(e) => void open(e.target.value)}>
            {(types.data ?? []).map((t) => <MenuItem key={t.key} value={t.key}>{t.name}</MenuItem>)}
          </TextField>
          <Button startIcon={<AddIcon />} onClick={() => setNewOpen(true)}>New type</Button>
          <Box sx={{ flexGrow: 1 }} />
          {isNew ? <Chip size="small" color="info" label="New, not saved yet" />
            : dirty && <Chip size="small" color="warning" label="Unsaved changes" />}
          <Chip size="small" color={issues === null ? "default" : issues.length ? "error" : "success"}
            label={issues === null ? "Checking…" : issues.length ? `${issues.length} problem(s)` : "Valid"} />
          <Button disabled={!dirty || busy || isNew} onClick={() => setDraft(loaded.config)}>Discard</Button>
          <Button variant="contained" disabled={!dirty || busy || !valid} onClick={() => void save()}>Save</Button>
        </Box>
        {ai.data?.enabled && (
          <Box sx={{ display: "flex", gap: 1, mt: 2 }}>
            <TextField size="small" fullWidth value={instruction} onChange={(e) => setInstruction(e.target.value)}
              placeholder="Edit with AI, e.g. “add an expiry date field to the decision form”"
              slotProps={{ input: { startAdornment: <AutoAwesomeIcon fontSize="small" sx={{ mr: 1, color: "text.secondary" }} /> } }} />
            <Button variant="outlined" disabled={instruction.trim().length < 3 || aiBusy} onClick={() => void aiEdit()}
              startIcon={aiBusy ? <CircularProgress size={14} /> : undefined}>Apply</Button>
          </Box>
        )}
        {message && (
          <Alert severity={message.severity} sx={{ mt: 2 }} onClose={() => setMessage(null)}
            action={message.reload ? <Button color="inherit" size="small" onClick={() => void open(loaded.key)}>Reload</Button> : undefined}>
            {message.text}
          </Alert>
        )}
        {!!issues?.length && (
          <Alert severity="error" sx={{ mt: 2 }}>
            {issues.slice(0, 8).map((i, n) => (
              <Box key={n}>
                <Link component="button" variant="body2" onClick={() => jumpTo(i.loc)} sx={{ textAlign: "left" }}>
                  <code>{locText(i.loc)}</code> — {i.msg}
                </Link>
              </Box>
            ))}
          </Alert>
        )}
      </Paper>

      <Grid container spacing={2}>
        {/* ------------------------------ editor ------------------------------ */}
        <Grid size={{ xs: 12, lg: 5 }}>
          <Paper variant="outlined">
            <Tabs value={tab} onChange={(_, t) => setTab(t)} sx={{ borderBottom: 1, borderColor: "divider", px: 1 }}>
              <Tab value="widgets" label="Widgets" />
              <Tab value="settings" label="Settings" />
              <Tab value="json" label="JSON" />
            </Tabs>
            <Box sx={{ p: 2 }}>
              {tab === "widgets" && (
                <Stack spacing={2}>
                  <WidgetList config={draft} catalog={catalog.data.widgets} selected={selected}
                    onSelect={setSelected} onChange={setWidgets} />
                  {selectedWidget ? (
                    <Paper variant="outlined" sx={{ p: 2 }}>
                      <Typography variant="subtitle2" sx={{ mb: 1.5 }}>
                        {catalog.data.widgets.find((w) => w.type === selectedWidget.type)?.label ?? selectedWidget.type}
                      </Typography>
                      <PropertyEditor key={selected} idPrefix="w" fields={widgetFields[selectedWidget.type] ?? []}
                        value={selectedWidget} ctx={editorCtx}
                        onChange={(w) => setWidgets(draft.widgets.map((x, i) => (i === selected ? { ...w, type: x.type } : x)))} />
                    </Paper>
                  ) : (
                    <Typography variant="body2" color="text.secondary" sx={{ textAlign: "center", py: 2 }}>
                      Select a widget to edit it.
                    </Typography>
                  )}
                </Stack>
              )}
              {tab === "settings" && (
                <PropertyEditor idPrefix="s" fields={settingsFields} value={settings} ctx={editorCtx}
                  disabled={{ key: !isNew }}
                  onChange={(s) => setDraft({ ...draft, ...s, statuses: s.statuses ?? [], actions: s.actions ?? [],
                    data_sources: s.data_sources ?? [] })} />
              )}
              {tab === "json" && <JsonTab value={draft} onApply={setDraft} />}
            </Box>
          </Paper>
        </Grid>

        {/* ------------------------------ preview ------------------------------ */}
        <Grid size={{ xs: 12, lg: 7 }}>
          <PreviewPane config={draft} sample={sample} onSampleChange={setSample} onReset={() => setSample(baseSample)} valid={valid} />
        </Grid>
      </Grid>

      <NewTypeDialog open={newOpen} onClose={() => setNewOpen(false)} onCreated={startNew}
        templates={templates.data ?? []} types={types.data ?? []} aiEnabled={!!ai.data?.enabled} />
    </Stack>
  );
}

/** Raw JSON for power users. */
function JsonTab({ value, onApply }) {
  const [text, setText] = useState(() => JSON.stringify(value, null, 2));
  const [error, setError] = useState(null);
  return (
    <Stack spacing={1}>
      <TextField multiline fullWidth minRows={18} maxRows={36} value={text} onChange={(e) => setText(e.target.value)}
        slotProps={{ htmlInput: { spellCheck: false, style: { fontFamily: "monospace", fontSize: 12 } } }} />
      {error && <Alert severity="error">{error}</Alert>}
      <Box sx={{ display: "flex", gap: 1 }}>
        <Button variant="outlined" onClick={() => { try { onApply(JSON.parse(text)); setError(null); } catch (e) { setError(e.message); } }}>
          Apply JSON
        </Button>
        <Button onClick={() => setText(JSON.stringify(value, null, 2))}>Revert</Button>
      </Box>
    </Stack>
  );
}
