import { useState } from "react";

function Step({ num, title, code, note, done, onToggle }) {
  const [open, setOpen] = useState(false);
  return (
    <div style={{
      border: `1px solid ${done ? "#1a3a2a" : "#1e1e2e"}`,
      borderRadius: 10, marginBottom: 10, overflow: "hidden",
      transition: "border-color 0.2s",
    }}>
      <div
        onClick={() => setOpen(o => !o)}
        style={{
          display: "flex", alignItems: "center", gap: 12,
          padding: "12px 16px", cursor: "pointer",
          background: done ? "#0a1a0a" : "#111318",
        }}
      >
        <div style={{
          width: 24, height: 24, borderRadius: "50%", flexShrink: 0,
          display: "flex", alignItems: "center", justifyContent: "center",
          background: done ? "#1a3a2a" : "#1e1e2e",
          border: `1px solid ${done ? "#22c55e" : "#2a2a3a"}`,
          fontSize: 11, fontFamily: "'DM Mono', monospace",
          color: done ? "#4ade80" : "#555",
        }}>
          {done ? "✓" : num}
        </div>
        <span style={{ flex: 1, fontSize: 13, color: done ? "#4ade80" : "#c8c8e0", fontFamily: "'DM Sans', sans-serif", fontWeight: 500 }}>
          {title}
        </span>
        <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
          <button
            onClick={e => { e.stopPropagation(); onToggle(); }}
            style={{
              padding: "2px 10px", borderRadius: 12,
              background: done ? "#1a3a2a" : "transparent",
              border: `1px solid ${done ? "#22c55e" : "#2a2a3a"}`,
              color: done ? "#4ade80" : "#555",
              fontSize: 10, cursor: "pointer",
              fontFamily: "'DM Mono', monospace",
            }}
          >
            {done ? "done" : "mark done"}
          </button>
          <span style={{ color: "#444", fontSize: 12, transition: "transform 0.15s", transform: open ? "rotate(180deg)" : "none" }}>▾</span>
        </div>
      </div>
      {open && (
        <div style={{ padding: "12px 16px", borderTop: "1px solid #1e1e2e", background: "#0d0d12" }}>
          {code && (
            <pre style={{
              margin: 0, padding: "10px 14px",
              background: "#080a0f", border: "1px solid #1e1e2e",
              borderRadius: 8, fontSize: 12, color: "#7dd3fc",
              fontFamily: "'DM Mono', monospace", overflowX: "auto",
              lineHeight: 1.7, whiteSpace: "pre-wrap", marginBottom: note ? 10 : 0,
            }}>
              {code}
            </pre>
          )}
          {note && (
            <div style={{ fontSize: 12, color: "#8888aa", lineHeight: 1.7, fontFamily: "'DM Sans', sans-serif" }}>
              {note}
            </div>
          )}
        </div>
      )}
    </div>
  );
}

const SLACK_BOT_CODE = `# slack_bot.py — place in your project root
import os
from slack_bolt import App
from slack_bolt.adapter.socket_mode import SocketModeHandler
import requests

app = App(token=os.environ["SLACK_BOT_TOKEN"])

@app.command("/kg")
def handle_kg_command(ack, respond, command):
    ack()
    question = command.get("text", "").strip()
    if not question:
        respond("Usage: /kg <your question>")
        return

    respond({"text": "⬡ Searching the knowledge graph…", "response_type": "ephemeral"})

    try:
        res = requests.post(
            "http://localhost:8000/query",
            json={"question": question},
            timeout=60,
        ).json()

        path  = res.get("retrieval_path", "none")
        icon  = "📊" if path == "graph" else "🔍"
        answer = res.get("answer", "No answer found.")

        blocks = [
            {"type": "section", "text": {"type": "mrkdwn", "text": f"*{question}*"}},
            {"type": "section", "text": {"type": "mrkdwn", "text": answer}},
            {"type": "context", "elements": [
                {"type": "mrkdwn", "text": f"{icon} {path} traversal"}
            ]},
        ]
        respond({"blocks": blocks, "response_type": "in_channel"})
    except Exception as e:
        respond(f"Error: {e}")

if __name__ == "__main__":
    SocketModeHandler(app, os.environ["SLACK_APP_TOKEN"]).start()`;

const REQUIREMENTS = `# Add to requirements.txt:
slack-bolt==1.18.1
requests==2.32.3`;

const RUN_CMD = `# Install and run:
pip install slack-bolt
python slack_bot.py`;

const steps = [
  {
    title: "Create a Slack app at api.slack.com/apps",
    code: null,
    note: "Go to api.slack.com/apps → Create New App → From scratch → Name it 'KG Bot' → Select your workspace.",
  },
  {
    title: "Enable Socket Mode and add Bot Token Scopes",
    code: null,
    note: "Settings → Socket Mode → Enable. Then OAuth & Permissions → Bot Token Scopes → add: commands, chat:write, chat:write.public",
  },
  {
    title: "Create the /kg slash command",
    code: null,
    note: "Slash Commands → Create New Command → Command: /kg → Short description: Query the knowledge graph → Save.",
  },
  {
    title: "Get your tokens",
    code: `export SLACK_BOT_TOKEN="xoxb-your-bot-token"
export SLACK_APP_TOKEN="xapp-your-app-token"`,
    note: "Bot token: OAuth & Permissions → Bot User OAuth Token. App token: Basic Information → App-Level Tokens → Generate (connections:write scope).",
  },
  {
    title: "Install the bot code",
    code: SLACK_BOT_CODE,
    note: "Save this as slack_bot.py in your kg_optimized project root.",
  },
  {
    title: "Add dependency and run",
    code: `${REQUIREMENTS}\n\n${RUN_CMD}`,
    note: "Make sure your FastAPI server is running on port 8000 before starting the bot.",
  },
  {
    title: "Install app to workspace and test",
    code: null,
    note: "Slack sidebar → Apps → Manage → Install to Workspace. Then in any channel type: /kg Who are the people in the knowledge graph?",
  },
];

export default function SlackBot() {
  const [done, setDone] = useState(new Set());

  function toggle(i) {
    setDone(prev => {
      const next = new Set(prev);
      next.has(i) ? next.delete(i) : next.add(i);
      return next;
    });
  }

  const progress = (done.size / steps.length) * 100;

  return (
    <div style={{ padding: 24, overflowY: "auto", height: "100%" }}>
      {/* Header */}
      <div style={{ marginBottom: 24 }}>
        <div style={{ fontSize: 11, letterSpacing: 2, color: "#555", fontFamily: "'DM Mono', monospace", marginBottom: 4 }}>
          INTEGRATION
        </div>
        <div style={{ fontSize: 20, fontWeight: 500, color: "#e8e8f0", fontFamily: "'DM Sans', sans-serif", marginBottom: 8 }}>
          Slack Bot Setup
        </div>
        <div style={{ fontSize: 13, color: "#666", fontFamily: "'DM Sans', sans-serif", lineHeight: 1.6 }}>
          Add a <code style={{ fontFamily: "'DM Mono', monospace", color: "#7dd3fc", background: "#0f1e2a", padding: "1px 6px", borderRadius: 4 }}>/kg</code> slash
          command to Slack. Employees ask questions directly in any channel — answers come from your knowledge graph.
        </div>
      </div>

      {/* Progress */}
      <div style={{
        background: "#111318", border: "1px solid #1e1e2e",
        borderRadius: 10, padding: "12px 16px", marginBottom: 20,
        display: "flex", alignItems: "center", gap: 12,
      }}>
        <div style={{ flex: 1, height: 4, background: "#1e1e2e", borderRadius: 2, overflow: "hidden" }}>
          <div style={{
            width: `${progress}%`, height: "100%", background: "#22c55e",
            borderRadius: 2, transition: "width 0.3s",
          }} />
        </div>
        <span style={{ fontSize: 11, color: "#555", fontFamily: "'DM Mono', monospace", flexShrink: 0 }}>
          {done.size}/{steps.length} steps
        </span>
      </div>

      {/* Steps */}
      {steps.map((step, i) => (
        <Step
          key={i}
          num={i + 1}
          title={step.title}
          code={step.code}
          note={step.note}
          done={done.has(i)}
          onToggle={() => toggle(i)}
        />
      ))}

      {/* Preview */}
      <div style={{
        marginTop: 20, background: "#111318", border: "1px solid #1e1e2e",
        borderRadius: 12, padding: 16,
      }}>
        <div style={{ fontSize: 11, letterSpacing: 1.5, color: "#555", fontFamily: "'DM Mono', monospace", marginBottom: 12 }}>
          WHAT IT LOOKS LIKE IN SLACK
        </div>
        {/* Mock Slack message */}
        <div style={{
          background: "#1a1a24", borderRadius: 8, padding: "12px 14px",
          border: "1px solid #2a2a3a",
        }}>
          <div style={{ display: "flex", gap: 10, marginBottom: 12 }}>
            <div style={{
              width: 32, height: 32, borderRadius: 8,
              background: "#1a2f4a", border: "1px solid #2a3f5a",
              display: "flex", alignItems: "center", justifyContent: "center",
              fontSize: 14, flexShrink: 0,
            }}>👤</div>
            <div>
              <span style={{ fontSize: 13, fontWeight: 500, color: "#e8e8f0", fontFamily: "'DM Sans', sans-serif" }}>Muneesh</span>
              <span style={{ fontSize: 11, color: "#555", marginLeft: 8, fontFamily: "'DM Mono', monospace" }}>10:42 AM</span>
              <div style={{ fontSize: 13, color: "#c8c8e0", marginTop: 2, fontFamily: "'DM Sans', sans-serif" }}>
                <span style={{ color: "#7dd3fc" }}>/kg</span> Who works in the Platform Team?
              </div>
            </div>
          </div>
          <div style={{ display: "flex", gap: 10 }}>
            <div style={{
              width: 32, height: 32, borderRadius: 8,
              background: "#0a1f0a", border: "1px solid #1a3a1a",
              display: "flex", alignItems: "center", justifyContent: "center",
              fontSize: 14, flexShrink: 0,
            }}>⬡</div>
            <div>
              <span style={{ fontSize: 13, fontWeight: 500, color: "#4ade80", fontFamily: "'DM Sans', sans-serif" }}>KG Bot</span>
              <span style={{ fontSize: 11, color: "#555", marginLeft: 8, fontFamily: "'DM Mono', monospace" }}>APP · 10:42 AM</span>
              <div style={{ fontSize: 13, color: "#c8c8e0", marginTop: 2, fontFamily: "'DM Sans', sans-serif", lineHeight: 1.6 }}>
                *Who works in the Platform Team?*
              </div>
              <div style={{
                marginTop: 6, padding: "8px 10px", borderLeft: "3px solid #22c55e",
                background: "#0a1a0a", borderRadius: "0 6px 6px 0",
                fontSize: 13, color: "#c8c8e0", fontFamily: "'DM Sans', sans-serif", lineHeight: 1.6,
              }}>
                Based on the knowledge graph, the Platform Team includes Alice Johnson (Tech Lead), Bob Chen (Engineer), and Carol Wu (SRE).
              </div>
              <div style={{ fontSize: 11, color: "#4ade80", marginTop: 6, fontFamily: "'DM Mono', monospace" }}>
                📊 graph traversal
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
