/**
 * The workflow queue: pick an item, see its card rendered from its workflow type's config.
 */
import AddIcon from "@mui/icons-material/Add";
import {
  Alert, Box, Button, Chip, Dialog, DialogActions, DialogContent, DialogTitle, Grid, List, ListItemButton,
  ListItemText, MenuItem, Paper, Skeleton, Snackbar, TextField, Typography,
} from "@mui/material";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { api, toContext } from "../api/client";
import WorkflowCard from "../renderer/WorkflowCard";

export default function QueuePage() {
  const qc = useQueryClient();
  const [filter, setFilter] = useState("all");
  const [selected, setSelected] = useState(null);
  const [toast, setToast] = useState(null);
  const [adding, setAdding] = useState(false);

  const items = useQuery({ queryKey: ["items"], queryFn: () => api.items() });
  const view = useQuery({ queryKey: ["view", selected], queryFn: () => api.view(selected), enabled: !!selected });

  const visible = (items.data ?? []).filter((i) => filter === "all" || i.workflow_type === filter);
  const types = [...new Map((items.data ?? []).map((i) => [i.workflow_type, i.workflow_name]))];
  useEffect(() => {
    if (!selected && visible.length) setSelected(visible[0].id);
  }, [selected, visible]);

  // A button on the card -> backend -> new view. Errors are thrown so the form can show field errors.
  const onAction = async (actionId, body) => {
    try {
      const next = await api.runAction(selected, actionId, body);
      qc.setQueryData(["view", selected], next);
      qc.invalidateQueries({ queryKey: ["items"] });
      setToast({ severity: "success", text: "Done" });
    } catch (e) {
      setToast({ severity: "error", text: e.message });
      throw e;
    }
  };

  return (
    <Grid container spacing={3}>
      <Grid size={{ xs: 12, md: 4 }}>
        <Paper variant="outlined">
          <Box sx={{ p: 2, pb: 1, display: "flex", alignItems: "center" }}>
            <Typography variant="subtitle1" sx={{ fontWeight: 600, flex: 1 }}>Workflow queue</Typography>
            <Button size="small" startIcon={<AddIcon />} onClick={() => setAdding(true)}>Test item</Button>
          </Box>
          <Box sx={{ px: 2, pb: 1.5, display: "flex", gap: 1, flexWrap: "wrap" }}>
            <Chip label="All" color={filter === "all" ? "primary" : "default"} onClick={() => setFilter("all")} />
            {types.map(([key, name]) => (
              <Chip key={key} label={name} color={filter === key ? "primary" : "default"} onClick={() => setFilter(key)} />
            ))}
          </Box>
          {items.isLoading ? <Box sx={{ p: 2 }}><Skeleton height={48} /><Skeleton height={48} /></Box> : (
            <List dense disablePadding>
              {visible.map((i) => (
                <ListItemButton key={i.id} selected={i.id === selected} onClick={() => setSelected(i.id)}
                  sx={{ borderTop: 1, borderColor: "divider", alignItems: "flex-start" }}>
                  <ListItemText primary={i.title} secondary={`${i.workflow_name} · ${i.id}`} />
                  <Chip size="small" variant="outlined" label={i.status_style.label} color={i.status_style.color} sx={{ ml: 1 }} />
                </ListItemButton>
              ))}
            </List>
          )}
        </Paper>
      </Grid>
      <Grid size={{ xs: 12, md: 8 }}>
        {view.error && <Alert severity="error">{view.error.message}</Alert>}
        {view.data ? (
          <WorkflowCard key={selected} config={view.data.config} ctx={toContext(view.data)} onAction={onAction}
            header={{ title: view.data.item.title, subtitle: `${view.data.config.name} · ${view.data.item.id}` }} />
        ) : selected && <Skeleton variant="rounded" height={420} />}
      </Grid>
      <Snackbar open={!!toast} autoHideDuration={3000} onClose={() => setToast(null)}
        anchorOrigin={{ vertical: "bottom", horizontal: "center" }}>
        {toast ? <Alert severity={toast.severity} variant="filled" onClose={() => setToast(null)}>{toast.text}</Alert> : undefined}
      </Snackbar>
      <NewItemDialog open={adding} onClose={() => setAdding(false)}
        onCreated={(v) => { setAdding(false); qc.invalidateQueries({ queryKey: ["items"] }); setSelected(v.item.id); }} />
    </Grid>
  );
}

function NewItemDialog({ open, onClose, onCreated }) {
  const types = useQuery({ queryKey: ["types"], queryFn: api.types, enabled: open });
  const [type, setType] = useState("");
  const [title, setTitle] = useState("");
  const [data, setData] = useState("{}");
  const create = useMutation({
    mutationFn: () => api.createItem({ workflow_type: type, title, data: JSON.parse(data || "{}") }),
    onSuccess: onCreated,
  });
  return (
    <Dialog open={open} onClose={onClose} fullWidth maxWidth="sm">
      <DialogTitle>New test item</DialogTitle>
      <DialogContent sx={{ display: "grid", gap: 2, pt: "8px !important" }}>
        <TextField select label="Workflow type" value={type} onChange={(e) => setType(e.target.value)}>
          {(types.data ?? []).map((t) => <MenuItem key={t.key} value={t.key}>{t.name}</MenuItem>)}
        </TextField>
        <TextField label="Title" value={title} onChange={(e) => setTitle(e.target.value)} />
        <TextField label="Data (JSON)" multiline minRows={4} value={data} onChange={(e) => setData(e.target.value)}
          slotProps={{ htmlInput: { style: { fontFamily: "monospace", fontSize: 13 } } }} />
        {create.error && <Alert severity="error">{create.error.message}</Alert>}
      </DialogContent>
      <DialogActions>
        <Button onClick={onClose}>Cancel</Button>
        <Button variant="contained" disabled={!type || !title} onClick={() => create.mutate()}>Create</Button>
      </DialogActions>
    </Dialog>
  );
}
