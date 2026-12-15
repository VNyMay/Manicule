const KINDS = new Set(["maps", "molecules"]);
const kind = new URL(self.location.href).searchParams.get("kind");
let runner = null;
let latest = null;
let busy = false;

async function pump() {
  busy = true;
  while (latest) {
    const job = latest;
    latest = null;
    try {
      if (!KINDS.has(kind)) throw new Error("unknown runner");
      runner ??= await import(new URL(`../app/runners/${kind}.js`, import.meta.url).href);
      if (job.input === null) {
        await runner.run([]);
        postMessage({ id: job.id, result: { ready: true } });
      } else {
        const [result] = await runner.run([job.input]);
        postMessage({ id: job.id, result });
      }
    } catch (error) {
      postMessage({ id: job.id, result: { error: String((error && error.message) || error) } });
    }
  }
  busy = false;
}

onmessage = ({ data }) => {
  if (latest) postMessage({ id: latest.id, result: { skipped: true } });
  latest = data;
  if (!busy) pump();
};
