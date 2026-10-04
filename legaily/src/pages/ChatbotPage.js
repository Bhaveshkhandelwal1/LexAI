// pages/ChatbotPage.js
import React, { useEffect, useState, useRef } from 'react';
import { Scale } from 'lucide-react';
import { API } from "../config/api";

const CHAT_API = `${API.chat}/`;

function parseInlineBold(text) {
  const parts = String(text).split(/(\*\*[^*]+\*\*)/g);
  return parts.map((part, i) => {
    const m = part.match(/^\*\*([^*]+)\*\*$/);
    if (m) return <strong key={i} style={{ color: 'var(--text-primary)' }}>{m[1]}</strong>;
    return <span key={i}>{part}</span>;
  });
}

function renderFormattedOutput(content, type = 'raw') {
  if (!content) return null;

  if (type === 'structured' && Array.isArray(content)) {
    return content.map((item, idx) => (
      <div key={`section-${idx}`} style={{ marginBottom: idx < content.length - 1 ? '20px' : '0' }}>
        <div style={{ fontWeight: 600, color: 'var(--accent-gold)', fontSize: '15px', marginBottom: '6px', borderBottom: '1px solid var(--border-subtle)', paddingBottom: '4px', fontFamily: 'var(--font-heading)' }}>
          {item.section}
        </div>
        <div style={{ marginBottom: '10px', lineHeight: '1.6', color: 'var(--text-primary)' }}>
          {parseInlineBold(item.description)}
        </div>
        <div style={{ display: 'flex', flexDirection: 'column', gap: '4px', fontSize: '14px', backgroundColor: 'var(--bg-primary)', padding: '12px', borderRadius: '10px', border: '1px solid var(--border-subtle)' }}>
          {item.punishment && item.punishment !== 'N/A' && (
            <div><span style={{ fontWeight: 600, color: 'var(--text-secondary)' }}>Punishment:</span> <span style={{ color: 'var(--text-primary)' }}>{item.punishment}</span></div>
          )}
          <div style={{ display: 'flex', gap: '15px' }}>
            {item.bailable && item.bailable !== 'N/A' && (
              <div><span style={{ fontWeight: 600, color: 'var(--text-secondary)' }}>Bailable:</span> <span style={{ color: 'var(--text-primary)' }}>{item.bailable}</span></div>
            )}
            {item.cognizable && item.cognizable !== 'N/A' && (
              <div><span style={{ fontWeight: 600, color: 'var(--text-secondary)' }}>Cognizable:</span> <span style={{ color: 'var(--text-primary)' }}>{item.cognizable}</span></div>
            )}
          </div>
        </div>
        {idx < content.length - 1 && (
          <div style={{ height: '1px', background: 'var(--border-subtle)', margin: '15px 0' }} />
        )}
      </div>
    ));
  }

  const sectionHeadingRe = /^\*\*(\d+\.\s*.+?)\*\*$|^(\d+\.\s*(?:Quick Summary|Applicable Law|Legal Explanation|Essential Ingredients|Punishment|Legal Classification|Illustrative Example|Legal Authorities))\s*$/i;
  const lines = String(content).split('\n');
  return lines.map((line, idx) => {
    const key = `chatfmt-${idx}`;
    const trimmed = line.trim();
    if (!trimmed) return <div key={key} style={{ height: '0.55em' }} aria-hidden="true" />;

    const headingMatch = trimmed.match(sectionHeadingRe);
    if (headingMatch) {
      const title = (headingMatch[1] || headingMatch[2] || trimmed).replace(/^\*\*|\*\*$/g, '');
      return (
        <div
          key={key}
          style={{
            fontWeight: 600,
            color: 'var(--accent-gold)',
            fontSize: '14px',
            margin: idx > 0 ? '14px 0 6px' : '0 0 6px',
            paddingBottom: '4px',
            borderBottom: '1px solid var(--border-subtle)',
            fontFamily: 'var(--font-heading)'
          }}
        >
          {title}
        </div>
      );
    }

    const isBullet = /^-\s+/.test(trimmed);
    return (
      <div
        key={key}
        style={{
          margin: '0 0 4px 0',
          paddingLeft: isBullet ? '12px' : 0,
          lineHeight: 1.6,
          color: 'var(--text-secondary)',
        }}
      >
        {parseInlineBold(line)}
      </div>
    );
  });
}

export default function ChatbotPage() {
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const bottomRef = useRef(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  const sendMessage = async () => {
    const text = input.trim();
    if (!text || loading) return;

    setInput('');
    setError(null);
    const userMsg = { role: 'user', content: text };
    setMessages((prev) => [...prev, userMsg]);
    setLoading(true);

    try {
      const history = messages.map((m) => ({ role: m.role, content: m.content }));
      const controller = new AbortController();
      const timeoutId = setTimeout(() => controller.abort(), 120000);
      const res = await fetch(CHAT_API, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        credentials: 'include',
        body: JSON.stringify({ message: text, history, mode: 'detailed' }),
        signal: controller.signal,
      });
      clearTimeout(timeoutId);
      const data = await res.json().catch(() => ({}));

      if (!res.ok) {
        throw new Error(data.message || `Request failed: ${res.status}`);
      }
      const reply = data.reply ?? 'No response.';
      const resType = data.type ?? 'raw';
      setMessages((prev) => [...prev, { role: 'assistant', content: reply, type: resType }]);
    } catch (err) {
      setError(err.message || 'Something went wrong.');
      setMessages((prev) => [...prev, { role: 'assistant', content: `Error: ${err.message}`, type: 'raw' }]);
    } finally {
      setLoading(false);
    }
  };

  const suggestedQuestions = [
    "What is Section 302 IPC?",
    "Explain bail conditions in India",
    "What are fundamental rights?",
    "How to file an FIR?",
  ];

  return (
    <div style={{
      minHeight: 'calc(100vh - 64px)',
      display: 'flex',
      alignItems: 'center',
      justifyContent: 'center',
      padding: '24px',
      boxSizing: 'border-box',
      position: 'relative',
    }}>
      {/* Background glow */}
      <div style={{
        position: 'absolute',
        top: '20%',
        left: '50%',
        transform: 'translateX(-50%)',
        width: 600,
        height: 600,
        background: 'radial-gradient(circle, rgba(201,168,76,0.05) 0%, transparent 70%)',
        pointerEvents: 'none',
        filter: 'blur(40px)',
      }} />

      <div style={{
        width: '100%',
        maxWidth: 840,
        height: '80vh',
        background: 'var(--bg-secondary)',
        borderRadius: 16,
        border: '1px solid rgba(201,168,76,0.25)',
        boxShadow: '0 24px 60px rgba(0,0,0,0.5), 0 0 20px rgba(201,168,76,0.05)',
        overflow: 'hidden',
        display: 'flex',
        flexDirection: 'column',
        position: 'relative',
        zIndex: 1,
      }}>
        {/* Header */}
        <div style={{
          background: 'var(--bg-elevated)',
          borderBottom: '1px solid var(--border-subtle)',
          padding: '16px 24px',
          display: 'flex',
          alignItems: 'center',
          gap: 12,
        }}>
          <div style={{
            width: 40,
            height: 40,
            background: 'var(--accent-gold-light)',
            border: '1px solid var(--accent-gold)',
            borderRadius: 8,
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            color: 'var(--accent-gold)',
          }}>
            <Scale size={20} strokeWidth={1.5} />
          </div>
          <div>
            <div style={{ fontSize: '1.1rem', fontWeight: 600, color: 'var(--text-primary)', fontFamily: 'var(--font-heading)' }}>
              LEX AI — Legal Assistant
            </div>
            <div style={{ fontSize: '0.78rem', color: 'var(--text-muted)', marginTop: 1, fontFamily: 'var(--font-body)', textTransform: 'uppercase', letterSpacing: '0.05em' }}>
              Powered by Indian Legal Knowledge Base
            </div>
          </div>
          <div style={{ marginLeft: 'auto', display: 'flex', alignItems: 'center', gap: 6 }}>
            <span style={{ width: 8, height: 8, borderRadius: '50%', background: 'var(--success)', display: 'inline-block', boxShadow: '0 0 8px rgba(30,132,73,0.5)' }} />
            <span style={{ fontSize: '0.78rem', color: 'var(--text-muted)' }}>Online</span>
          </div>
        </div>

        {/* Messages Area */}
        <div style={{
          flex: 1,
          overflowY: 'auto',
          padding: '24px',
          display: 'flex',
          flexDirection: 'column',
          gap: '16px',
          scrollbarWidth: 'thin',
          scrollbarColor: 'var(--accent-gold) var(--bg-primary)',
        }}>
          {messages.length === 0 && (
            <div style={{ flex: 1, display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', gap: 24, paddingTop: 20 }}>
              <div style={{
                color: 'var(--accent-gold)',
                width: 72,
                height: 72,
                background: 'var(--accent-gold-light)',
                borderRadius: 20,
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                border: '1px solid var(--border-subtle)',
              }}>
                <Scale size={36} strokeWidth={1} />
              </div>
              <div style={{ textAlign: 'center' }}>
                <div style={{ color: 'var(--text-primary)', fontSize: '1.2rem', fontFamily: 'var(--font-heading)', fontWeight: 600, marginBottom: 8 }}>
                  Ask me anything about Indian law
                </div>
                <div style={{ color: 'var(--text-secondary)', fontSize: '0.88rem' }}>
                  IPC sections, bail conditions, legal procedures, and more
                </div>
              </div>
              <div style={{ display: 'flex', flexWrap: 'wrap', gap: 10, justifyContent: 'center', maxWidth: 560 }}>
                {suggestedQuestions.map((q) => (
                  <button
                    key={q}
                    onClick={() => { setInput(q); }}
                    style={{
                      background: 'transparent',
                      border: '1px solid rgba(201,168,76,0.25)',
                      borderRadius: 100,
                      padding: '8px 16px',
                      color: 'var(--accent-gold)',
                      fontSize: '0.82rem',
                      cursor: 'pointer',
                      fontFamily: "var(--font-body)",
                      transition: 'all 0.2s',
                    }}
                    onMouseOver={e => { e.currentTarget.style.background = 'rgba(201,168,76,0.1)'; }}
                    onMouseOut={e => { e.currentTarget.style.background = 'transparent'; }}
                  >
                    {q}
                  </button>
                ))}
              </div>
            </div>
          )}

          {messages.map((m, i) => (
            <div
              key={i}
              style={{
                alignSelf: m.role === 'user' ? 'flex-end' : 'flex-start',
                maxWidth: m.type === 'structured' ? '90%' : '82%',
                padding: '16px 20px',
                borderRadius: m.role === 'user' ? '12px 12px 4px 12px' : '12px 12px 12px 4px',
                background: m.role === 'user'
                  ? 'rgba(201,168,76,0.12)'
                  : 'var(--bg-elevated)',
                border: m.role === 'user'
                  ? '1px solid var(--border-subtle)'
                  : '1px solid var(--border-subtle)',
                color: m.role === 'user' ? 'var(--text-primary)' : 'var(--text-secondary)',
                boxShadow: '0 2px 8px rgba(0,0,0,0.2)',
                wordBreak: 'break-word',
                fontSize: '0.95rem',
                lineHeight: 1.6,
                fontFamily: 'var(--font-body)',
                animation: 'pageLoad 0.3s ease both',
              }}
            >
              {m.role === 'assistant' ? renderFormattedOutput(m.content, m.type) : m.content}
            </div>
          ))}

          {loading && (
            <div style={{
              alignSelf: 'flex-start',
              padding: '16px 20px',
              borderRadius: '12px 12px 12px 4px',
              background: 'var(--bg-elevated)',
              border: '1px solid var(--border-subtle)',
              display: 'flex',
              gap: 5,
              alignItems: 'center',
            }}>
              {[0, 1, 2].map(i => (
                <span key={i} style={{
                  width: 6,
                  height: 6,
                  borderRadius: '50%',
                  background: 'var(--accent-gold)',
                  display: 'inline-block',
                  animation: `bounce 1s ease ${i * 0.2}s infinite`,
                }} />
              ))}
              <style>{`@keyframes bounce { 0%,60%,100%{transform:translateY(0);} 30%{transform:translateY(-5px);} }`}</style>
            </div>
          )}

          {error && (
            <div style={{ color: 'var(--error)', fontSize: '14px', padding: '12px 16px', background: 'rgba(192, 57, 43, 0.08)', borderRadius: 8, border: '1px solid rgba(192, 57, 43, 0.2)' }}>
              {error}
            </div>
          )}
          <div ref={bottomRef} />
        </div>

        {/* Input Area */}
        <div style={{
          padding: '20px 24px',
          borderTop: '1px solid var(--border-subtle)',
          background: 'var(--bg-elevated)',
        }}>
          <form
            onSubmit={(e) => { e.preventDefault(); sendMessage(); }}
            style={{ display: 'flex', gap: '12px', alignItems: 'center' }}
          >
            <input
              type="text"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Ask about law, IPC, contracts, legal rights…"
              disabled={loading}
              style={{
                flex: 1,
                padding: '14px 20px',
                borderRadius: '8px',
                border: '1px solid rgba(201,168,76,0.2)',
                background: 'var(--bg-elevated)',
                color: 'var(--text-primary)',
                fontSize: '0.95rem',
                outline: 'none',
                fontFamily: "var(--font-body)",
                transition: 'all 0.2s',
              }}
              onFocus={e => {
                e.target.style.borderColor = 'var(--accent-gold)';
                e.target.style.boxShadow = '0 0 0 3px rgba(201,168,76,0.25)';
              }}
              onBlur={e => {
                e.target.style.borderColor = 'rgba(201,168,76,0.2)';
                e.target.style.boxShadow = 'none';
              }}
            />
            <button
              type="submit"
              disabled={loading || !input.trim()}
              className="lex-btn-primary"
              style={{ padding: '14px 28px' }}
            >
              Send
            </button>
          </form>
        </div>
      </div>
    </div>
  );
}
