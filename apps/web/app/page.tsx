"use client";
import {useEffect, useState} from "react";

type Match = {id:string; name:string; duration:number};
const api = "http://127.0.0.1:8000/api/v1/matches";

export default function Library() {
  const [list,setList] = useState<Match[]>([]);
  const [active,select] = useState<Match>();
  const [error,warn] = useState("");
  const [busy,setBusy] = useState(true);

  async function refresh() {
    try {
      const response = await fetch(api,{credentials:"include"});
      if (!response.ok) throw Error();
      const rows = await response.json();
      setList(rows);
      select(rows[0]);
      setBusy(false);
    } catch { warn("Library unavailable. Start the API and reload."); }
  }
  useEffect(()=>{ void refresh(); },[]);

  async function upload(event:React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const data = new FormData(form);
    setBusy(true);
    warn("");
    try {
      const query = new URLSearchParams({name:String(data.get("title")),permission:"true"});
      const res = await fetch(api+"?"+query,{method:"POST",credentials:"include",
        headers:{"x-volley":"upload"},body:data.get("video") as File});
      if (!res.ok) throw Error((await res.json()).detail);
      form.reset();
      await refresh();
    } catch(e) {
      warn(e instanceof Error ? e.message : "Upload failed. Retry.");
      setBusy(false);
    }
  }

  return <main>
    <header><strong>◉ VolleyAI</strong><span>Local workspace</span></header>
    <h1>Match library</h1>
    <div className="grid">
      <section>
        {active ? <><video controls preload="metadata" src={api+"/"+active.id+"/video"}/>
          <h2>{active.name}</h2></> :
          <div className="court"><b>Review your first match</b><p>Select a short test recording to begin.</p></div>}
        <h3>Recordings · {list.length}</h3>
        {list.map(m=><button className="row" key={m.id} aria-pressed={active?.id===m.id}
          onClick={()=>select(m)}>{m.name}<span>{Math.round(m.duration)} s</span></button>)}
      </section>
      <form onSubmit={upload}>
        <h2>Add a recording</h2>
        <label>Match name<input name="title" required maxLength={120} placeholder="Home vs Academy"/></label>
        <label>H.264 MP4 · 32 MiB default<input type="file" name="video" required accept="video/mp4"/></label>
        <label><input type="checkbox" required/> I have permission to use this recording.</label>
        <button disabled={busy}>{busy?"Working…":"Upload recording"}</button>
        <p>Test clips only. Access is tied to this browser for seven days.</p>
        {error && <p role="alert">{error}</p>}
      </form>
    </div>
  </main>;
}
