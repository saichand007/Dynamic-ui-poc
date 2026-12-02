import { Box, Checkbox, FormControl, FormControlLabel, FormHelperText, MenuItem, Stack, TextField } from "@mui/material";
import { useEffect, useState } from "react";
import { getPath } from "../binding";
import ActionButton from "./ActionButton";

/**
 * Config: { bind, fields: [{name,label,kind,required,options,...}], submit_action }
 * READ initial values from `bind`, EDIT in local state, WRITE by running submit_action.
 * The server validates again and returns field errors, which are shown under the fields.
 */
export default function FormWidget({ widget, ctx, card }) {
  const saved = getPath(ctx, widget.bind); // keep the raw reference: a new {} each render would loop
  const initial = () => Object.fromEntries(
    widget.fields.map((f) => [f.name, saved?.[f.name] ?? (f.kind === "checkbox" ? false : "")]));
  const [values, setValues] = useState(initial);
  const [errors, setErrors] = useState({});
  useEffect(() => setValues(initial()), [saved]); // eslint-disable-line react-hooks/exhaustive-deps

  const set = (name, v) => {
    setValues((p) => ({ ...p, [name]: v }));
    setErrors(({ [name]: _gone, ...rest }) => rest);
  };
  const submit = async () => {
    const res = await card.run(widget.submit_action, { source_widget: widget.id, values });
    if (res.error?.issues?.length) setErrors(Object.fromEntries(res.error.issues.map((i) => [String(i.loc[0]), i.msg])));
  };

  return (
    <Box component="form" noValidate onSubmit={(e) => { e.preventDefault(); void submit(); }}>
      <Stack spacing={2}>
        {widget.fields.map((f) => f.kind === "checkbox" ? (
          <FormControl key={f.name} error={!!errors[f.name]}>
            <FormControlLabel label={f.label + (f.required ? " *" : "")}
              control={<Checkbox checked={!!values[f.name]} onChange={(e) => set(f.name, e.target.checked)} />} />
            {(errors[f.name] || f.help_text) && <FormHelperText>{errors[f.name] ?? f.help_text}</FormHelperText>}
          </FormControl>
        ) : (
          <TextField key={f.name} size="small" fullWidth label={f.label} required={f.required}
            select={f.kind === "select"} multiline={f.kind === "textarea"} minRows={f.kind === "textarea" ? 3 : undefined}
            type={f.kind === "number" ? "number" : f.kind === "date" ? "date" : "text"}
            value={values[f.name] ?? ""} error={!!errors[f.name]} helperText={errors[f.name] ?? f.help_text}
            onChange={(e) => set(f.name, e.target.value)}
            slotProps={{
              inputLabel: f.kind === "date" ? { shrink: true } : undefined,
              htmlInput: { maxLength: f.max_length, min: f.min, max: f.max },
            }}>
            {!f.required && f.kind === "select" && <MenuItem value=""><em>None</em></MenuItem>}
            {(f.options ?? []).map((o) => <MenuItem key={o} value={o}>{o}</MenuItem>)}
          </TextField>
        ))}
        <Box sx={{ textAlign: "right" }}>
          <ActionButton id={widget.submit_action} card={card} onClick={submit} />
        </Box>
      </Stack>
    </Box>
  );
}
