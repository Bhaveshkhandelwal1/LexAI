import React, { useState, useRef, useCallback, useEffect } from 'react';
import { UploadCloud } from 'lucide-react';
import { DOC_AI_URL } from '../config/api';
import { useToast } from '../components/Toast';

const TABS = ['Summarize', 'Translate', 'Q&A'];
const LANGUAGES = [
  'Hindi', 'Kannada', 'Tamil', 'Telugu', 'Marathi',
  'Malayalam', 'Bengali', 'Gujarati', 'Punjabi', 'Assamese', 'Urdu', 'Odia', 'English',
];

export default function DocAIPage() {
  const toast = useToast();
  const [activeTab, setActiveTab] = useState('Summarize');
  const [file, setFile] = useState(null);
  const [isDragging, setIsDragging] = useState(false);
  const [isLoading, setIsLoading] = useState(false);
  const [summary, setSummary] = useState('');
  const [fullText, setFullText] = useState('');
  const [translated, setTranslated] = useState('');
  const [targetLang, setTargetLang] = useState('Hindi');
  const [qaInput, setQaInput] = useState('');
  const [qaHistory, setQaHistory] = useState([]);
  const [isQaLoading, setIsQaLoading] = useState(false);
  const fileInputRef = useRef(null);

  // ── Drag & Drop ──────────────────────────────────────────────
  const handleDrop = useCallback((e) => {
    e.preventDefault();
    setIsDragging(false);
    const dropped = e.dataTransfer.files[0];
    if (dropped) setFile(dropped);
  }, []);

  const handleDragOver = (e) => { e.preventDefault(); setIsDragging(true); };
  const handleDragLeave = () => setIsDragging(false);

  // ── Summarize ────────────────────────────────────────────────
  const handleSummarize = async () => {
    if (!file) { toast.warning('Please upload a document first.'); return; }
    setIsLoading(true);
    setSummary('');
    setFullText('');
    try {
      const form = new FormData();
      form.append('file', file);
      form.append('action', 'summarize');
      const res = await fetch(`${DOC_AI_URL}/api/process/`, {
        method: 'POST',
        body: form,
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.message || 'Summarization failed');
      setSummary(data.result || '');
      setFullText(data.full_text || '');
      toast.success('Document summarized successfully!');
    } catch (err) {
      toast.error(err.message || 'Failed to summarize. Is the backend running?');
    } finally {
      setIsLoading(false);
    }
  };

  // ── Translate ────────────────────────────────────────────────
  const handleTranslate = async () => {
    if (!file) { toast.warning('Please upload a document first.'); return; }
    setIsLoading(true);
    setTranslated('');
    try {
      const form = new FormData();
      form.append('file', file);
      form.append('target_language', targetLang);
      const res = await fetch(`${DOC_AI_URL}/api/translate/`, {
        method: 'POST',
        body: form,
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.message || 'Translation failed');

      // Poll for result
      const taskId = data.task_id;
      let attempts = 0;
      const poll = async () => {
        attempts++;
        const statusRes = await fetch(`${DOC_AI_URL}/api/translate/status/${taskId}`);
        const statusData = await statusRes.json();
        if (statusData.status === 'completed') {
          setTranslated(statusData.result || '');
          toast.success(`Translated to ${targetLang} successfully!`);
          setIsLoading(false);
        } else if (statusData.status === 'failed' || attempts > 30) {
          throw new Error(statusData.error || 'Translation timed out');
        } else {
          setTimeout(poll, 2000);
        }
      };
      await poll();
    } catch (err) {
      toast.error(err.message || 'Translation failed. Please try again.');
      setIsLoading(false);
    }
  };

  // ── Q&A ──────────────────────────────────────────────────────
  const handleQa = async () => {
    if (!qaInput.trim()) return;
    if (!summary && !fullText) {
      toast.warning('Please summarize a document first before asking questions.');
      return;
    }
    const question = qaInput.trim();
    setQaInput('');
    setQaHistory((prev) => [...prev, { role: 'user', content: question }]);
    setIsQaLoading(true);
    try {
      const res = await fetch(`${DOC_AI_URL}/api/qa_summary/`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          question,
          summary_text: summary,
          full_text: fullText,
          history: qaHistory,
        }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.message || 'Q&A failed');
      setQaHistory((prev) => [...prev, { role: 'assistant', content: data.reply }]);
    } catch (err) {
      toast.error(err.message || 'Q&A failed. Please try again.');
    } finally {
      setIsQaLoading(false);
    }
  };

  return (
    <div style={{
      width: '100%',
      minHeight: 'calc(100vh - 64px)',
      fontFamily: "var(--font-body)",
      padding: '60px 48px',
      color: 'var(--text-primary)',
      position: 'relative',
      boxSizing: 'border-box'
    }}>
      <div style={{ maxWidth: 800, margin: '0 auto' }}>
        {/* Page Header */}
        <div style={{ marginBottom: 48, textAlign: 'center' }}>
          <h2 style={{ fontFamily: "var(--font-heading)", fontSize: '2.4rem', fontWeight: 600, margin: '0 0 16px', letterSpacing: '-0.5px' }}>
            LEX <span style={{ color: 'var(--accent-gold)' }}>Doc.AI</span>
          </h2>
          <p style={{ color: 'var(--text-secondary)', margin: '0 auto', fontSize: '1.1rem', maxWidth: 600, lineHeight: 1.6 }}>
            Upload any legal document — PDF, image, or text — to summarize, translate, or interrogate with our authoritative AI.
          </p>
        </div>

        {/* Segmented Control */}
        <div style={{
          display: 'flex',
          background: 'var(--bg-secondary)',
          border: '1px solid var(--border-subtle)',
          borderRadius: 'var(--radius-md)',
          padding: 6,
          marginBottom: 32,
        }}>
          {TABS.map((tab) => (
            <button
              key={tab}
              onClick={() => setActiveTab(tab)}
              style={{
                flex: 1,
                padding: '12px 0',
                borderRadius: '8px',
                border: 'none',
                fontWeight: 600,
                fontSize: '0.95rem',
                cursor: 'pointer',
                background: activeTab === tab ? 'var(--accent-gold)' : 'transparent',
                color: activeTab === tab ? 'var(--bg-primary)' : 'var(--text-secondary)',
                transition: 'all 0.2s',
                fontFamily: "var(--font-body)",
              }}
            >
              {tab}
            </button>
          ))}
        </div>

        {/* Upload Zone */}
        <div
          onDrop={handleDrop}
          onDragOver={handleDragOver}
          onDragLeave={handleDragLeave}
          onClick={() => fileInputRef.current?.click()}
          style={{
            border: `2px dashed ${isDragging ? 'var(--accent-gold)' : 'rgba(201, 168, 76, 0.3)'}`,
            borderRadius: 'var(--radius-lg)',
            padding: '56px 24px',
            textAlign: 'center',
            cursor: 'pointer',
            background: isDragging ? 'var(--accent-gold-light)' : 'var(--bg-secondary)',
            transition: 'all 0.3s ease',
            marginBottom: 32,
          }}
          onMouseOver={e => {
            if (!isDragging) {
              e.currentTarget.style.borderColor = 'var(--accent-gold)';
              e.currentTarget.style.background = 'var(--accent-gold-light)';
            }
          }}
          onMouseOut={e => {
            if (!isDragging) {
              e.currentTarget.style.borderColor = 'rgba(201, 168, 76, 0.3)';
              e.currentTarget.style.background = 'var(--bg-secondary)';
            }
          }}
        >
          <input
            ref={fileInputRef}
            type="file"
            accept=".pdf,.png,.jpg,.jpeg,.txt,.doc,.docx"
            style={{ display: 'none' }}
            onChange={(e) => setFile(e.target.files[0])}
          />
          <div style={{ color: 'var(--accent-gold)', marginBottom: 20, display: 'flex', justifyContent: 'center' }}>
            <UploadCloud size={48} strokeWidth={1} />
          </div>
          {file ? (
            <div>
              <div style={{ fontWeight: 600, color: 'var(--text-primary)', fontSize: '1.1rem' }}>{file.name}</div>
              <div style={{ color: 'var(--text-muted)', fontSize: '0.9rem', marginTop: 8 }}>
                {(file.size / 1024).toFixed(1)} KB — click to change
              </div>
            </div>
          ) : (
            <div>
              <div style={{ fontWeight: 600, color: 'var(--text-primary)', fontSize: '1.1rem' }}>Drag & drop a file here, or click to browse</div>
              <div style={{ color: 'var(--text-muted)', fontSize: '0.9rem', marginTop: 8 }}>PDF, PNG, JPG, TXT, DOC — up to 20MB</div>
            </div>
          )}
        </div>

        {/* ── SUMMARIZE TAB ── */}
        {activeTab === 'Summarize' && (
          <div style={{ animation: 'pageLoad 0.4s ease' }}>
            <button
              onClick={handleSummarize}
              disabled={isLoading || !file}
              className="lex-btn-primary"
              style={{ width: '100%', padding: '16px 0', marginBottom: 32, fontSize: '1.1rem' }}
            >
              {isLoading ? <Spinner /> : null}
              {isLoading ? 'Analyzing Document…' : 'Summarize Document'}
            </button>

            {summary && (
              <div style={resultBoxStyle}>
                <div style={resultHeaderStyle}>Summary Result</div>
                <pre style={preStyle}>{summary}</pre>
              </div>
            )}
          </div>
        )}

        {/* ── TRANSLATE TAB ── */}
        {activeTab === 'Translate' && (
          <div style={{ animation: 'pageLoad 0.4s ease' }}>
            <div style={{ display: 'flex', gap: 16, alignItems: 'center', marginBottom: 24, background: 'var(--bg-secondary)', padding: '16px 24px', borderRadius: 'var(--radius-md)', border: '1px solid var(--border-subtle)' }}>
              <label className="label-caps" style={{ color: 'var(--text-secondary)' }}>Translate to:</label>
              <select
                value={targetLang}
                onChange={(e) => setTargetLang(e.target.value)}
                style={{
                  padding: '10px 36px 10px 16px',
                  borderRadius: 'var(--radius-sm)',
                  border: '1px solid var(--border-subtle)',
                  background: 'var(--bg-elevated)',
                  color: 'var(--text-primary)',
                  fontSize: '0.95rem',
                  fontFamily: 'var(--font-body)',
                  outline: 'none',
                  cursor: 'pointer',
                  appearance: 'none',
                  backgroundImage: "url(\"data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='10' height='10' fill='%23C9A84C' viewBox='0 0 16 16'%3E%3Cpath d='M7.247 11.14 2.451 5.658C2.185 5.355 2.403 5 2.808 5h10.384a.208.208 0 0 1 .163.353l-4.796 5.48a.208.208 0 0 1-0.312 0z'/%3E%3C/svg%3E\")",
                  backgroundRepeat: 'no-repeat',
                  backgroundPosition: 'right 16px center',
                  flex: 1
                }}
              >
                {LANGUAGES.map((l) => <option key={l} style={{ background: '#0A0E1A' }}>{l}</option>)}
              </select>
            </div>

            <button
              onClick={handleTranslate}
              disabled={isLoading || !file}
              className="lex-btn-primary"
              style={{ width: '100%', padding: '16px 0', marginBottom: 32, fontSize: '1.1rem' }}
            >
              {isLoading ? <Spinner /> : null}
              {isLoading ? `Translating to ${targetLang}…` : `Translate to ${targetLang}`}
            </button>

            {translated && (
              <div style={resultBoxStyle}>
                <div style={resultHeaderStyle}>Translation — {targetLang}</div>
                <pre style={preStyle}>{translated}</pre>
              </div>
            )}
          </div>
        )}

        {/* ── Q&A TAB ── */}
        {activeTab === 'Q&A' && (
          <div style={{ animation: 'pageLoad 0.4s ease' }}>
            {!summary && (
              <div style={{
                background: 'rgba(192, 57, 43, 0.1)',
                border: '1px solid rgba(192, 57, 43, 0.3)',
                borderRadius: 'var(--radius-md)',
                padding: '16px 20px',
                marginBottom: 24,
                color: 'var(--error)',
                fontSize: '0.95rem',
              }}>
                <strong>Notice:</strong> Please summarize a document in the Summarize tab first before asking questions about it.
              </div>
            )}

            {/* Chat history */}
            <div style={{
              background: 'var(--bg-secondary)',
              border: '1px solid var(--border-subtle)',
              borderRadius: 'var(--radius-md)',
              padding: 24,
              marginBottom: 16,
              minHeight: 300,
              display: 'flex',
              flexDirection: 'column'
            }}>
              <div style={{ flex: 1, maxHeight: 400, overflowY: 'auto', display: 'flex', flexDirection: 'column', gap: 16, paddingRight: 8 }}>
                {qaHistory.length === 0 && (
                  <div style={{ color: 'var(--text-muted)', textAlign: 'center', margin: 'auto' }}>
                    Ask any question about the uploaded document…
                  </div>
                )}
                {qaHistory.map((msg, i) => (
                  <div key={i} style={{
                    alignSelf: msg.role === 'user' ? 'flex-end' : 'flex-start',
                    maxWidth: '85%',
                    background: msg.role === 'user' ? 'var(--bg-elevated)' : 'transparent',
                    border: msg.role === 'user' ? '1px solid var(--border-subtle)' : 'none',
                    color: msg.role === 'user' ? 'var(--text-primary)' : 'var(--text-secondary)',
                    padding: msg.role === 'user' ? '16px' : '0 16px',
                    borderRadius: 'var(--radius-sm)',
                    fontSize: '0.95rem',
                    lineHeight: 1.6,
                  }}>
                    <pre style={{ margin: 0, whiteSpace: 'pre-wrap', fontFamily: 'inherit' }}>{msg.content}</pre>
                  </div>
                ))}
                {isQaLoading && (
                  <div style={{ alignSelf: 'flex-start', padding: '0 16px', color: 'var(--text-muted)', display: 'flex', alignItems: 'center' }}>
                    Generating response<DotAnimation />
                  </div>
                )}
              </div>
            </div>

            {/* Q&A input */}
            <form onSubmit={(e) => { e.preventDefault(); handleQa(); }} style={{ display: 'flex', gap: 12 }}>
              <input
                type="text"
                value={qaInput}
                onChange={(e) => setQaInput(e.target.value)}
                placeholder="e.g. What is the main legal issue in this document?"
                disabled={isQaLoading}
                className="lex-input"
              />
              <button
                type="submit"
                disabled={isQaLoading || !qaInput.trim()}
                className="lex-btn-primary"
              >
                Ask LEX AI
              </button>
            </form>
          </div>
        )}
      </div>
    </div>
  );
}

// ── Helpers ────────────────────────────────────────────────────
function Spinner() {
  return (
    <span style={{
      display: 'inline-block', width: 16, height: 16,
      border: '2px solid rgba(10, 14, 26, 0.3)', borderTopColor: 'var(--bg-primary)',
      borderRadius: '50%', animation: 'docai-spin 0.8s linear infinite',
      marginRight: 10,
    }} />
  );
}

function DotAnimation() {
  return (
    <>
      <style>{`
        @keyframes docai-spin { to { transform: rotate(360deg); } }
        @keyframes dot-bounce { 0%,80%,100% { opacity: 0.2; transform: scale(0.8); } 40% { opacity: 1; transform: scale(1); } }
        .dot { display: inline-block; width: 4px; height: 4px; border-radius: 50%; background: var(--accent-gold); margin: 0 3px; animation: dot-bounce 1.2s infinite; }
        .dot:nth-child(2) { animation-delay: 0.2s; }
        .dot:nth-child(3) { animation-delay: 0.4s; }
      `}</style>
      <div style={{ marginLeft: 6, display: 'flex', alignItems: 'center' }}>
        <span className="dot" />
        <span className="dot" />
        <span className="dot" />
      </div>
    </>
  );
}

const resultBoxStyle = {
  background: 'var(--bg-secondary)', border: '1px solid var(--border-subtle)', borderRadius: 'var(--radius-md)',
  overflow: 'hidden',
};

const resultHeaderStyle = {
  background: 'var(--bg-elevated)',
  borderBottom: '1px solid var(--border-subtle)',
  color: 'var(--text-primary)', padding: '16px 24px', fontWeight: 600, fontSize: '0.95rem',
  textTransform: 'uppercase', letterSpacing: '0.08em', fontFamily: 'var(--font-body)'
};

const preStyle = {
  margin: 0, padding: '24px', whiteSpace: 'pre-wrap', fontFamily: 'var(--font-body)',
  fontSize: '0.95rem', lineHeight: 1.7, color: 'var(--text-secondary)', maxHeight: 500, overflowY: 'auto',
};
