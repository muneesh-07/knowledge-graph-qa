import { useState, useEffect, useRef, useCallback } from "react";
import { api } from "../api";

const COLORS = {
  Person:       { node:"#1e3a5f", stroke:"#3b82f6", text:"#93c5fd" },
  Organization: { node:"#2a1a00", stroke:"#f59e0b", text:"#fcd34d" },
  Team:         { node:"#052e16", stroke:"#22c55e", text:"#86efac" },
  Project:      { node:"#1e1b4b", stroke:"#818cf8", text:"#c7d2fe" },
  Service:      { node:"#2d0a0a", stroke:"#ef4444", text:"#fca5a5" },
  Technology:   { node:"#042a2a", stroke:"#06b6d4", text:"#67e8f9" },
  Document:     { node:"#2a1030", stroke:"#e879f9", text:"#f0abfc" },
  default:      { node:"#1a1a1a", stroke:"#52525b", text:"#a1a1aa" },
};
const R = 18;
const C = (t) => COLORS[t] || COLORS.default;

function runForce(nodesIn, linksIn, W, H, iters=120) {
  const nodes = nodesIn.map((n,i) => {
    const angle = (i / nodesIn.length) * Math.PI * 2;
    return { ...n, x: W/2 + Math.cos(angle)*Math.min(W,H)*0.35, y: H/2 + Math.sin(angle)*Math.min(W,H)*0.35, vx:0, vy:0 };
  });
  const idMap = Object.fromEntries(nodes.map(n => [n.id ?? n.name, n]));
  const edges = linksIn.map(l => ({
    s: idMap[l.source], t: idMap[l.target], type: l.reltype || l.type || ""
  })).filter(e => e.s && e.t);

  for (let iter = 0; iter < iters; iter++) {
    // repulsion
    for (let i = 0; i < nodes.length; i++)
      for (let j = i+1; j < nodes.length; j++) {
        const dx = nodes[i].x - nodes[j].x, dy = nodes[i].y - nodes[j].y;
        const d = Math.sqrt(dx*dx+dy*dy) || 1;
        const f = 2200 / (d*d);
        nodes[i].vx += dx/d*f; nodes[i].vy += dy/d*f;
        nodes[j].vx -= dx/d*f; nodes[j].vy -= dy/d*f;
      }
    // attraction
    edges.forEach(({s,t}) => {
      const dx = t.x-s.x, dy = t.y-s.y;
      const d = Math.sqrt(dx*dx+dy*dy) || 1;
      const f = (d-100)*0.04;
      s.vx+=dx/d*f; s.vy+=dy/d*f;
      t.vx-=dx/d*f; t.vy-=dy/d*f;
    });
    // center gravity
    nodes.forEach(n => { n.vx += (W/2-n.x)*0.008; n.vy += (H/2-n.y)*0.008; });
    // integrate + dampen
    nodes.forEach(n => {
      n.vx *= 0.8; n.vy *= 0.8;
      n.x = Math.max(R+10, Math.min(W-R-10, n.x+n.vx));
      n.y = Math.max(R+10, Math.min(H-R-10, n.y+n.vy));
    });
  }
  return { nodes, edges };
}

export default function GraphExplorer() {
  const [data,     setData]     = useState({ nodes:[], edges:[] });
  const [rawData,  setRawData]  = useState({ nodes:[], links:[] });
  const [selected, setSelected] = useState(null);
  const [filter,   setFilter]   = useState(new Set(Object.keys(COLORS)));
  const [search,   setSearch]   = useState("");
  const [loading,  setLoading]  = useState(true);
  const [error,    setError]    = useState(null);
  const [pan,      setPan]      = useState({ x:0, y:0, scale:1 });
  const svgRef    = useRef(null);
  const panRef    = useRef(null);
  const dragNode  = useRef(null);

  // Load data
  useEffect(() => {
    setLoading(true); setError(null);
    api.graphData(100)
      .then(d => { setRawData(d); })
      .catch(e => setError(e.message))
      .finally(() => setLoading(false));
  }, []);

  // Layout when raw data or filter changes
  useEffect(() => {
    if (!rawData.nodes?.length) return;
    const W = svgRef.current?.clientWidth  || 700;
    const H = svgRef.current?.clientHeight || 500;
    const filtered = rawData.nodes.filter(n => filter.has(n.type));
    const filteredIds = new Set(filtered.map(n => n.id ?? n.name));
    const filteredLinks = (rawData.links || []).filter(l =>
      filteredIds.has(l.source) && filteredIds.has(l.target)
    );
    const result = runForce(filtered, filteredLinks, W, H);
    setData(result);
  }, [rawData, filter]);

  // Scroll to zoom
  const onWheel = useCallback((e) => {
    e.preventDefault();
    const delta = e.deltaY > 0 ? 0.9 : 1.1;
    setPan(p => ({ ...p, scale: Math.max(0.3, Math.min(3, p.scale * delta)) }));
  }, []);

  useEffect(() => {
    const el = svgRef.current;
    if (!el) return;
    el.addEventListener("wheel", onWheel, { passive:false });
    return () => el.removeEventListener("wheel", onWheel);
  }, [onWheel]);

  // Pan handlers
  const onSvgMouseDown = (e) => {
    if (e.target.tagName === "svg" || e.target.tagName === "rect") {
      panRef.current = { x: e.clientX - pan.x, y: e.clientY - pan.y };
    }
  };
  const onMouseMove = (e) => {
    if (dragNode.current) {
      const rect  = svgRef.current.getBoundingClientRect();
      const nx    = (e.clientX - rect.left - pan.x) / pan.scale;
      const ny    = (e.clientY - rect.top  - pan.y) / pan.scale;
      setData(d => ({
        ...d,
        nodes: d.nodes.map(n => n.id===dragNode.current || n.name===dragNode.current
          ? {...n, x:nx, y:ny} : n)
      }));
    } else if (panRef.current) {
      setPan(p => ({ ...p, x: e.clientX - panRef.current.x, y: e.clientY - panRef.current.y }));
    }
  };
  const onMouseUp = () => { panRef.current = null; dragNode.current = null; };

  const types  = [...new Set(rawData.nodes?.map(n => n.type) || [])].filter(Boolean);
  const counts = Object.fromEntries(types.map(t => [t, rawData.nodes.filter(n=>n.type===t).length]));

  return (
    <div style={{ display:"flex", height:"100%", userSelect:"none" }}>
      {/* Canvas */}
      <div style={{ flex:1, position:"relative", background:"#070710", overflow:"hidden" }}>
        {loading && (
          <div style={{ position:"absolute",inset:0,display:"flex",alignItems:"center",justifyContent:"center",flexDirection:"column",gap:12 }}>
            <div style={{ width:28,height:28,border:"2px solid #1e1e30",borderTopColor:"#4f6ef7",borderRadius:"50%",animation:"spin .8s linear infinite" }}/>
            <span style={{ fontSize:12,color:"#444",fontFamily:"'DM Mono',monospace" }}>Loading graph…</span>
          </div>
        )}
        {error && (
          <div style={{ position:"absolute",inset:0,display:"flex",alignItems:"center",justifyContent:"center",flexDirection:"column",gap:8 }}>
            <div style={{ fontSize:13,color:"#ef4444" }}>Failed to load graph data</div>
            <div style={{ fontSize:11,color:"#555",fontFamily:"'DM Mono',monospace" }}>{error}</div>
            <button onClick={() => { setLoading(true); api.graphData(100).then(d=>{setRawData(d);setError(null)}).catch(e=>setError(e.message)).finally(()=>setLoading(false)); }}
              style={{ marginTop:8, padding:"6px 14px", borderRadius:8, background:"transparent", border:"1px solid #2a2a3a", color:"#888", fontSize:12, cursor:"pointer" }}>
              ↻ retry
            </button>
          </div>
        )}
        {!loading && !error && rawData.nodes?.length === 0 && (
          <div style={{ position:"absolute",inset:0,display:"flex",alignItems:"center",justifyContent:"center",flexDirection:"column",gap:8 }}>
            <div style={{ fontSize:13,color:"#555" }}>No graph data found</div>
            <div style={{ fontSize:11,color:"#444",fontFamily:"'DM Mono',monospace" }}>Run the ingestion pipeline first</div>
          </div>
        )}

        <svg ref={svgRef} style={{ width:"100%",height:"100%",cursor:"grab" }}
          onMouseDown={onSvgMouseDown} onMouseMove={onMouseMove}
          onMouseUp={onMouseUp} onMouseLeave={onMouseUp}>
          <rect width="100%" height="100%" fill="transparent"/>
          <g transform={`translate(${pan.x},${pan.y}) scale(${pan.scale})`}>
            {/* Arrow defs */}
            <defs>
              {Object.entries(COLORS).map(([t,c]) => (
                <marker key={t} id={`arr-${t}`} viewBox="0 0 10 10" refX="26" refY="5"
                  markerWidth="5" markerHeight="5" orient="auto-start-reverse">
                  <path d="M 0 0 L 10 5 L 0 10 z" fill={c.stroke} opacity="0.5"/>
                </marker>
              ))}
            </defs>

            {/* Edges */}
            {data.edges?.map((e, i) => {
              const tc = C(e.t?.type);
              return (
                <g key={i}>
                  <line x1={e.s?.x} y1={e.s?.y} x2={e.t?.x} y2={e.t?.y}
                    stroke={tc.stroke} strokeWidth={0.8} opacity={0.3}
                    markerEnd={`url(#arr-${e.t?.type||"default"})`}/>
                  {e.type && (
                    <text x={(e.s?.x+e.t?.x)/2} y={(e.s?.y+e.t?.y)/2}
                      fontSize={8} fill="#333" textAnchor="middle"
                      style={{ fontFamily:"'DM Mono',monospace" }}>
                      {e.type}
                    </text>
                  )}
                </g>
              );
            })}

            {/* Nodes */}
            {data.nodes?.filter(n => {
              if (!filter.has(n.type)) return false;
              if (search && !n.name?.toLowerCase().includes(search.toLowerCase())) return false;
              return true;
            }).map(n => {
              const c    = C(n.type);
              const sel  = selected?.name === n.name;
              const dim  = search && !n.name?.toLowerCase().includes(search.toLowerCase());
              return (
                <g key={n.id??n.name} style={{ cursor:"pointer" }}
                  onMouseDown={e => { e.stopPropagation(); dragNode.current = n.id??n.name; }}
                  onClick={e => { e.stopPropagation(); setSelected(sel ? null : n); }}>
                  {sel && <circle cx={n.x} cy={n.y} r={R+6} fill={c.stroke} opacity={0.15}/>}
                  <circle cx={n.x} cy={n.y} r={R}
                    fill={c.node} stroke={c.stroke}
                    strokeWidth={sel ? 2 : 0.8} opacity={dim ? 0.2 : 1}/>
                  <text x={n.x} y={n.y+1} textAnchor="middle" dominantBaseline="middle"
                    fontSize={9} fill={c.text} opacity={dim ? 0.2 : 1}
                    style={{ fontFamily:"'DM Sans',sans-serif", pointerEvents:"none" }}>
                    {(n.name?.length > 11 ? n.name.slice(0,10)+"…" : n.name)}
                  </text>
                </g>
              );
            })}
          </g>
        </svg>

        <div style={{ position:"absolute", bottom:10, left:12, fontSize:10, color:"#333", fontFamily:"'DM Mono',monospace" }}>
          scroll = zoom · drag node = move · drag bg = pan
        </div>
      </div>

      {/* Sidebar */}
      <div style={{
        width:210, flexShrink:0, background:"#0a0a14",
        borderLeft:"1px solid #13131e", display:"flex", flexDirection:"column",
      }}>
        {/* Search */}
        <div style={{ padding:12, borderBottom:"1px solid #13131e" }}>
          <input value={search} onChange={e => setSearch(e.target.value)}
            placeholder="Search nodes…"
            style={{
              width:"100%", padding:"6px 10px", borderRadius:8,
              background:"#0f0f1a", border:"1px solid #1e1e2e",
              color:"#dde1f5", fontSize:12, outline:"none",
              fontFamily:"'DM Sans',sans-serif",
            }}/>
        </div>

        {/* Filters */}
        <div style={{ padding:"10px 12px", borderBottom:"1px solid #13131e" }}>
          <div style={{ fontSize:9, letterSpacing:2, color:"#333", fontFamily:"'DM Mono',monospace", marginBottom:8 }}>NODE TYPES</div>
          {types.map(t => {
            const c  = C(t);
            const on = filter.has(t);
            return (
              <button key={t} onClick={() => setFilter(p => { const n=new Set(p); n.has(t)?n.delete(t):n.add(t); return n; })}
                style={{
                  width:"100%", display:"flex", alignItems:"center", justifyContent:"space-between",
                  padding:"4px 8px", borderRadius:6, border:"none", cursor:"pointer",
                  background: on ? c.node+"88" : "transparent",
                  marginBottom:2, transition:"all .15s",
                }}>
                <div style={{ display:"flex", alignItems:"center", gap:6 }}>
                  <div style={{ width:7,height:7,borderRadius:"50%",background:on?c.stroke:"#333" }}/>
                  <span style={{ fontSize:11, color:on?c.text:"#444", fontFamily:"'DM Sans',sans-serif" }}>{t}</span>
                </div>
                <span style={{ fontSize:10, color:"#444", fontFamily:"'DM Mono',monospace" }}>{counts[t]||0}</span>
              </button>
            );
          })}
        </div>

        {/* Selected node detail */}
        <div style={{ flex:1, padding:12, overflow:"auto" }}>
          {selected ? (
            <>
              <div style={{ fontSize:9, letterSpacing:2, color:"#333", fontFamily:"'DM Mono',monospace", marginBottom:8 }}>SELECTED</div>
              <div style={{ fontSize:14, fontWeight:600, color:"#dde1f5", marginBottom:6, wordBreak:"break-word" }}>{selected.name}</div>
              <div style={{
                display:"inline-block", padding:"2px 9px", borderRadius:12,
                background:C(selected.type).node, border:`1px solid ${C(selected.type).stroke}44`,
                color:C(selected.type).text, fontSize:10, fontFamily:"'DM Mono',monospace",
              }}>{selected.type}</div>
              <div style={{ marginTop:12, fontSize:11, color:"#444", fontFamily:"'DM Mono',monospace" }}>
                Connections: {data.edges?.filter(e => e.s?.name===selected.name||e.t?.name===selected.name).length || 0}
              </div>
            </>
          ) : (
            <div style={{ fontSize:11, color:"#333", fontFamily:"'DM Sans',sans-serif", lineHeight:1.6 }}>
              Click any node to see details
            </div>
          )}
          <div style={{ marginTop:16 }}>
            <div style={{ fontSize:9, letterSpacing:2, color:"#333", fontFamily:"'DM Mono',monospace", marginBottom:4 }}>GRAPH</div>
            <div style={{ fontSize:12, color:"#555", fontFamily:"'DM Mono',monospace" }}>{data.nodes?.length||0} nodes</div>
            <div style={{ fontSize:12, color:"#555", fontFamily:"'DM Mono',monospace" }}>{data.edges?.length||0} edges</div>
          </div>
        </div>
      </div>
    </div>
  );
}