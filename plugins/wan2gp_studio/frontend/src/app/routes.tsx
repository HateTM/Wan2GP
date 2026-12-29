import { useEffect, useState } from "react";

export type RouteGroup = "create" | "library" | "manage" | "system";

export interface RouteDef {
  key: string;
  hash: string;
  label: string;
  group: RouteGroup;
  stage: number; // stage in which the full view is delivered
  developer?: boolean;
}

export const ROUTES: RouteDef[] = [
  { key: "generate", hash: "#/generate", label: "Generate", group: "create", stage: 2 },
  { key: "workflow", hash: "#/workflow", label: "Workflow", group: "create", stage: 5 },
  { key: "scene-studio", hash: "#/scene-studio", label: "Scene Studio", group: "create", stage: 6 },
  { key: "gallery", hash: "#/gallery", label: "Media Center", group: "library", stage: 4 },
  { key: "queue", hash: "#/queue", label: "Queue", group: "library", stage: 4 },
  { key: "models", hash: "#/models", label: "Models", group: "manage", stage: 6 },
  { key: "dashboard", hash: "#/dashboard", label: "Dashboard", group: "system", stage: 1 },
  { key: "resources", hash: "#/resources", label: "Resource Center", group: "system", stage: 6 },
  { key: "benchmark", hash: "#/benchmark", label: "Benchmark", group: "system", stage: 6, developer: true },
  { key: "plugins", hash: "#/plugins", label: "Plugins", group: "system", stage: 6 },
  { key: "settings", hash: "#/settings", label: "Settings", group: "system", stage: 6 },
];

export const ROUTE_GROUPS: Array<{ id: RouteGroup; label: string }> = [
  { id: "create", label: "Create" },
  { id: "library", label: "Library" },
  { id: "manage", label: "Manage" },
  { id: "system", label: "System" },
];

export const DEFAULT_ROUTE = ROUTES[0];

export function resolveHashRoute(hash: string): RouteDef {
  const clean = (hash || "").trim().split("?")[0];
  const target = clean === "#/h3-tests" ? "#/benchmark" : clean;
  return ROUTES.find((r) => r.hash === target) ?? DEFAULT_ROUTE;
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
