import "@testing-library/jest-dom/vitest";
import "../api/events";
import { mockBridge } from "../api/mock";
import "../i18n";

// Point the client straight at the mock so tests don't wait for the pywebview timeout.
window.pywebview = { api: mockBridge };
