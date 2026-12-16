import { useTranslation } from "react-i18next";
import type { FieldError } from "../lib/validation";

/** Message for a field error: a client rule code (translated) or a server message. */
export function useFieldMessage() {
  const { t } = useTranslation();
  return (err: FieldError | string | null | undefined): string | null => {
    if (!err) return null;
    if (typeof err === "string") return err;
    return t(`errors.${err.code}`, err.values ?? {});
  };
}
