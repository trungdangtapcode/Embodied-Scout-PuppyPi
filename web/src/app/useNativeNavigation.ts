import { useEffect, useRef } from "preact/hooks";

type NativePort = { postMessage: (value: string) => void };
export type NativeNavigationHandler = {
  back: () => "handled" | "exit";
  onError: (text: string) => void;
};

export function useNativeNavigation(
  back: NativeNavigationHandler["back"],
  onError: NativeNavigationHandler["onError"],
) {
  const latest = useRef({ back, onError });
  latest.current = { back, onError };
  useEffect(() => {
    const port = (window as Window & { ScoutNavigation?: NativePort }).ScoutNavigation;
    if (!port) return;
    let generation = "";
    const ready = (event: Event) => {
      const value = (event as CustomEvent).detail;
      if (typeof value?.generation !== "string" || value.generation.length > 100) return;
      generation = value.generation;
      port.postMessage(JSON.stringify({ version: 1, type: "ready", generation }));
    };
    const handle = (event: Event) => {
      const value = (event as CustomEvent).detail;
      if (!generation || value?.generation !== generation || !Number.isSafeInteger(value.id))
        return;
      let action: "handled" | "exit" = "handled";
      try {
        action = latest.current.back();
      } catch {
        latest.current.onError("Navigation failed. Controls remain stopped; try Back again.");
      }
      port.postMessage(
        JSON.stringify({ version: 1, type: "back_result", generation, id: value.id, action }),
      );
    };
    window.addEventListener("scout-native-ready", ready);
    window.addEventListener("scout-native-back", handle);
    port.postMessage(JSON.stringify({ version: 1, type: "hello" }));
    return () => {
      window.removeEventListener("scout-native-ready", ready);
      window.removeEventListener("scout-native-back", handle);
    };
  }, []);
}
