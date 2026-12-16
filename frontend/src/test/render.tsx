import { QueryClient } from "@tanstack/react-query";
import { render } from "@testing-library/react";
import App from "../App";

/** Render the whole app at a hash route with a fresh, non-retrying query cache. */
export function renderAt(path: string) {
  window.location.hash = `#${path}`;
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false, staleTime: Infinity } },
  });
  return render(<App client={client} />);
}
