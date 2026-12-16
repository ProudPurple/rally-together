import { useContext } from "react";
import { ToastContext } from "../components/toastContext";

/** Show a toast from any component. */
export function useToast() {
  return useContext(ToastContext);
}
