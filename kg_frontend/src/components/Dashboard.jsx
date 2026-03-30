import { useState, useEffect, useRef } from "react";
import { api } from "../api";

const TYPE_HEX = {
  Person:"#3b82f6", Organization:"#f59e0b", Team:"#22c55e",
  Project:"#818cf8", Service:"#ef4444", Technology:"#06b6d4",
  Document:"#e879f9", Entity:"#52525b",
};

function StatCard({ label, value, color="#3b82f6", sub }) {
  return (
    <div style={{
      background:"#0f0f1a", border:"1px solid #1a1a2e",
      borderRadius:12, padding:"16px 18px",
      borderTop:`2px solid ${color}`,
    }}>
      <div style={{ fontSize:10,letterSpacing:2,color:"#444",fontFamily:"'DM Mono',monospace",marginBottom:8 }}>{label}</div>
      <div style={{ fontSize:28,fontWeight:600,color,fontFamily:"'DM Sans',sans-serif",lineHeight:1 }}>{value}</div>
      {sub && <div style={{ fontSize:11,color:"#444",marginTop:4,fontFamily:"'DM Mono',monospace" }}>{sub}</div>}
    </div>
  );
}

function BarRow({ label, count, max, color }) {
  const pct = max > 0 ? (count/max)*100 : 0;
  return (
    <div style={{ display:"flex",alignItems:"center",gap:10,marginBottom:7 }}>
      <div style={{ width:90,textAlign:"right",fontSize:11,color:"#666",fontFamily:"'DM Mono',monospace",flexShrink:0 }}>{label}</div>
      <div style={{ flex:1,height:6,background:"#13131e",borderRadius:3,overflow:"hidden" }}>
        <div style={{ width:`${pct}%`,height:"100%",background:color,borderRadius:3,transition:"width .6s ease" }}/>
      </div>
      <div style={{ width:28,textAlign:"right",fontSize:11,color:color,fontFamily:"'DM Mono',monospace" }}>{count}</div>
    </div>
  );
}

function CacheCard({ label, data }) {
  if (!data) return null;
  const rate = data.hit_rate || "0%";
  const pct  = parseFloat(rate);
  return (
    <div style={{
      background:"#0f0f1a",border:"1px solid #1a1a2e",borderRadius:10,
      padding:"12px 14px", flex:1,
    }}>
      <div style={{ fontSize:10,letterSpacing:1.5,color:"#444",fontFamily:"'DM Mono',monospace",marginBottom:8 }}>{label}</div>
      <div style={{ display:"flex",alignItems:"baseline",gap:6,marginBottom:6 }}>
        <span style={{ fontSize:20,fontWeight:600,color:"#4f6ef7",fontFamily:"'DM Sans',sans-serif" }}>{rate}</span>
        <span style={{ fontSize:11,color:"#444",fontFamily:"'DM Mono',monospace" }}>hit rate</span>
      </div>
      <div style={{ height:4,background:"#13131e",borderRadius:2,overflow:"hidden",marginBottom:6 }}>
        <div style={{ width:`${pct}%`,height:"100%",background:"#4f6ef7",borderRadius:2 }}/>
      </div>
      <div style={{ display:"flex",gap:12 }}>
        <span style={{ fontSize:10,color:"#444",fontFamily:"'DM Mono',monospace" }}>↑ {data.hits} hits</span>
        <span style={{ fontSize:10,color:"#333",fontFamily:"'DM Mono',monospace" }}>↓ {data.misses} misses</span>
        <span style={{ fontSize:10,color:"#333",fontFamily:"'DM Mono',monospace" }}>{data.size}/{data.maxsize}</span>
      </div>
    </div>
  );
}

export default function Dashboard() {
  const [stats,  setStats]  = useState(null);
  const [health, setHealth] = useState(null);
  const [cache,  setCache]  = useState(null);
  const [loading,setLoading]= useState(true);
  const [ts,     setTs]     = useState(null);

  async function load() {
    setLoading(true);
    try {
      const [s,h,c] = await Promise.all([
        api.stats().catch(()=>null),
        api.health().catch(()=>null),
        api.cacheStats().catch(()=>null),
      ]);
      setStats(s); setHealth(h); setCache(c);
      setTs(new Date());
    } finally { setLoading(false); }
  }

  useEffect(() => { load(); }, []);

  const nodeRows  = (stats?.nodes||[]).filter(r=>r.label && r.label!=="Entity");
  const relRows   = (stats?.relationships||[]);
  const maxNodes  = Math.max(...nodeRows.map(r=>r.count),1);
  const maxRels   = Math.max(...relRows.map(r=>r.count),1);

  return (
    <div style={{ height:"100%",overflowY:"auto",padding:"24px 24px" }}>
      {/* Header */}
      <div style={{ display:"flex",alignItems:"flex-start",justifyContent:"space-between",marginBottom:24 }}>
        <div>
          <div style={{ fontSize:10,letterSpacing:2,color:"#444",fontFamily:"'DM Mono',monospace",marginBottom:4 }}>ADMIN</div>
          <div style={{ fontSize:20,fontWeight:600,color:"#dde1f5" }}>Graph Dashboard</div>
        </div>
        <div style={{ display:"flex",alignItems:"center",gap:10 }}>
          {ts && <span style={{ fontSize:11,color:"#333",fontFamily:"'DM Mono',monospace" }}>{ts.toLocaleTimeString()}</span>}
          <button onClick={load} disabled={loading} style={{
            padding:"6px 14px",borderRadius:8,background:"transparent",
            border:"1px solid #1e1e2e",color:loading?"#333":"#666",
            fontSize:12,cursor:loading?"default":"pointer",
            fontFamily:"'DM Mono',monospace",display:"flex",alignItems:"center",gap:6,
          }}>
            <span style={{ display:"inline-block",animation:loading?"spin .8s linear infinite":"none" }}>↻</span>
            refresh
          </button>
        </div>
      </div>

      {/* Health bar */}
      <div style={{
        display:"flex",alignItems:"center",gap:10,marginBottom:22,
        padding:"10px 14px",background:"#0a0f0a",
        border:"1px solid #1a2a1a",borderRadius:10,
      }}>
        <div style={{
          width:8,height:8,borderRadius:"50%",
          background: health?.neo4j==="ok" ? "#22c55e" : "#ef4444",
          boxShadow: health?.neo4j==="ok" ? "0 0 8px #22c55e77" : "none",
        }}/>
        <span style={{ fontSize:12,color:health?.neo4j==="ok"?"#4ade80":"#f87171",fontFamily:"'DM Mono',monospace" }}>
          Neo4j {health?.neo4j==="ok" ? "online" : health?.neo4j || "—"}
        </span>
        <span style={{ marginLeft:"auto",fontSize:11,color:"#333",fontFamily:"'DM Mono',monospace" }}>
          API running · localhost:8000
        </span>
      </div>

      {/* KPI cards */}
      <div style={{ display:"grid",gridTemplateColumns:"repeat(3,1fr)",gap:12,marginBottom:22 }}>
        <StatCard label="TOTAL NODES"
          value={loading?"…":stats?.total_nodes?.toLocaleString()||"0"}
          color="#3b82f6"/>
        <StatCard label="RELATIONSHIPS"
          value={loading?"…":stats?.total_rels?.toLocaleString()||"0"}
          color="#a855f7"/>
        <StatCard label="NODE TYPES"
          value={loading?"…":nodeRows.length}
          color="#22c55e"/>
      </div>

      {/* Charts row */}
      <div style={{ display:"grid",gridTemplateColumns:"1fr 1fr",gap:16,marginBottom:22 }}>
        {/* Nodes by type */}
        <div style={{ background:"#0f0f1a",border:"1px solid #1a1a2e",borderRadius:12,padding:"16px 18px" }}>
          <div style={{ fontSize:10,letterSpacing:1.5,color:"#444",fontFamily:"'DM Mono',monospace",marginBottom:14 }}>NODES BY TYPE</div>
          {loading ? <div style={{ color:"#333",fontSize:12,fontFamily:"'DM Mono',monospace" }}>loading…</div>
            : nodeRows.length===0 ? <div style={{ color:"#333",fontSize:12 }}>No data — run ingestion first</div>
            : nodeRows.map(r => (
              <BarRow key={r.label} label={r.label} count={r.count} max={maxNodes} color={TYPE_HEX[r.label]||"#555"}/>
            ))
          }
        </div>

        {/* Relationships */}
        <div style={{ background:"#0f0f1a",border:"1px solid #1a1a2e",borderRadius:12,padding:"16px 18px" }}>
          <div style={{ fontSize:10,letterSpacing:1.5,color:"#444",fontFamily:"'DM Mono',monospace",marginBottom:14 }}>RELATIONSHIPS</div>
          {loading ? <div style={{ color:"#333",fontSize:12,fontFamily:"'DM Mono',monospace" }}>loading…</div>
            : relRows.length===0 ? <div style={{ color:"#333",fontSize:12 }}>No relationships yet</div>
            : relRows.map(r => (
              <BarRow key={r.type} label={r.type} count={r.count} max={maxRels} color="#4f6ef7"/>
            ))
          }
        </div>
      </div>

      {/* Cache stats */}
      {cache && (
        <div style={{ marginBottom:22 }}>
          <div style={{ fontSize:10,letterSpacing:2,color:"#444",fontFamily:"'DM Mono',monospace",marginBottom:10 }}>
            QUERY CACHE PERFORMANCE
          </div>
          <div style={{ display:"flex",gap:10 }}>
            <CacheCard label="ANSWERS" data={cache.answers}/>
            <CacheCard label="CYPHER"  data={cache.cyphers}/>
            <CacheCard label="EMBEDDINGS" data={cache.embeddings}/>
          </div>
        </div>
      )}

      {/* Node grid */}
      <div style={{ background:"#0f0f1a",border:"1px solid #1a1a2e",borderRadius:12,padding:"16px 18px" }}>
        <div style={{ fontSize:10,letterSpacing:1.5,color:"#444",fontFamily:"'DM Mono',monospace",marginBottom:14 }}>
          ALL NODE TYPES
        </div>
        {nodeRows.length===0 ? (
          <div style={{ fontSize:13,color:"#444",fontFamily:"'DM Sans',sans-serif",lineHeight:1.8 }}>
            No nodes found. Run:&nbsp;
            <code style={{ fontFamily:"'DM Mono',monospace",color:"#7dd3fc",background:"#0a0f1a",padding:"1px 7px",borderRadius:4 }}>
              python scripts/ingest_pipeline.py
            </code>
          </div>
        ) : (
          <div style={{ display:"grid",gridTemplateColumns:"repeat(auto-fill,minmax(150px,1fr))",gap:8 }}>
            {nodeRows.map(r => (
              <div key={r.label} style={{
                padding:"8px 12px",borderRadius:8,
                background:"#0a0a12",border:`1px solid ${TYPE_HEX[r.label]||"#333"}33`,
                display:"flex",alignItems:"center",justifyContent:"space-between",
              }}>
                <div style={{ display:"flex",alignItems:"center",gap:7 }}>
                  <div style={{ width:7,height:7,borderRadius:"50%",background:TYPE_HEX[r.label]||"#555" }}/>
                  <span style={{ fontSize:12,color:"#c8cde8",fontFamily:"'DM Sans',sans-serif" }}>{r.label}</span>
                </div>
                <span style={{ fontSize:12,fontWeight:600,color:TYPE_HEX[r.label]||"#555",fontFamily:"'DM Mono',monospace" }}>{r.count}</span>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}