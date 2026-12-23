import { savedFile } from "./demo";

type Event = { test_id: string; status: string; time: string };
type OnEvent = (event: Event) => void;

const SLOWDOWN = 4; // a real run is over in under two seconds, too fast to follow

// follows a running run. returns a function that stops it.
export function watchRun(id: string, onEvent: OnEvent, onDone: () => void) {
  const source = new EventSource("/api/runs/" + id + "/events");
  source.onmessage = (message) => onEvent(JSON.parse(message.data));
  source.addEventListener("done", () => {
    source.close();
    onDone();
  });
  return () => source.close();
}

// plays the saved events of a finished run again, with their real order and gaps
export function replayRun(id: string, onEvent: OnEvent, onDone: () => void) {
  const timers: number[] = [];
  let stopped = false;
  fetch(savedFile(`/runs/${id}/events`))
    .then((reply) => reply.json())
    .then((events: Event[]) => {
      if (stopped) return;
      const start = Date.parse(events[0].time);
      const delay = (event: Event) => (Date.parse(event.time) - start) * SLOWDOWN;
      for (const event of events) timers.push(window.setTimeout(() => onEvent(event), delay(event)));
      timers.push(window.setTimeout(onDone, delay(events[events.length - 1]) + 300));
    })
    .catch(onDone);
  return () => {
    stopped = true;
    timers.forEach(clearTimeout);
  };
}
