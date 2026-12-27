import ExportLabels from "./export";
import { useState, useEffect, useRef } from "react";

type Tag = {
  id: string;
  revision: number;
  ms: number;
  end: number | null;
  kind: string;
  team: string;
  player: string;
  note: string;
  state: string;
};
const kinds = ["Serve", "Attack", "Rally", "Unknown"];
const clock = (ms: number) =>
  String(Math.floor(ms / 60000)).padStart(2, "0") +
  ":" +
  ((ms % 60000) / 1000).toFixed(2).padStart(5, "0");

export default function Review({
  url,
  name,
  duration,
}: {
  url: string;
  name: string;
  duration: number;
}) {
  const video = useRef<HTMLVideoElement>(null);
  const [history, setHistory] = useState<Tag[]>([]);
  const [draft, edit] = useState<Tag>();
  const [busy, lock] = useState(true);
  const [error, warn] = useState("");
  const [time, tick] = useState(0);
  const [kind, filter] = useState("");
  const [team, side] = useState("");
  const [query, search] = useState("");
  const [report, show] = useState(false);
  const [undo, remember] = useState<Tag[]>([]);
  const stop = useRef<number | null>(null);
  const max = Math.round(duration * 1000);
  const latest = new Map<string, Tag>();
  history.forEach((t) => {
    if ((latest.get(t.id)?.revision ?? 0) < t.revision) latest.set(t.id, t);
  });
  const tags = Array.from(latest.values())
    .filter((t) => t.state !== "Deleted")
    .sort((a, b) => a.ms - b.ms);
  const confirmed = tags.filter((t) => t.state === "Confirmed");
  const visible = tags.filter(
    (t) =>
      (!kind || kind === t.kind) &&
      (!team || team === t.team) &&
      [t.player, t.note, t.state]
        .join(" ")
        .toLowerCase()
        .includes(query.toLowerCase()),
  );
  useEffect(() => {
    fetch(url + "/history", { credentials: "include", cache: "no-store" })
      .then(async (r) => {
        if (!r.ok) throw Error();
        setHistory(await r.json());
        lock(false);
      })
      .catch(() => warn("Could not open review. Reload to retry."));
  }, [url]);

  function seek(ms: number, end: number | null = null) {
    const v = video.current!;
    v.pause();
    v.currentTime = ms / 1000;
    stop.current = end;
    if (end !== null) void v.play();
  }
  function now() {
    return Math.min(max, Math.round(video.current!.currentTime * 1000));
  }
  function add(kind: string) {
    video.current!.pause();
    const ms = now();
    edit({
      id: crypto.randomUUID(),
      revision: 0,
      ms,
      kind,
      team: kind === "Rally" ? "Both" : team || "Home",
      end: kind === "Rally" ? Math.min(ms + 5000, max) : null,
      player: "",
      note: "",
      state: "Pending",
    });
  }
  useEffect(() => {
    function keys(e: KeyboardEvent) {
      if (
        e.ctrlKey ||
        e.metaKey ||
        e.altKey ||
        e.repeat ||
        busy ||
        report ||
        (e.target as Element).closest("input,textarea,select,button,video")
      )
        return;
      const v = video.current!;
      if (e.key === " ") {
        e.preventDefault();
        if (v.paused) void v.play();
        else v.pause();
      }
      if (e.key === "ArrowLeft" || e.key === "ArrowRight") {
        e.preventDefault();
        seek(
          Math.max(
            0,
            Math.min(max, now() + (e.key === "ArrowLeft" ? -100 : 100)),
          ),
        );
      }
      if (!draft && ["s", "a", "r"].includes(e.key))
        add(kinds["sar".indexOf(e.key)]);
    }
    window.addEventListener("keydown", keys);
    return () => window.removeEventListener("keydown", keys);
  });
  async function save(tag: Tag, revert = false) {
    lock(true);
    warn("");
    try {
      const r = await fetch(url + "/events", {
        method: "POST",
        credentials: "include",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(tag),
      });
      const result = await r.json();
      if (!r.ok)
        throw Error(
          typeof result.detail === "string"
            ? result.detail
            : "Check the event fields.",
        );
      remember(
        revert
          ? undo.slice(0, -1)
          : [...undo, latest.get(tag.id) ?? { ...tag, state: "Deleted" }],
      );
      setHistory([...history, result]);
      edit(undefined);
    } catch (e) {
      warn(e instanceof Error ? e.message : "Save failed. Retry.");
    } finally {
      lock(false);
    }
  }
  const [status, message] = useState("");
  async function scan() {
    lock(true);
    warn("");
    message("Scanning for motion…");
    try {
      const r = await fetch(url + "/scan", {
        method: "POST",
        credentials: "include",
        headers: { "X-Volley": "scan" },
      });
      if (!r.ok) throw Error();
      const rows: Tag[] = await r.json();
      setHistory(rows);
      message(
        "Scan complete. Check pending rally boundaries before confirming.",
      );
    } catch {
      message("");
      warn("Scan failed. Try again with a shorter clip.");
    } finally {
      lock(false);
    }
  }
  const last = undo.at(-1);
  return (
    <>
      <div className="bar">
        <h1>{name}</h1>
        <button
          disabled={busy}
          onClick={() => {
            video.current!.pause();
            show(!report);
          }}
        >
          {report ? "Back to review" : "Match report ↗"}
        </button>
      </div>
      {error && <p role="alert">{error}</p>}
      <div hidden={report}>
        <div className="grid">
          <section>
            <video
              controls
              preload="metadata"
              ref={video}
              src={url + "/video"}
              onTimeUpdate={() => {
                tick(now());
                if (stop.current !== null && now() >= stop.current) {
                  video.current!.pause();
                  stop.current = null;
                }
              }}
            />
            <div className="panel">
              <div className="bar">
                <strong>{clock(time)}</strong>
                <span>Space · Play / pause　← → · 0.1 s</span>
              </div>
              <div className="track">
                <i style={{ width: (time / max) * 100 + "%" }} />
                {tags.map((t) => (
                  <button
                    key={t.id}
                    className={t.kind}
                    title={t.kind + " " + clock(t.ms)}
                    style={{ left: (t.ms / max) * 100 + "%" }}
                    onClick={() => seek(t.ms)}
                  />
                ))}
              </div>
              <div className="tools">
                {kinds.slice(0, 3).map((k) => (
                  <button
                    key={k}
                    disabled={busy || !!draft}
                    onClick={() => add(k)}
                  >
                    + {k} <kbd>{k[0]}</kbd>
                  </button>
                ))}
                <button
                  className="sub"
                  disabled={!last || busy || !!draft}
                  onClick={() =>
                    last &&
                    save(
                      { ...last, revision: latest.get(last.id)!.revision },
                      true,
                    )
                  }
                >
                  Undo
                </button>
              </div>
              <div>
                <button
                  className="sub"
                  disabled={busy || !!draft}
                  onClick={scan}
                >
                  Find motion · Rally suggestions
                </button>
                <p role="status">{status}</p>
              </div>
            </div>
          </section>
          <aside className="panel">
            {draft ? (
              <fieldset disabled={busy}>
                <h2>{draft.revision ? "Edit event" : "New event"}</h2>
                <label>
                  Action
                  <select
                    value={draft.kind}
                    onChange={(e) => {
                      const k = e.target.value;
                      edit({
                        ...draft,
                        kind: k,
                        team:
                          k === "Rally"
                            ? "Both"
                            : draft.team === "Both"
                              ? "Home"
                              : draft.team,
                        end:
                          k === "Rally" ? Math.min(max, draft.ms + 5000) : null,
                      });
                    }}
                  >
                    {kinds.map((k) => (
                      <option key={k}>{k}</option>
                    ))}
                  </select>
                </label>
                {draft.kind !== "Rally" && (
                  <div className="tools">
                    <label>
                      Team
                      <select
                        value={draft.team}
                        onChange={(e) =>
                          edit({ ...draft, team: e.target.value })
                        }
                      >
                        <option>Home</option>
                        <option>Away</option>
                      </select>
                    </label>
                    <label>
                      Player
                      <input
                        maxLength={32}
                        value={draft.player}
                        onChange={(e) =>
                          edit({ ...draft, player: e.target.value })
                        }
                      />
                    </label>
                  </div>
                )}
                {(["ms", "end"] as const).map(
                  (f) =>
                    draft[f] !== null && (
                      <div className="tools" key={f}>
                        <label>
                          {f === "ms" ? "Start" : "End"} (ms)
                          <input
                            type="number"
                            min={0}
                            max={max}
                            value={draft[f]}
                            onChange={(e) =>
                              edit({ ...draft, [f]: Number(e.target.value) })
                            }
                          />
                        </label>
                        <button
                          className="sub"
                          onClick={() => edit({ ...draft, [f]: now() })}
                        >
                          Use playhead
                        </button>
                      </div>
                    ),
                )}
                <label>
                  Coach note
                  <textarea
                    maxLength={500}
                    value={draft.note}
                    onChange={(e) => edit({ ...draft, note: e.target.value })}
                  />
                </label>
                <div className="tools">
                  {["Confirmed", "Pending", "Rejected", "Deleted"].map(
                    (state, i) =>
                      (i < 2 || draft.revision > 0) && (
                        <button
                          key={state}
                          className={i ? "sub" : ""}
                          onClick={() => save({ ...draft, state })}
                        >
                          {["Confirm", "Save pending", "Reject", "Delete"][i]}
                        </button>
                      ),
                  )}
                  <button className="sub" onClick={() => edit(undefined)}>
                    Cancel
                  </button>
                </div>
                {history
                  .filter((t) => t.id === draft.id)
                  .map((t) => (
                    <p key={t.revision}>
                      v{t.revision} · {t.team} {t.kind} · {clock(t.ms)} ·{" "}
                      {t.state} {t.note}
                    </p>
                  ))}
              </fieldset>
            ) : (
              <>
                <div className="bar">
                  <h2>Events</h2>
                  <span>
                    {visible.length} / {tags.length}
                  </span>
                </div>
                <div className="tools">
                  <select
                    aria-label="Filter action"
                    value={kind}
                    onChange={(e) => filter(e.target.value)}
                  >
                    <option value="">All actions</option>
                    {kinds.map((k) => (
                      <option key={k}>{k}</option>
                    ))}
                  </select>
                  <select
                    aria-label="Filter team"
                    value={team}
                    onChange={(e) => side(e.target.value)}
                  >
                    <option value="">All teams</option>
                    <option>Home</option>
                    <option>Away</option>
                  </select>
                </div>
                <input
                  type="search"
                  placeholder="Player, status or note"
                  value={query}
                  onChange={(e) => search(e.target.value)}
                />
                {!visible.length && (
                  <p>
                    {tags.length
                      ? "No matching events."
                      : "Pause at contact and choose Serve or Attack. Mark both boundaries for a rally."}
                  </p>
                )}
                {visible.map((t) => (
                  <div className="event" key={t.id}>
                    <button className="link" onClick={() => seek(t.ms, t.end)}>
                      {clock(t.ms)} · {t.kind}
                      <small>
                        {t.team} {t.player} · {t.state}
                      </small>
                    </button>
                    <button
                      className="sub"
                      disabled={busy}
                      onClick={() => {
                        seek(t.ms);
                        edit(t);
                      }}
                    >
                      Edit
                    </button>
                  </div>
                ))}
              </>
            )}
          </aside>
        </div>
      </div>
      {report && (
        <section className="panel report">
          <div className="bar">
            <h2>Verified actions</h2>
            <button onClick={() => window.print()}>Print / Save PDF</button>
          </div>
          <p>
            {confirmed.length} confirmed ·{" "}
            {tags.filter((t) => t.state === "Pending").length} pending ·{" "}
            {tags.filter((t) => t.state === "Rejected").length} rejected
          </p>
          <table>
            <thead>
              <tr>
                <th>Team</th>
                <th>Serves</th>
                <th>Attacks</th>
                <th>Unknown</th>
              </tr>
            </thead>
            <tbody>
              {["Home", "Away"].map((s) => (
                <tr key={s}>
                  <th>{s}</th>
                  {["Serve", "Attack", "Unknown"].map((k) => (
                    <td key={k}>
                      {
                        confirmed.filter((t) => t.team === s && t.kind === k)
                          .length
                      }
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
          <h3>Video evidence · {confirmed.length}</h3>
          {confirmed.map((t) => (
            <div className="event" key={t.id}>
              <a
                href={
                  url +
                  "/video#t=" +
                  t.ms / 1000 +
                  (t.end ? "," + t.end / 1000 : "")
                }
                target="_blank"
                rel="noreferrer"
              >
                {clock(t.ms)} · {t.team} {t.player} · {t.kind}
              </a>{" "}
              {t.note}
            </div>
          ))}
          <p>
            Counts cover confirmed annotations only. Links require this browser
            session. Outcomes are unrecorded.
          </p>
          <ExportLabels
            source={url.split("/").pop()!}
            duration={max}
            events={confirmed}
            incomplete={tags.some(
              (t) =>
                t.kind !== "Rally" &&
                (t.state === "Pending" ||
                  (t.kind === "Unknown" && t.state === "Confirmed")),
            )}
          />
        </section>
      )}
    </>
  );
}
