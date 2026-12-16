import { createContext, useContext } from "react";

export interface TourApi {
  start: () => void;
}

/** Shared by the tour provider in the app shell and anything that replays the tour. */
export const TourContext = createContext<TourApi>({ start: () => undefined });

/** Start the guided tour from anywhere inside the app shell (Help uses it to replay). */
export function useTour(): TourApi {
  return useContext(TourContext);
}
