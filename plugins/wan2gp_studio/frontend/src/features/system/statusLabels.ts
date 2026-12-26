export function sessionLabel(session?: string) {
  if (session === "lazy") return "Starts on first job";
  if (session === "ready") return "Ready";
  return session || "Unknown";
}

export function pluginStateLabel(state?: string) {
  if (state === "not_installed") return "Not installed";
  if (state === "enabled") return "Enabled";
  if (state === "disabled") return "Disabled";
  return state || "Unknown";
}
