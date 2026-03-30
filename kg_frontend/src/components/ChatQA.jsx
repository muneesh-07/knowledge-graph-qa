import { useState, useRef, useEffect } from "react";
import { api } from "../api";

const PATH_META = {
  graph:  { color:"#22c55e", bg:"#0a1f0a", label:"graph traversal" },
  vector: { color:"#3b82f6", bg:"#0a0f1f", label:"vector search"   },
  fusion: { color:"#a855f7", bg:"#12091f", label:"fusion"           },
  none:   { color:"#555",    bg:"#111",    label:"no results"       },
};

const SUGGESTIONS = [
  "List all people in the knowledge graph",
  "What organizations exist?",
  "Who is Andrew Kiss?",
  "List all projects",
];

function TypingDots() {
  return (
    <div style={{ display:"flex", gap:5, padding:"4px 0" }}>
      {[0,1,2].map(i => (
        <div key={i} style={{
          width:6, height:6, borderRadius:"50%", background:"#3a3a5a",
          animation:`pulse2 1.2s ease-in-out infinite`,
          animationDelay:`${i*0.18}s`,
        }}/>
      ))}
    </div>
  );
}

function Msg({ m }) {
  const [cOpen, setCOpen] = useState(false);

  if (m.role === "user") return (
    <div style={{ display:"flex", justifyContent:"flex-end", animation:"fadeIn .25s ease" }}>
      <div style={{
        maxWidth:"72%", padding:"10px 14px",
        borderRadius:"16px 16px 4px 16px",
        background:"#191d35", border:"1px solid #252a48",
        fontSize:14, lineHeight:1.65, color:"#dde1f5",
      }}>{m.text}</div>
    </div>
  );

  if (m.role === "typing") return (
    <div style={{ display:"flex", gap:10, alignItems:"center", animation:"fadeIn .2s ease" }}>
      <BotAvatar/>
      <div style={{ background:"#13131e", border:"1px solid #1e1e30", borderRadius:12, padding:"10px 14px" }}>
        <TypingDots/>
      </div>
    </div>
  );

  const pm = PATH_META[m.path] || PATH_META.none;
  return (
    <div style={{ display:"flex", gap:10, alignItems:"flex-start", animation:"fadeIn .3s ease" }}>
      <BotAvatar/>
      <div style={{ flex:1, minWidth:0 }}>
        {/* Answer */}
        <div style={{
          background:"#13131e", border:"1px solid #1e1e30",
          borderRadius:"4px 16px 16px 16px",
          padding:"12px 16px", fontSize:14, lineHeight:1.7, color:"#dde1f5",
          marginBottom:8,
        }}>
          {m.text}
        </div>
        {/* Meta row */}
        <div style={{ display:"flex", gap:8, flexWrap:"wrap", alignItems:"center" }}>
          {/* Path badge */}
          <div style={{
            display:"inline-flex", alignItems:"center", gap:5,
            padding:"3px 10px", borderRadius:20,
            background: pm.bg, border:`1px solid ${pm.color}33`,
            fontSize:11, color:pm.color, fontFamily:"'DM Mono',monospace",
          }}>
            <span style={{ width:5, height:5, borderRadius:"50%", background:pm.color, display:"inline-block" }}/>
            {pm.label}
          </div>
          {/* Intent badge */}
          {m.intent && m.intent !== "multi_hop" && (
            <div style={{
              padding:"3px 10px", borderRadius:20, fontSize:11,
              background:"#111", border:"1px solid #222",
              color:"#555", fontFamily:"'DM Mono',monospace",
            }}>
              {m.intent.replace("_"," ")}
            </div>
          )}
          {/* Cached badge */}
          {m.cached && (
            <div style={{
              padding:"3px 10px", borderRadius:20, fontSize:11,
              background:"#0a1a0a", border:"1px solid #1a3a1a",
              color:"#4ade80", fontFamily:"'DM Mono',monospace",
            }}>
              ⚡ cached
            </div>
          )}
        </div>
        {/* Cypher toggle */}
        {m.cypher && (
          <div style={{ marginTop:8 }}>
            <button onClick={() => setCOpen(o=>!o)} style={{
              background:"none", border:"none", cursor:"pointer",
              fontSize:11, color:"#444", fontFamily:"'DM Mono',monospace",
              display:"flex", alignItems:"center", gap:4, padding:0,
            }}>
              <span style={{
                display:"inline-block", transition:"transform .15s",
                transform: cOpen ? "rotate(90deg)" : "none", fontSize:9,
              }}>▶</span>
              {cOpen ? "hide" : "view"} cypher query
            </button>
            {cOpen && (
              <pre style={{
                marginTop:6, padding:"10px 14px",
                background:"#0a0a14", border:"1px solid #1e1e2e",
                borderRadius:8, fontSize:11.5, color:"#7dd3fc",
                fontFamily:"'DM Mono',monospace", overflowX:"auto",
                lineHeight:1.65, whiteSpace:"pre-wrap", animation:"fadeIn .2s",
              }}>
                {m.cypher}
              </pre>
            )}
          </div>
        )}
      </div>
    </div>
  );
}

function BotAvatar() {
  return (
    <div style={{
      width:30, height:30, borderRadius:9, flexShrink:0,
      background:"#0f1430", border:"1px solid #1e2550",
      display:"flex", alignItems:"center", justifyContent:"center",
    }}>
      <svg width="14" height="14" viewBox="0 0 24 24" fill="none">
        <polygon points="12,2 22,8.5 22,15.5 12,22 2,15.5 2,8.5" fill="none" stroke="#4f6ef7" strokeWidth="2"/>
        <circle cx="12" cy="12" r="3" fill="#4f6ef7"/>
      </svg>
    </div>
  );
}

export default function ChatQA() {
  const [msgs,    setMsgs]   = useState([]);
  const [input,   setInput]  = useState("");
  const [busy,    setBusy]   = useState(false);
  const bottomRef            = useRef(null);
  const inputRef             = useRef(null);

  useEffect(() => { bottomRef.current?.scrollIntoView({ behavior:"smooth" }); }, [msgs]);

  async function send(text) {
    const q = (text || input).trim();
    if (!q || busy) return;
    setInput("");
    setMsgs(p => [...p, { role:"user", text:q }, { role:"typing" }]);
    setBusy(true);
    try {
      const r = await api.query(q);
      setMsgs(p => [
        ...p.filter(m => m.role !== "typing"),
        {
          role:"assistant",
          text:   r.answer || "No answer.",
          path:   r.retrieval_path || "none",
          cypher: r.cypher || "",
          intent: r.intent || "",
          cached: !!r.cached,
        },
      ]);
    } catch(e) {
      setMsgs(p => [...p.filter(m => m.role !== "typing"),
        { role:"assistant", text:`Error: ${e.message}`, path:"none", cypher:"", intent:"", cached:false }
      ]);
    } finally {
      setBusy(false);
      setTimeout(() => inputRef.current?.focus(), 50);
    }
  }

  return (
    <div style={{ display:"flex", flexDirection:"column", height:"100%", minHeight:0 }}>
      {/* Messages */}
      <div style={{ flex:1, overflowY:"auto", padding:"24px 20px 8px" }}>
        {msgs.length === 0 && (
          <div style={{ textAlign:"center", paddingTop:64, animation:"fadeIn .4s" }}>
            <svg width="44" height="44" viewBox="0 0 24 24" fill="none" style={{ margin:"0 auto 16px", display:"block" }}>
              <polygon points="12,2 22,8.5 22,15.5 12,22 2,15.5 2,8.5" fill="none" stroke="#2a3060" strokeWidth="1.5"/>
              <polygon points="12,5 19,9 19,15 12,19 5,15 5,9" fill="#0f1430" stroke="#3b4fd4" strokeWidth="1"/>
              <circle cx="12" cy="12" r="2.5" fill="#4f6ef7"/>
            </svg>
            <div style={{ fontSize:20, fontWeight:600, color:"#dde1f5", marginBottom:6 }}>Knowledge Graph Q&A</div>
            <div style={{ fontSize:13, color:"#555", marginBottom:32 }}>Ask anything about people, projects, teams and services</div>
            <div style={{ display:"flex", flexDirection:"column", gap:7, alignItems:"center" }}>
              {SUGGESTIONS.map((s,i) => (
                <button key={i} onClick={() => send(s)} style={{
                  padding:"8px 18px", borderRadius:22,
                  background:"transparent", border:"1px solid #1e1e30",
                  color:"#666", fontSize:13, cursor:"pointer",
                  fontFamily:"'DM Sans',sans-serif", transition:"all .15s",
                }}
                  onMouseEnter={e=>{e.target.style.borderColor="#3b4fd4";e.target.style.color="#9aa5e8";}}
                  onMouseLeave={e=>{e.target.style.borderColor="#1e1e30";e.target.style.color="#666";}}
                >{s}</button>
              ))}
            </div>
          </div>
        )}
        <div style={{ display:"flex", flexDirection:"column", gap:14 }}>
          {msgs.map((m,i) => <Msg key={i} m={m}/>)}
        </div>
        <div ref={bottomRef}/>
      </div>

      {/* Input */}
      <div style={{ padding:"12px 20px 18px", borderTop:"1px solid #13131e" }}>
        <div style={{
          display:"flex", gap:8, alignItems:"flex-end",
          background:"#0f0f1a", border:"1px solid #1e1e2e",
          borderRadius:14, padding:"8px 8px 8px 14px",
        }}>
          <textarea ref={inputRef} value={input}
            onChange={e => setInput(e.target.value)}
            onKeyDown={e => { if(e.key==="Enter" && !e.shiftKey){ e.preventDefault(); send(); }}}
            placeholder="Ask about your knowledge graph…"
            rows={1}
            style={{
              flex:1, background:"transparent", border:"none", outline:"none",
              color:"#dde1f5", fontSize:14, fontFamily:"'DM Sans',sans-serif",
              resize:"none", lineHeight:1.6, paddingTop:2, maxHeight:120, overflowY:"auto",
            }}
          />
          <button onClick={() => send()} disabled={busy || !input.trim()} style={{
            width:34, height:34, borderRadius:10, border:"none",
            background: busy||!input.trim() ? "#13131e" : "#3b4fd4",
            color: busy||!input.trim() ? "#333" : "#fff",
            cursor: busy||!input.trim() ? "default" : "pointer",
            display:"flex", alignItems:"center", justifyContent:"center",
            fontSize:15, transition:"all .15s", flexShrink:0,
          }}>
            {busy
              ? <div style={{ width:14,height:14,border:"2px solid #333",borderTopColor:"#666",borderRadius:"50%",animation:"spin 0.8s linear infinite" }}/>
              : "↑"
            }
          </button>
        </div>
        <div style={{ fontSize:11, color:"#333", marginTop:5, textAlign:"center", fontFamily:"'DM Mono',monospace" }}>
          Enter to send · Shift+Enter for new line
        </div>
      </div>
    </div>
  );
}