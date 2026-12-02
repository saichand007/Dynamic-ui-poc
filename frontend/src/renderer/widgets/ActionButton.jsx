import { Alert } from "@mui/material";
import { ConfirmButton } from "../shared";

/** A button for a config action: label/colour/confirm from the config, enabled by status rules. */
export default function ActionButton({ id, card, onClick, disabled, type }) {
  const action = card.action(id);
  if (!action) return <Alert severity="error">Unknown action “{id}”</Alert>;
  return (
    <ConfirmButton type={type} label={action.label} color={action.color} variant={action.variant}
      confirm={action.confirm} busy={card.busy === id} disabled={disabled || !card.isAllowed(id)}
      onClick={onClick ?? (() => card.run(id))} />
  );
}
