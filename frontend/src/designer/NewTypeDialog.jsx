/**
 * New workflow type: start from a template, copy an existing type, or let the AI draft it.
 * Every option produces an UNSAVED draft in the designer; a person reviews it and clicks Save.
 */
import AutoAwesomeIcon from "@mui/icons-material/AutoAwesome";
import {
  Alert, Button, CircularProgress, Dialog, DialogActions, DialogContent, DialogTitle, MenuItem, Stack, TextField,
  ToggleButton, ToggleButtonGroup, Typography,
} from "@mui/material";
import { useState } from "react";
import { api } from "../api/client";

const toKey = (name) =>
  name.trim().toLowerCase().replace(/[^a-z0-9]+/g, "_").replace(/^_+|_+$/g, "").replace(/^(\d)/, "w_$1");

export default function NewTypeDialog({ open, onClose, onCreated, templates, types, aiEnabled }) {
  const [name, setName] = useState("");
  const [source, setSource] = useState("template");
  const [templateId, setTemplateId] = useState("approval");
  const [copyKey, setCopyKey] = useState("");
  const [description, setDescription] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);

  const key = toKey(name);
  const clash = types.some((t) => t.key === key);
  const ready = key && !clash && (source !== "copy" || copyKey) && (source !== "ai" || description.trim().length > 10);

  const create = async () => {
    setBusy(true);
    setError(null);
    try {
      let config;
      if (source === "template") config = (await api.template(templateId)).config;
      if (source === "copy") config = (await api.type(copyKey)).config;
      if (source === "ai") {
        config = (await api.aiGenerate({ description, key, name: name.trim(), template_id: templateId || null })).config;
      }
      onCreated({ ...structuredClone(config), key, name: name.trim() });
      setName("");
      setDescription("");
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <Dialog open={open} onClose={busy ? undefined : onClose} fullWidth maxWidth="sm">
      <DialogTitle>New workflow type</DialogTitle>
      <DialogContent>
        <Stack spacing={2} sx={{ pt: 1 }}>
          <TextField autoFocus label="Name" value={name} onChange={(e) => setName(e.target.value)} error={clash}
            helperText={key ? (clash ? `“${key}” already exists` : `Key: ${key}`) : "e.g. Expense claim"} />
          <ToggleButtonGroup exclusive size="small" value={source} onChange={(_, v) => v && setSource(v)}>
            <ToggleButton value="template">From a template</ToggleButton>
            <ToggleButton value="copy">Copy existing</ToggleButton>
            <ToggleButton value="ai" disabled={!aiEnabled}><AutoAwesomeIcon fontSize="small" sx={{ mr: 0.5 }} />Generate with AI</ToggleButton>
          </ToggleButtonGroup>
          {!aiEnabled && (
            <Typography variant="caption" color="text.secondary">
              “Generate with AI” needs ANTHROPIC_API_KEY on the backend.
            </Typography>
          )}
          {source === "copy" && (
            <TextField select label="Copy of" value={copyKey} onChange={(e) => setCopyKey(e.target.value)}>
              {types.map((t) => <MenuItem key={t.key} value={t.key}>{t.name}</MenuItem>)}
            </TextField>
          )}
          {source === "ai" && (
            <TextField multiline minRows={4} label="Describe the workflow" value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Employees submit expense claims with amount, category and receipt notes. Finance approves or rejects; approved claims are paid." />
          )}
          {source !== "copy" && (
            <TextField select label={source === "ai" ? "Starting point for the AI (optional)" : "Template"}
              value={templateId} onChange={(e) => setTemplateId(e.target.value)}>
              {source === "ai" && <MenuItem value=""><em>None</em></MenuItem>}
              {templates.map((t) => (
                <MenuItem key={t.id} value={t.id} sx={{ display: "block" }}>
                  {t.name}
                  <Typography variant="caption" color="text.secondary" sx={{ display: "block" }}>{t.description}</Typography>
                </MenuItem>
              ))}
            </TextField>
          )}
          {error && <Alert severity="error">{error}</Alert>}
        </Stack>
      </DialogContent>
      <DialogActions>
        <Button onClick={onClose} disabled={busy}>Cancel</Button>
        <Button variant="contained" disabled={!ready || busy} onClick={create}
          startIcon={busy ? <CircularProgress size={14} color="inherit" /> : undefined}>
          {source === "ai" ? (busy ? "Generating…" : "Generate") : "Create"}
        </Button>
      </DialogActions>
    </Dialog>
  );
}
