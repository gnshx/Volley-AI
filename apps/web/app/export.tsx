import type { FormEvent } from "react";

type Label = { kind: string; ms: number; revision: number; id: string };

export default function ExportLabels({
  source,
  duration,
  events,
  incomplete,
}: {
  source: string;
  duration: number;
  events: Label[];
  incomplete: boolean;
}) {
  function download(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const data = new FormData(e.currentTarget);
    if (incomplete || !data.has("permission") || !data.has("reviewed")) return;
    const manifest = {
      schema: 1,
      source,
      duration,
      venue: data.get("venue"),
      match: data.get("match"),
      split: data.get("split"),
      trainingPermission: true,
      fullyReviewed: true,
      events: events
        .filter((t) => ["Serve", "Attack"].includes(t.kind))
        .map(({ id, revision, kind, ms }) => ({ id, revision, kind, ms })),
    };
    const a = document.createElement("a");
    a.href = URL.createObjectURL(
      new Blob([JSON.stringify(manifest, null, 2)], {
        type: "application/json",
      }),
    );
    a.download = source + ".json";
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  }
  return (
    <details className="labels">
      <summary>Export labels for local training</summary>
      {incomplete ? (
        <p>
          Resolve pending serves, attacks and unknown actions before exporting.
        </p>
      ) : (
        <form onSubmit={download}>
          <p>
            Use consistent private codes across recordings. This download
            contains confirmed serve and attack timestamps, without video,
            player names or notes.
          </p>
          <label>
            Match code
            <input
              name="match"
              required
              pattern="[A-Za-z0-9_]+"
              maxLength={64}
            />
          </label>
          <label>
            Venue code
            <input
              name="venue"
              required
              pattern="[A-Za-z0-9_]+"
              maxLength={64}
            />
          </label>
          <label>
            Dataset split
            <select name="split" required defaultValue="">
              <option disabled value="">
                Choose a split
              </option>
              <option value="train">Training</option>
              <option value="validation">Validation</option>
              <option value="test">Held-out test</option>
            </select>
          </label>
          <label>
            <input required type="checkbox" name="reviewed" /> I reviewed the
            full recording for serves and attacks.
          </label>
          <label>
            <input required type="checkbox" name="permission" /> I have explicit
            permission for local model training and evaluation.
          </label>
          <button>Download JSON labels</button>
        </form>
      )}
    </details>
  );
}
