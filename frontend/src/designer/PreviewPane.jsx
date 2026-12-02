/**
 * Live preview of the UNSAVED draft, using the same <WorkflowCard> as the queue.
 * Buttons work: they run the real server rules on a copy of the sample data (nothing is saved).
 */
import { Alert, Box, Button, Collapse, MenuItem, Paper, TextField, Typography } from "@mui/material";
import { useState } from "react";
import { api } from "../api/client";
import WorkflowCard from "../renderer/WorkflowCard";

export default function PreviewPane({ config, sample, onSampleChange, onReset, valid }) {
  const [editing, setEditing] = useState(false);
  const [text, setText] = useState("");
  const [parseError, setParseError] = useState(null);

  const onAction = async (actionId, body) => {
    const res = await api.previewAction(config, sample, actionId, body); // throws ApiError with field errors
    onSampleChange(res.sample);
  };

  const apply = () => {
    try {
      const parsed = JSON.parse(text);
      if (!parsed.item || typeof parsed.data !== "object") throw new Error("Needs { item: {...}, data: {...}, sources: {...} }");
      onSampleChange({ sources: {}, ...parsed });
      setParseError(null);
    } catch (e) {
      setParseError(e.message);
    }
  };

  return (
    <Paper variant="outlined" sx={{ p: 2, bgcolor: "grey.50" }}>
      <Box sx={{ display: "flex", gap: 1, alignItems: "center", flexWrap: "wrap", mb: 2 }}>
        <Typography variant="subtitle2" sx={{ mr: "auto" }}>Live preview</Typography>
        <TextField select size="small" label="Preview as status" sx={{ minWidth: 170 }}
          value={config.statuses.includes(sample.item.status) ? sample.item.status : ""}
          onChange={(e) => onSampleChange({ ...sample, item: { ...sample.item, status: e.target.value } })}>
          {config.statuses.map((s) => <MenuItem key={s} value={s}>{s}</MenuItem>)}
        </TextField>
        <Button size="small" onClick={() => { setText(JSON.stringify(sample, null, 2)); setParseError(null); setEditing(!editing); }}>
          {editing ? "Hide sample data" : "Sample data"}
        </Button>
        <Button size="small" onClick={onReset}>Reset</Button>
      </Box>
      <Collapse in={editing}>
        <Box sx={{ mb: 2 }}>
          <TextField multiline fullWidth minRows={6} maxRows={18} value={text} onChange={(e) => setText(e.target.value)}
            slotProps={{ htmlInput: { style: { fontFamily: "monospace", fontSize: 12 } } }} />
          {parseError && <Alert severity="error" sx={{ mt: 1 }}>{parseError}</Alert>}
          <Button size="small" variant="outlined" sx={{ mt: 1 }} onClick={apply}>Apply sample data</Button>
        </Box>
      </Collapse>
      {!valid && <Alert severity="info" sx={{ mb: 2 }}>The draft has problems (listed above). The preview may be incomplete.</Alert>}
      <WorkflowCard config={config} ctx={sample} onAction={onAction}
        header={{ title: sample.item.title, subtitle: `${config.name} · preview` }} />
    </Paper>
  );
}
