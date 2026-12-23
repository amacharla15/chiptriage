// The demo is a copy of the site that reads saved files instead of the API. See scripts/save_demo.py.
export const demo = import.meta.env.MODE === "demo";

// /groups/2/compare?run=10&test=lh is saved as groups/2/compare/10-lh.json
export function savedFile(path: string) {
  return "." + path.replace("?run=", "/").replace("&test=", "-") + ".json";
}

export function logUrl(runId: number, test: string) {
  return demo ? `./runs/${runId}/${test}.log.txt` : `/api/runs/${runId}/tests/${test}/log`;
}
