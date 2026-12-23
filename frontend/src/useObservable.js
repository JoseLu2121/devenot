import { useSyncExternalStore } from "react";

export function useObservable(observable) {
  useSyncExternalStore(observable.subscribe, observable.revision);
  return observable;
}
