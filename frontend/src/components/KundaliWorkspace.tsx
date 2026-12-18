import { FormEvent, Fragment, ReactNode, useState } from "react";
import {
  ArrowLeft,
  CheckCircle2,
  Clock,
  RefreshCw,
  Send,
  Sparkles,
} from "lucide-react";

import {
  confirmKundaliSession,
  refreshKundaliSession,
  sendKundaliChat,
  shiftKundaliTime,
} from "../api/client";
import type { KundaliSession } from "../types";
import { ChartStyle, KundaliChartSvg } from "./KundaliChartSvg";

interface KundaliWorkspaceProps {
  session: KundaliSession;
  onSessionUpdate: (updated: KundaliSession) => void;
  onBack: () => void;
}

function renderInlineBold(text: string): ReactNode {
  const parts = text.split(/\*\*(.+?)\*\*/g);
  return parts.map((part, idx) =>
    idx % 2 === 1 ? <strong key={idx}>{part}</strong> : <Fragment key={idx}>{part}</Fragment>,
  );
}

function FormattedMessage({ content }: { content: string }) {
  const lines = content.split("\n");
  const blocks: ReactNode[] = [];
  let bullets: string[] = [];

  const flushBullets = (keyPrefix: string) => {
    if (bullets.length === 0) return;
    blocks.push(
      <ul key={`${keyPrefix}-ul`} className="chat-bullet-list">
        {bullets.map((item, idx) => (
          <li key={idx}>{renderInlineBold(item)}</li>
        ))}
      </ul>,
    );
    bullets = [];
  };

  lines.forEach((rawLine, idx) => {
    const trimmed = rawLine.trim();
    if (!trimmed) {
      flushBullets(`empty-${idx}`);
      return;
    }

    const bulletMatch = trimmed.match(/^(?:•|-|\*)\s+(.*)$/);
    if (bulletMatch) {
      bullets.push(bulletMatch[1]);
      return;
    }

    flushBullets(`line-${idx}`);
    const headingMatch = trimmed.match(/^#{1,4}\s+(.*)$/);
    if (headingMatch) {
      blocks.push(
        <p key={`h-${idx}`} className="chat-heading">
          {renderInlineBold(headingMatch[1])}
        </p>,
      );
      return;
    }

    blocks.push(
      <p key={`p-${idx}`} className="chat-paragraph">
        {renderInlineBold(trimmed)}
      </p>,
    );
  });

  flushBullets("end");
  return <div className="chat-bubble-text">{blocks}</div>;
}

export function KundaliWorkspace({
  session,
  onSessionUpdate,
  onBack,
}: KundaliWorkspaceProps) {
  const [chartStyle, setChartStyle] = useState<ChartStyle>("north");
  const [division, setDivision] = useState<"D1" | "D9">("D1");
  const [detailTab, setDetailTab] = useState<"planets" | "dasha">("planets");
  const [chatInput, setChatInput] = useState("");
  const [sending, setSending] = useState(false);
  const [confirming, setConfirming] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const houses = division === "D1" ? session.chart.houses : session.chart.navamsa_houses;
  const chartTitle = division === "D1" ? "D1 Rashi" : "D9 Navamsa";

  async function submitChat(messageText: string) {
    const trimmed = messageText.trim();
    if (!trimmed || sending) return;
    setError(null);
    setSending(true);
    try {
      const updated = await sendKundaliChat(session.id, trimmed);
      onSessionUpdate(updated);
      setChatInput("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to send message.");
    } finally {
      setSending(false);
    }
  }

  async function handleFormSubmit(event: FormEvent) {
    event.preventDefault();
    await submitChat(chatInput);
  }

  async function handleQuickShift(minutes: number) {
    if (sending) return;
    setError(null);
    setSending(true);
    try {
      const updated = await shiftKundaliTime(session.id, minutes);
      onSessionUpdate(updated);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to shift birth time.");
    } finally {
      setSending(false);
    }
  }

  async function handleConfirm() {
    if (confirming) return;
    setError(null);
    setConfirming(true);
    try {
      const updated = await confirmKundaliSession(session.id);
      onSessionUpdate(updated);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to confirm Kundali.");
    } finally {
      setConfirming(false);
    }
  }

  async function handleRefresh() {
    if (sending) return;
    setError(null);
    setSending(true);
    try {
      const updated = await refreshKundaliSession(session.id);
      onSessionUpdate(updated);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to refresh summary.");
    } finally {
      setSending(false);
    }
  }

  const latestAssistantMsg = [...session.messages]
    .reverse()
    .find((m) => m.role === "assistant");
  const quickReplies = latestAssistantMsg?.follow_up_questions ?? [];

  return (
    <div className="workspace-container">
      <div className="workspace-bar">
        <div className="workspace-bar-left">
          <button type="button" className="ghost-btn" onClick={onBack}>
            <ArrowLeft size={15} />
            Profiles
          </button>
          <div>
            <h2 className="workspace-title">{session.profile_name}</h2>
            <p className="workspace-subtitle">
              {session.current_birth_date} · {session.current_birth_time.slice(0, 5)} ·{" "}
              {session.chart.place_name} · Iteration #{session.iteration}
              {session.total_shift_minutes !== 0 && (
                <span className="shift-pill">
                  {session.total_shift_minutes > 0 ? "+" : ""}
                  {session.total_shift_minutes} min
                </span>
              )}
            </p>
          </div>
        </div>

        <div className="workspace-bar-actions">
          <span
            className={`status-pill ${
              session.status === "confirmed" ? "status-confirmed" : "status-rectifying"
            }`}
          >
            {session.status === "confirmed" ? "Confirmed" : "Rectifying"}
          </span>
          <button
            type="button"
            className="ghost-btn"
            disabled={sending}
            onClick={handleRefresh}
            title="Recompute chart summary"
          >
            <RefreshCw size={14} /> Refresh
          </button>
          <button
            type="button"
            className="ghost-btn"
            disabled={sending}
            onClick={() => handleQuickShift(-15)}
            title="Test 15 minutes earlier"
          >
            <Clock size={14} /> -15m
          </button>
          <button
            type="button"
            className="ghost-btn"
            disabled={sending}
            onClick={() => handleQuickShift(15)}
            title="Test 15 minutes later"
          >
            <Clock size={14} /> +15m
          </button>
          <button
            type="button"
            className="primary-btn"
            disabled={confirming || session.status === "confirmed"}
            onClick={handleConfirm}
          >
            <CheckCircle2 size={15} />
            {session.status === "confirmed"
              ? "Chart Confirmed"
              : confirming
                ? "Saving..."
                : "Confirm & Save Time"}
          </button>
        </div>
      </div>

      {error && <div className="error-banner">{error}</div>}

      <div className="workspace-grid">
        <section className="panel chart-panel">
          <div className="chart-controls">
            <div className="segmented">
              <button
                type="button"
                className={chartStyle === "north" ? "active" : ""}
                onClick={() => setChartStyle("north")}
              >
                North Indian
              </button>
              <button
                type="button"
                className={chartStyle === "south" ? "active" : ""}
                onClick={() => setChartStyle("south")}
              >
                South Indian
              </button>
            </div>
            <div className="segmented">
              <button
                type="button"
                className={division === "D1" ? "active" : ""}
                onClick={() => setDivision("D1")}
              >
                D1 Rashi
              </button>
              <button
                type="button"
                className={division === "D9" ? "active" : ""}
                onClick={() => setDivision("D9")}
              >
                D9 Navamsa
              </button>
            </div>
          </div>

          <div className="chart-svg-wrap">
            <KundaliChartSvg houses={houses} style={chartStyle} title={chartTitle} />
          </div>

          <div className="chart-meta-row">
            <span>
              <strong>Lagna:</strong> {session.chart.lagna.rashi_name} (
              {session.chart.lagna.degree_formatted})
            </span>
            <span>
              <strong>D9 Lagna:</strong> {session.chart.lagna.navamsa_rashi_name}
            </span>
            <span>
              <strong>Ayanamsa:</strong> {session.chart.ayanamsa}
            </span>
          </div>

          <div className="segmented" style={{ marginTop: 14 }}>
            <button
              type="button"
              className={detailTab === "planets" ? "active" : ""}
              onClick={() => setDetailTab("planets")}
            >
              Planets (9 Grahas)
            </button>
            <button
              type="button"
              className={detailTab === "dasha" ? "active" : ""}
              onClick={() => setDetailTab("dasha")}
            >
              Vimshottari Dasha
            </button>
          </div>

          {detailTab === "planets" ? (
            <div className="table-wrap">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Planet</th>
                    <th>Sign (Deg)</th>
                    <th>H</th>
                    <th>Nakshatra</th>
                    <th>D9</th>
                  </tr>
                </thead>
                <tbody>
                  {[session.chart.lagna, ...session.chart.planets].map((p) => (
                    <tr key={p.name}>
                      <td>
                        {p.name}
                        {p.retrograde ? " (R)" : ""}
                      </td>
                      <td>
                        {p.rashi_name.split(" ")[0]} {p.degree_formatted}
                      </td>
                      <td>{p.house}</td>
                      <td>
                        {p.nakshatra} ({p.pada})
                      </td>
                      <td>{p.navamsa_rashi_name.split(" ")[0]}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <div className="dasha-list">
              {session.chart.mahadashas.map((m) => (
                <div
                  key={`${m.lord}-${m.start_date}`}
                  className={`dasha-item ${m.is_current ? "dasha-current" : ""}`}
                >
                  <div className="dasha-item-head">
                    <strong>
                      {m.lord} Mahadasha {m.is_current ? "• Active" : ""}
                    </strong>
                    <span>
                      {m.start_date} → {m.end_date}
                    </span>
                  </div>
                  {m.is_current && m.antardashas.length > 0 && (
                    <div className="antardasha-chips">
                      {m.antardashas.map((a) => (
                        <span
                          key={`${a.lord}-${a.start_date}`}
                          className={`antar-chip ${a.is_current ? "antar-active" : ""}`}
                        >
                          {a.lord} ({a.start_date.slice(0, 7)})
                        </span>
                      ))}
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}
        </section>

        <div className="right-column">
          <section className="panel summary-panel">
            <div className="panel-header">
              <div>
                <h2>Kundali Summary</h2>
                <p>{session.summary.headline}</p>
              </div>
              <span className="badge">
                <Sparkles size={11} />{" "}
                {session.summary.generated_by === "gemini" ? "Gemini AI" : "Built-in Engine"}
              </span>
            </div>

            <p className="summary-core">{session.summary.core_personality}</p>

            <div className="summary-columns">
              <div>
                <h4>Key Themes</h4>
                <ul>
                  {session.summary.strengths_and_themes.map((item, idx) => (
                    <li key={idx}>{item}</li>
                  ))}
                </ul>
              </div>
              <div>
                <h4>Testable Past Events (Verify These)</h4>
                <ul>
                  {session.summary.testable_past_events.map((item, idx) => (
                    <li key={idx}>{item}</li>
                  ))}
                </ul>
              </div>
            </div>

            <p className="rect-note">{session.summary.rectification_note}</p>
          </section>

          <section className="panel chat-panel">
            <div className="panel-header">
              <h2>Rectification Chat</h2>
              <p>Tell AI what matched or didn&apos;t match to refine your Kundali</p>
            </div>

            <div className="chat-thread">
              {session.messages.map((msg) => (
                <div key={msg.id} className={`chat-bubble chat-${msg.role}`}>
                  <div className="chat-bubble-meta">
                    <span>{msg.role === "assistant" ? "AstroLogy AI" : "You"}</span>
                    <span>
                      Chart #{msg.chart_iteration}
                      {msg.time_shift_minutes !== 0
                        ? ` (${msg.time_shift_minutes > 0 ? "+" : ""}${msg.time_shift_minutes}m)`
                        : ""}
                    </span>
                  </div>
                  <FormattedMessage content={msg.content} />
                </div>
              ))}
            </div>

            <div className="topic-ask-bar">
              <span className="muted-text">Ask about current chart:</span>
              <button
                type="button"
                className="topic-chip"
                disabled={sending}
                onClick={() => submitChat("What does my current Kundali say about my profession?")}
              >
                Profession
              </button>
              <button
                type="button"
                className="topic-chip"
                disabled={sending}
                onClick={() => submitChat("What does my current Kundali say about marriage — love or arranged, and which years?")}
              >
                Marriage (Love/Arranged & Years)
              </button>
              <button
                type="button"
                className="topic-chip"
                disabled={sending}
                onClick={() => submitChat("Which education stream fits my current Kundali?")}
              >
                Education Stream
              </button>
            </div>

            {quickReplies.length > 0 && (
              <div className="quick-replies">
                {quickReplies.map((q, idx) => (
                  <button
                    key={idx}
                    type="button"
                    className="quick-reply-chip"
                    disabled={sending}
                    onClick={() => submitChat(q)}
                  >
                    {q}
                  </button>
                ))}
              </div>
            )}

            <form className="chat-input-row" onSubmit={handleFormSubmit}>
              <input
                type="text"
                value={chatInput}
                onChange={(e) => setChatInput(e.target.value)}
                placeholder="Ask about profession, marriage, a year (e.g. 2027), or say 'not right'..."
                disabled={sending}
              />
              <button
                type="submit"
                className="primary-btn"
                disabled={sending || !chatInput.trim()}
              >
                <Send size={15} />
                {sending ? "Updating..." : "Send"}
              </button>
            </form>
          </section>
        </div>
      </div>
    </div>
  );
}
