import type { SaveResult } from "../api/types";

/** In the browser preview the mock returns file content instead of a path: download it. */
export function deliverFile(result: SaveResult, filename: string): void {
  if (result.content == null) return;
  const url = URL.createObjectURL(new Blob([result.content], { type: "text/calendar" }));
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}
