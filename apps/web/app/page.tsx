"use client";
import Review from "./review";
import { useEffect, useState } from "react";

type Match = { id: string; name: string; duration: number };
const api = "http://127.0.0.1:8000/api/v1/matches";

export default function Library() {
  const [list, setList] = useState<Match[]>([]);
  const [active, select] = useState<Match>();
  const [error, warn] = useState("");
  const [busy, setBusy] = useState(true);

  async function refresh() {
    try {
      const response = await fetch(api, { credentials: "include" });
      if (!response.ok) throw Error();
      const rows = await response.json();
      setList(rows);
      select(rows[0]);
      setBusy(false);
    } catch {
      warn("Library unavailable. Start the API and reload.");
    }
  }
  useEffect(() => {
    void refresh();
  }, []);

  async function upload(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const data = new FormData(form);
    setBusy(true);
    warn("");
    try {
      const query = new URLSearchParams({
        name: String(data.get("title")),
        permission: "true",
      });
      const res = await fetch(api + "?" + query, {
        method: "POST",
        credentials: "include",
        headers: { "x-volley": "upload" },
        body: data.get("video") as File,
      });
      if (!res.ok) throw Error((await res.json()).detail);
      form.reset();
      await refresh();
    } catch (e) {
      warn(e instanceof Error ? e.message : "Upload failed. Retry.");
      setBusy(false);
    }
  }

  return (
    <main>
      <header>
        <strong>◉ VolleyAI</strong>
        <span>Local workspace</span>
      </header>
      {active ? (
        <>
          <button className="sub back" onClick={() => select(undefined)}>
            ← Match library
          </button>
          <Review
            key={active.id}
            name={active.name}
            duration={active.duration}
            url={api + "/" + active.id}
          />
        </>
      ) : (
        <>
          <h1>Match library</h1>
          <div className="grid">
            <section>
              <div className="court">
                <svg viewBox="0 0 480 220" width="100%" aria-hidden="true">
                  <path
                    fill="#184e61"
                    stroke="#9cdddc"
                    strokeWidth="2"
                    d="M24 196L105 54H375L456 196Z"
                  />
                  <path
                    fill="#d9764c"
                    stroke="white"
                    strokeWidth="2"
                    d="M65 179L124 66H356L415 179Z"
                  />
                  <path
                    stroke="white"
                    strokeWidth="2"
                    d="M182 179L201 66M298 179L279 66M240 179V66"
                  />
                  <path
                    stroke="#d0ddee"
                    strokeWidth="4"
                    d="M240 190V124L240 7V56"
                  />
                  <path
                    fill="none"
                    stroke="#c5f467"
                    strokeWidth="2"
                    strokeDasharray="6 6"
                    d="M115 148Q222 -82 359 131"
                  />
                  <circle cx="309" cy="63" r="11" fill="#c5f467" />
                  {[126, 166, 206, 254, 294, 334].map((x) => (
                    <g key={x} fill={x < 240 ? "#e9f6ff" : "#182744"}>
                      <circle cx={x} cy="105" r="7" />
                      <circle cx={x + (x < 240 ? -12 : 12)} cy="144" r="8" />
                    </g>
                  ))}
                </svg>
                <b>
                  {list.length
                    ? "Return to the court"
                    : "Review your first match"}
                </b>
                <p>Mark rallies, check contacts and share verified counts.</p>
              </div>
              <h3>Recordings · {list.length}</h3>
              {list.map((m) => (
                <button className="row" key={m.id} onClick={() => select(m)}>
                  {m.name}
                  <span>{Math.round(m.duration)} s</span>
                </button>
              ))}
            </section>
            <form onSubmit={upload}>
              <h2>Add a recording</h2>
              <label>
                Match name
                <input
                  name="title"
                  required
                  maxLength={120}
                  placeholder="Home vs Academy"
                />
              </label>
              <label>
                H.264 MP4 · 32 MiB default
                <input type="file" name="video" required accept="video/mp4" />
              </label>
              <label>
                <input type="checkbox" required /> I have permission to use this
                recording.
              </label>
              <button disabled={busy}>
                {busy ? "Working…" : "Upload recording"}
              </button>
              <p>
                Test clips only. Access is tied to this browser for seven days.
              </p>
              {error && <p role="alert">{error}</p>}
            </form>
          </div>
        </>
      )}
    </main>
  );
}
