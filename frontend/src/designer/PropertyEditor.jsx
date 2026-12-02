/**
 * Draws MUI inputs for a field list (from schemaToFields).
 *
 * <PropertyEditor fields={...} value={obj} onChange={(newObj) => ...}
 *   ctx={{ paths, actionIds, statuses, dataSources }} />
 */
import AddIcon from "@mui/icons-material/Add";
import ArrowDownwardIcon from "@mui/icons-material/ArrowDownward";
import ArrowUpwardIcon from "@mui/icons-material/ArrowUpward";
import DeleteOutlinedIcon from "@mui/icons-material/DeleteOutlined";
import ExpandMoreIcon from "@mui/icons-material/ExpandMore";
import {
  Autocomplete, Box, Button, Collapse, FormControlLabel, IconButton, MenuItem, Paper, Stack, Switch, TextField, Typography,
} from "@mui/material";
import { useState } from "react";
import { summarize } from "./schemaToFields";

export function PropertyEditor({ fields, value, onChange, ctx, idPrefix = "p", disabled = {} }) {
  const obj = value ?? {};
  const byName = Object.fromEntries(fields.map((f) => [f.name, f]));
  const effective = (name) => obj[name] ?? byName[name]?.default;
  const shown = (f) => !f.showIf || Object.entries(f.showIf).every(([k, vals]) => vals.includes(effective(k)));

  const set = (f, v) => {
    const next = { ...obj };
    const empty = v === undefined || v === null || (v === "" && !f.required);
    if (empty) delete next[f.name];
    else next[f.name] = v;
    onChange(next);
  };

  return (
    <Stack spacing={1.5}>
      {fields.filter(shown).map((f) => (
        <FieldInput key={f.name} field={{ ...f, disabled: disabled[f.name] }} value={obj[f.name]} ctx={ctx}
          id={`${idPrefix}_${f.name}`} onChange={(v) => set(f, v)} />
      ))}
    </Stack>
  );
}

function Select({ id, f, value, options, onChange, help }) {
  const all = value && !options.includes(value) ? [...options, value] : options;
  return (
    <TextField id={id} select size="small" fullWidth label={f.label} required={f.required} value={value ?? ""}
      helperText={help ?? f.help} error={!!value && !options.includes(value)} disabled={f.disabled}
      onChange={(e) => onChange(e.target.value)}>
      {(f.allowNone ?? !f.required) && <MenuItem value=""><em>None</em></MenuItem>}
      {all.map((o) => <MenuItem key={o} value={o}>{o}</MenuItem>)}
    </TextField>
  );
}

function Multi({ id, f, value, options, onChange, freeSolo = false }) {
  return (
    <Autocomplete multiple freeSolo={freeSolo} size="small" options={options} value={value ?? []}
      onChange={(_, v) => onChange(v)} slotProps={{ chip: { size: "small" } }}
      renderInput={(params) => <TextField {...params} id={id} label={f.label} helperText={f.help} />} />
  );
}

function FieldInput({ field: f, value, onChange, ctx, id }) {
  switch (f.type) {
    case "text":
    case "textarea":
      return (
        <TextField id={id} size="small" fullWidth label={f.label} required={f.required} value={value ?? ""}
          disabled={f.disabled} multiline={f.type === "textarea"} minRows={f.type === "textarea" ? 2 : undefined}
          helperText={f.help} onChange={(e) => onChange(e.target.value)} />
      );
    case "number":
      return (
        <TextField id={id} size="small" fullWidth type="number" label={f.label} value={value ?? ""}
          placeholder={f.default != null ? String(f.default) : undefined} helperText={f.help}
          onChange={(e) => onChange(e.target.value === "" ? undefined : Number(e.target.value))}
          slotProps={{ htmlInput: { min: f.min, max: f.max }, inputLabel: { shrink: true } }} />
      );
    case "checkbox":
      return <FormControlLabel label={f.label}
        control={<Switch id={id} checked={!!(value ?? f.default)} onChange={(e) => onChange(e.target.checked)} />} />;
    case "select":
      return <Select id={id} f={f} value={value ?? f.default} options={f.options} onChange={onChange} />;
    case "action":
      return <Select id={id} f={f} value={value} options={ctx.actionIds} onChange={onChange}
        help={value && !ctx.actionIds.includes(value) ? "Not defined on the Settings tab" : f.help} />;
    case "status":
      return <Select id={id} f={f} value={value} options={ctx.statuses} onChange={onChange} />;
    case "actionList":
      return <Multi id={id} f={f} value={value} options={ctx.actionIds} onChange={onChange} />;
    case "statusList":
      return <Multi id={id} f={f} value={value} options={ctx.statuses} onChange={onChange} />;
    case "dataSourceList":
      return <Multi id={id} f={f} value={value} options={ctx.dataSources} onChange={onChange} />;
    case "stringList":
      return <Multi id={id} f={f} value={value} options={[]} freeSolo onChange={onChange} />;
    case "path":
      return (
        <Autocomplete freeSolo size="small" options={ctx.paths} inputValue={value ?? ""} onInputChange={(_, v) => onChange(v)}
          renderInput={(params) => (
            <TextField {...params} id={id} label={f.label} required={f.required}
              helperText={f.help ?? "item.*, data.* or sources.* — suggestions come from the sample data"}
              slotProps={{ ...params.slotProps, htmlInput: { ...params.slotProps.htmlInput, style: { fontFamily: "monospace" } } }} />
          )} />
      );
    case "group":
      return (
        <Box sx={{ border: 1, borderColor: "divider", borderRadius: 1, p: 1.5, pt: 1 }}>
          <Typography variant="caption" color="text.secondary">{f.label}</Typography>
          <Box sx={{ mt: 1 }}>
            <PropertyEditor fields={f.fields} value={value} onChange={onChange} ctx={ctx} idPrefix={id} />
          </Box>
        </Box>
      );
    case "list":
      return <ListInput f={f} value={value ?? []} onChange={onChange} ctx={ctx} id={id} />;
    default:
      return <Typography color="error">Unsupported field type “{f.type}”</Typography>;
  }
}

/** Array of objects: collapsible rows, each edited with a nested PropertyEditor. */
function ListInput({ f, value, onChange, ctx, id }) {
  const [open, setOpen] = useState(null);
  const update = (i, item) => onChange(value.map((x, j) => (j === i ? item : x)));
  const move = (i, d) => {
    const next = [...value];
    [next[i], next[i + d]] = [next[i + d], next[i]];
    onChange(next);
    setOpen(i + d);
  };
  return (
    <Box>
      <Typography variant="body2" sx={{ fontWeight: 500, mb: 0.75 }}>{f.label}</Typography>
      <Stack spacing={1}>
        {value.map((item, i) => (
          <Paper key={i} variant="outlined">
            <Box sx={{ display: "flex", alignItems: "center", pl: 1.5, pr: 0.5, py: 0.25, cursor: "pointer" }}
              onClick={() => setOpen(open === i ? null : i)}>
              <Typography variant="body2" noWrap sx={{ flex: 1, fontFamily: "monospace", fontSize: 12.5 }}>
                {summarize(f.summary, item) || `#${i + 1}`}
              </Typography>
              <Box onClick={(e) => e.stopPropagation()} sx={{ display: "flex" }}>
                <IconButton size="small" aria-label="Move up" disabled={i === 0} onClick={() => move(i, -1)}><ArrowUpwardIcon fontSize="inherit" /></IconButton>
                <IconButton size="small" aria-label="Move down" disabled={i === value.length - 1} onClick={() => move(i, 1)}><ArrowDownwardIcon fontSize="inherit" /></IconButton>
                <IconButton size="small" aria-label="Remove" onClick={() => { onChange(value.filter((_, j) => j !== i)); setOpen(null); }}><DeleteOutlinedIcon fontSize="inherit" /></IconButton>
              </Box>
              <ExpandMoreIcon fontSize="small" sx={{ color: "text.secondary", transform: open === i ? "rotate(180deg)" : "none", transition: "transform .15s" }} />
            </Box>
            <Collapse in={open === i} unmountOnExit>
              <Box sx={{ p: 1.5, borderTop: 1, borderColor: "divider" }}>
                <PropertyEditor fields={f.fields} value={item} onChange={(v) => update(i, v)} ctx={ctx} idPrefix={`${id}_${i}`} />
              </Box>
            </Collapse>
          </Paper>
        ))}
        <Box>
          <Button size="small" startIcon={<AddIcon />} onClick={() => { onChange([...value, f.newItem()]); setOpen(value.length); }}>
            Add
          </Button>
        </Box>
      </Stack>
    </Box>
  );
}
