/** The card's widgets: add from the catalog, select, reorder, duplicate, remove. */
import AddIcon from "@mui/icons-material/Add";
import ArrowDownwardIcon from "@mui/icons-material/ArrowDownward";
import ArrowUpwardIcon from "@mui/icons-material/ArrowUpward";
import ContentCopyIcon from "@mui/icons-material/ContentCopy";
import DeleteOutlinedIcon from "@mui/icons-material/DeleteOutlined";
import { Box, Button, IconButton, List, ListItemButton, ListItemText, Menu, MenuItem, Tooltip, Typography } from "@mui/material";
import { useState } from "react";

export function uniqueId(base, taken) {
  if (!taken.has(base)) return base;
  let n = 2;
  while (taken.has(`${base}_${n}`)) n++;
  return `${base}_${n}`;
}

/** New widget = the catalog example, with a unique id and the card's first action. */
function fromCatalog(entry, config) {
  const w = structuredClone(entry.example);
  w.id = uniqueId(w.id, new Set(config.widgets.map((x) => x.id)));
  const first = config.actions[0]?.id;
  if (first && w.type === "form") w.submit_action = first;
  if (first && w.type === "actions") w.actions = [first];
  return w;
}

export default function WidgetList({ config, catalog, selected, onSelect, onChange }) {
  const [anchor, setAnchor] = useState(null);
  const widgets = config.widgets;
  const labelOf = (type) => catalog.find((c) => c.type === type)?.label ?? type;

  const add = (entry) => {
    const at = selected === null ? widgets.length : selected + 1;
    onChange([...widgets.slice(0, at), fromCatalog(entry, config), ...widgets.slice(at)]);
    onSelect(at);
    setAnchor(null);
  };
  const move = (i, d) => {
    const next = [...widgets];
    [next[i], next[i + d]] = [next[i + d], next[i]];
    onChange(next);
    onSelect(i + d);
  };
  const duplicate = (i) => {
    const copy = { ...structuredClone(widgets[i]), id: uniqueId(widgets[i].id, new Set(widgets.map((w) => w.id))) };
    onChange([...widgets.slice(0, i + 1), copy, ...widgets.slice(i + 1)]);
    onSelect(i + 1);
  };
  const span = (w) => `${w.span?.md ?? w.span?.xs ?? 12}/12`;

  return (
    <Box>
      <Box sx={{ display: "flex", alignItems: "center", justifyContent: "space-between", mb: 1 }}>
        <Typography variant="subtitle2">Widgets ({widgets.length})</Typography>
        <Button size="small" startIcon={<AddIcon />} onClick={(e) => setAnchor(e.currentTarget)}>Add widget</Button>
      </Box>
      <Menu anchorEl={anchor} open={!!anchor} onClose={() => setAnchor(null)}>
        {catalog.map((entry) => (
          <MenuItem key={entry.type} onClick={() => add(entry)} sx={{ display: "block", whiteSpace: "normal", maxWidth: 380 }}>
            <Typography variant="body2" sx={{ fontWeight: 600 }}>{entry.label}</Typography>
            <Typography variant="caption" color="text.secondary">{entry.description}</Typography>
          </MenuItem>
        ))}
      </Menu>
      <List dense disablePadding sx={{ border: 1, borderColor: "divider", borderRadius: 1 }}>
        {!widgets.length && <Typography variant="body2" color="text.secondary" sx={{ p: 2 }}>No widgets yet. Add one from the catalog.</Typography>}
        {widgets.map((w, i) => (
          <ListItemButton key={`${i}-${w.id}`} selected={selected === i} onClick={() => onSelect(i)}
            sx={{ borderTop: i ? 1 : 0, borderColor: "divider", pr: 0.5 }}>
            <ListItemText primary={w.title || w.id}
              secondary={`${labelOf(w.type)} · ${span(w)}${w.visible_when?.length ? " · conditional" : ""}`} />
            <Box onClick={(e) => e.stopPropagation()} sx={{ display: "flex" }}>
              <Tooltip title="Move up"><span><IconButton size="small" disabled={i === 0} onClick={() => move(i, -1)}><ArrowUpwardIcon fontSize="inherit" /></IconButton></span></Tooltip>
              <Tooltip title="Move down"><span><IconButton size="small" disabled={i === widgets.length - 1} onClick={() => move(i, 1)}><ArrowDownwardIcon fontSize="inherit" /></IconButton></span></Tooltip>
              <Tooltip title="Duplicate"><IconButton size="small" onClick={() => duplicate(i)}><ContentCopyIcon fontSize="inherit" /></IconButton></Tooltip>
              <Tooltip title="Remove"><IconButton size="small" onClick={() => { onChange(widgets.filter((_, j) => j !== i)); onSelect(null); }}><DeleteOutlinedIcon fontSize="inherit" /></IconButton></Tooltip>
            </Box>
          </ListItemButton>
        ))}
      </List>
    </Box>
  );
}
