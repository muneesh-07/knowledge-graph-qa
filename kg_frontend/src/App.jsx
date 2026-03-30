import { useState, useEffect } from "react";
import { api } from "./api";
import ChatQA        from "./components/ChatQA";
import GraphExplorer from "./components/GraphExplorer";
import Dashboard     from "./components/Dashboard";

const TABS = [
  { id:"chat",  label:"Chat Q&A",       icon:"M8 12h.01M12 12h.01M16 12h.01M21 12c0 4.418-4.03 8-9 8a9.863 9.863 0 01-4.255-.949L3 20l1.395-3.72C3.512 15.042 3 13.574 3 12c0-4.418 4.03-8 9-8s9 3.582 9 8z" },
  { id:"graph", label:"Graph Explorer", icon:"M13 10V3L4 14h7v7l9-11h-7z" },
  { id:"dash",  label:"Dashboard",      icon:"M9 19v-6a2 2 0 00-2-2H5a2 2 0 00-2 2v6a2 2 0 002 2h2a2 2 0 002-2zm0 0V9a2 2 0 012-2h2a2 2 0 012 2v10m-6 0a2 2 0 002 2h2a2 2 0 002-2m0 0V5a2 2 0 012-2h2a2 2 0 012 2v14a2 2 0 01-2 2h-2a2 2 0 01-2-2z" },
];

export default function App() {
  const [tab,     setTab]    = useState("chat");
  const [online,  setOnline] = useState(null);

  useEffect(() => {
    api.health()
      .then(h => setOnline(h.neo4j === "ok"))
      .catch(() => setOnline(false));
  }, []);

  return (
    <div style={{
      width:"100vw", height:"100vh", display:"flex", flexDirection:"column",
      background:"#0a0a0f", color:"#e8e8f0", fontFamily:"'DM Sans',sans-serif",
      overflow:"hidden",
    }}>
      <style>{`
        * { box-sizing:border-box; margin:0; padding:0; }
        ::-webkit-scrollbar { width:4px; height:4px; }
        ::-webkit-scrollbar-track { background:transparent; }
        ::-webkit-scrollbar-thumb { background:#2a2a3a; border-radius:2px; }
        ::selection { background:#3b4fd440; }
        @keyframes fadeIn { from{opacity:0;transform:translateY(6px)} to{opacity:1;transform:translateY(0)} }
        @keyframes spin { to{transform:rotate(360deg)} }
        @keyframes pulse2 { 0%,100%{opacity:.4} 50%{opacity:1} }
        @keyframes shimmer { 0%{background-position:-200% 0} 100%{background-position:200% 0} }
      `}</style>

      {/* Nav */}
      <nav style={{
        height:54, background:"#0d0d14",
        borderBottom:"1px solid #1a1a2e",
        display:"flex", alignItems:"center",
        padding:"0 20px", gap:4, flexShrink:0,
      }}>
        {/* Brand */}
        <div style={{ display:"flex", alignItems:"center", gap:9, marginRight:24 }}>
          <svg width="26" height="26" viewBox="0 0 24 24" fill="none">
            <polygon points="12,2 22,8.5 22,15.5 12,22 2,15.5 2,8.5" fill="none" stroke="#4f6ef7" strokeWidth="1.5"/>
            <polygon points="12,6 18,9.5 18,14.5 12,18 6,14.5 6,9.5" fill="#1a2060" stroke="#4f6ef7" strokeWidth="1"/>
            <circle cx="12" cy="12" r="2" fill="#4f6ef7"/>
          </svg>
          <div>
            <div style={{ fontSize:13, fontWeight:600, color:"#e8e8f0", letterSpacing:"-0.2px" }}>KnowledgeGraph</div>
            <div style={{ fontSize:9, color:"#444", letterSpacing:"1.5px", fontFamily:"'DM Mono',monospace" }}>Q&A SYSTEM</div>
          </div>
        </div>

        {/* Tabs */}
        {TABS.map(t => (
          <button key={t.id} onClick={() => setTab(t.id)} style={{
            display:"flex", alignItems:"center", gap:7,
            padding:"6px 14px", borderRadius:8, border:"none",
            background: tab===t.id ? "#1a1f35" : "transparent",
            color: tab===t.id ? "#e8e8f0" : "#555",
            fontSize:13, cursor:"pointer", transition:"all .15s",
            outline:"none", fontFamily:"'DM Sans',sans-serif",
          }}>
            <svg width="15" height="15" viewBox="0 0 24 24" fill="none"
              stroke={tab===t.id?"#4f6ef7":"currentColor"} strokeWidth="2"
              strokeLinecap="round" strokeLinejoin="round">
              <path d={t.icon}/>
            </svg>
            {t.label}
          </button>
        ))}

        {/* Status */}
        <div style={{ marginLeft:"auto", display:"flex", alignItems:"center", gap:7 }}>
          <div style={{
            width:7, height:7, borderRadius:"50%",
            background: online===null ? "#555" : online ? "#22c55e" : "#ef4444",
            boxShadow: online ? "0 0 6px #22c55e88" : "none",
            animation: online===null ? "pulse2 1.5s infinite" : "none",
          }}/>
          <span style={{ fontSize:11, color:"#444", fontFamily:"'DM Mono',monospace" }}>
            {online===null ? "connecting…" : online ? "neo4j online" : "neo4j offline"}
          </span>
        </div>
      </nav>

      {/* Content */}
      <main style={{ flex:1, minHeight:0, overflow:"hidden" }}>
        {tab==="chat"  && <ChatQA />}
        {tab==="graph" && <GraphExplorer />}
        {tab==="dash"  && <Dashboard />}
      </main>
    </div>
  );
}