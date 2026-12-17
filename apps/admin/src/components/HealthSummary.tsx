export function HealthSummary({ status = "unknown", musicAssistant }: { status?: string; musicAssistant?: string }) {
  return <><p>Service: {status}</p>{musicAssistant && <p>Music Assistant: {musicAssistant}</p>}</>;
}
