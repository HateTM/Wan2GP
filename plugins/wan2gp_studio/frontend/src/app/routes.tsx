import { useEffect, useState } from "react";

export interface RouteDef {
  key: string;
  hash: string;
  label: string;
  group: string;
  stage: number; // stage in which the full view is delivered
}

export const ROUTES: RouteDef[] = [
  { key: "dashboard", hash: "#/dashboard", label: "Dashboard", group: "Workspace", stage: 1 },
  { key: "generate", hash: "#/generate", label: "Generate", group: "Workspace", stage: 2 },
  { key: "workflow", hash: "#/workflow", label: "Workflow", group: "Workspace", stage: 5 },
  { key: "gallery", hash: "#/gallery", label: "Media Center", group: "Library", stage: 4 },
  { key: "queue", hash: "#/queue", label: "Queue", group: "Library", stage: 4 },
  { key: "models", hash: "#/models", label: "Models", group: "Manage", stage: 6 },
  { key: "resources", hash: "#/resources", label: "Resource Center", group: "System", stage: 6 },
  { key: "plugins", hash: "#/plugins", label: "Plugins", group: "System", stage: 6 },
  { key: "settings", hash: "#/settings", label: "Settings", group: "System", stage: 6 },
];

export const DEFAULT_ROUTE = ROUTES[0];

export function resolveHashRoute(hash: string): RouteDef {
  const clean = (hash || "").trim().split("?")[0];
  return ROUTES.find((r) => r.hash === clean) ?? DEFAULT_ROUTE;
}

export function useHashRoute(): [RouteDef, (route: RouteDef) => void] {
  const [current, setCurrent] = useState<RouteDef>(() =>
    resolveHashRoute(typeof window !== "undefined" ? window.location.hash : ""),
  );

  useEffect(() => {
    const onChange = () => setCurrent(resolveHashRoute(window.location.hash));
    window.addEventListener("hashchange", onChange);
    return () => window.removeEventListener("hashchange", onChange);
  }, []);

  const navigate = (route: RouteDef) => {
    window.location.hash = route.hash;
    setCurrent(route);
  };

  return [current, navigate];
}
