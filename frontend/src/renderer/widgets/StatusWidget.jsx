import { Chip, Stack, Step, StepLabel, Stepper, Typography } from "@mui/material";
import { getPath } from "../binding";

/** Config: { bind, styles: [{value,label,color}], steps?, message_bind? } */
export default function StatusWidget({ widget, ctx }) {
  const value = getPath(ctx, widget.bind);
  const style = widget.styles.find((s) => s.value === value);
  const message = widget.message_bind ? getPath(ctx, widget.message_bind) : null;
  const steps = widget.steps ?? [];
  const active = steps.indexOf(value);
  const labelOf = (v) => widget.styles.find((s) => s.value === v)?.label ?? v;
  return (
    <Stack spacing={1.5}>
      <Chip label={style?.label ?? String(value ?? "Unknown")} color={style?.color ?? "default"}
        sx={{ alignSelf: "flex-start", fontWeight: 600 }} />
      {message ? <Typography variant="body2" color="text.secondary">{String(message)}</Typography> : null}
      {active >= 0 && (
        <Stepper activeStep={active === steps.length - 1 ? steps.length : active} alternativeLabel>
          {steps.map((s) => <Step key={s}><StepLabel>{labelOf(s)}</StepLabel></Step>)}
        </Stepper>
      )}
    </Stack>
  );
}
