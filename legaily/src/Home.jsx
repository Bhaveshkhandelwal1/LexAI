import React from "react";
import { Routes, Route, NavLink, useNavigate } from "react-router-dom";
import { Globe, FileText, Search, Scale } from "lucide-react";
import AdvDiary from "./pages/AdvDiary";
import ChatbotPage from './pages/ChatbotPage';
import DocAIPage from './pages/DocAIPage';
import DraftPage from "./pages/DraftPage";
import JudgeView from "./pages/JudgeView";
import LawyerView from "./pages/LawyerView";
import NotAuthorized from "./pages/NA";
import "./styles/Navbar.css";

export default function Home({ user, onLogout }) {
  const navigate = useNavigate();

  const handleLogout = async () => {
    if (onLogout) await onLogout();
    navigate("/login");
  };

  const initials = user?.username
    ? user.username.slice(0, 2).toUpperCase()
    : "U";

  return (
    <div style={{
      fontFamily: "var(--font-body)",
      background: "var(--bg-primary)",
      minHeight: "100vh",
      margin: 0,
      display: "flex",
      flexDirection: "column",
    }}>
      {/* Navbar */}
      <nav className="lex-navbar" style={{ zIndex: 1000 }}>
        <div className="lex-navbar-logo">
          <span className="logo-lex">LEX</span>
          <span className="logo-ai">AI</span>
        </div>

        <div className="lex-navbar-nav">
          <NavLink to="/" end className="nav-link">Dashboard</NavLink>
          <NavLink to="/docai" className="nav-link">LexDocScan</NavLink>
          <NavLink to="/query" className="nav-link">Ask Lex</NavLink>
          {user?.role === "judge" && <NavLink to="/judgeview" className="nav-link">Judge Portal</NavLink>}
          {user?.role === "lawyer" && <NavLink to="/lawyerview" className="nav-link">Lawyer Portal</NavLink>}
          <NavLink to="/drafts" className="nav-link">Pleadings</NavLink>
          <NavLink to="/advdiary" className="nav-link">Calendar</NavLink>
        </div>

        <div className="lex-navbar-actions">
          <div className="lex-navbar-user">
            <span style={{ color: "var(--text-secondary)", fontSize: "12px", textTransform: "uppercase", letterSpacing: "0.08em", fontWeight: 500 }}>
              {user?.username}
            </span>
          </div>
          <button onClick={handleLogout} className="lex-logout-btn">
            Logout
          </button>
        </div>
      </nav>

      {/* Main Content */}
      <main style={{
        flex: 1,
        paddingTop: 64,
        position: "relative",
        zIndex: 1,
      }}>
        <Routes>
          <Route
            path="/"
            element={<HomePage user={user} navigate={navigate} />}
          />
          <Route path="/advdiary" element={<AdvDiary />} />
          <Route path="/query" element={<ChatbotPage />} />
          <Route path="/docai" element={<DocAIPage />} />
          <Route path="/drafts" element={<DraftPage />} />
          <Route path="/judgeview" element={user?.role === "judge" ? <JudgeView /> : <NotAuthorized />} />
          <Route path="/lawyerview" element={user?.role === "lawyer" ? <LawyerView /> : <NotAuthorized />} />
        </Routes>
      </main>
    </div>
  );
}

function HomePage({ user, navigate }) {
  return (
    <div style={{
      maxWidth: "var(--max-width)",
      margin: "0 auto",
      padding: "80px 48px",
      minHeight: "calc(100vh - 64px)",
      display: "flex",
      flexDirection: "column",
    }}>
      {/* Hero Section */}
      <div style={{
        display: "flex",
        justifyContent: "space-between",
        alignItems: "center",
        gap: 60,
        marginBottom: 80,
        flexWrap: "wrap",
      }}>
        {/* Left: Text */}
        <div style={{ flex: "1 1 460px", minWidth: 320 }}>
          {/* Badge */}
          <div style={{
            display: "inline-flex",
            alignItems: "center",
            gap: 8,
            border: "1px solid var(--border-subtle)",
            borderRadius: 100,
            padding: "6px 16px",
            marginBottom: 28,
            background: "var(--accent-gold-light)",
          }}>
            <span style={{ width: 6, height: 6, borderRadius: "50%", background: "var(--accent-gold)", display: "inline-block" }} />
            <span className="label-caps" style={{ color: "var(--accent-gold)" }}>
              AI-POWERED LEGAL PLATFORM
            </span>
          </div>

          <h1 style={{
            fontFamily: "var(--font-heading)",
            fontSize: "64px",
            fontWeight: 600,
            lineHeight: 1.1,
            letterSpacing: "-0.5px",
            marginBottom: 24,
            color: "var(--text-primary)",
          }}>
            Legal Intelligence,<br/>
            <span style={{ color: "var(--accent-gold)" }}>
              Redefined.
            </span>
          </h1>

          <p style={{
            fontSize: "1.15rem",
            color: "var(--text-secondary)",
            maxWidth: 520,
            lineHeight: 1.7,
            marginBottom: 40,
          }}>
            Translate, summarize, and analyze legal documents with precision. 
            Streamline your workflow with authoritative AI insights tailored for the Indian legal system.
          </p>

          <div style={{ display: "flex", gap: 16, flexWrap: "wrap" }}>
            <button
              onClick={() => navigate("/docai")}
              className="lex-btn-primary"
            >
              Analyze Documents
            </button>

            <button
              onClick={() => navigate("/query")}
              className="lex-btn-secondary"
            >
              Ask Legal AI
            </button>
          </div>
        </div>

        {/* Right: SVG Scales of Justice */}
        <div style={{
          flex: "1 1 380px",
          display: "flex",
          justifyContent: "center",
          alignItems: "center",
          position: "relative"
        }}>
          {/* Abstract Scales of Justice SVG */}
          <svg width="400" height="400" viewBox="0 0 400 400" fill="none" xmlns="http://www.w3.org/2000/svg">
            <g opacity="0.6">
              <path d="M200 40V360" stroke="#C9A84C" strokeWidth="1.5" strokeLinecap="round" strokeDasharray="4 4"/>
              <path d="M180 360H220" stroke="#C9A84C" strokeWidth="1.5" strokeLinecap="round"/>
              <path d="M190 340H210" stroke="#C9A84C" strokeWidth="1.5" strokeLinecap="round"/>
              
              {/* Balance Beam */}
              <path d="M80 120H320" stroke="#C9A84C" strokeWidth="2" strokeLinecap="round"/>
              <circle cx="200" cy="120" r="6" fill="#C9A84C"/>
              
              {/* Left Scale */}
              <path d="M80 120L40 220H120L80 120Z" stroke="#C9A84C" strokeWidth="1" strokeLinejoin="round"/>
              <path d="M40 220C40 242.091 57.9086 260 80 260C102.091 260 120 242.091 120 220" stroke="#C9A84C" strokeWidth="1.5"/>
              
              {/* Right Scale */}
              <path d="M320 120L280 220H360L320 120Z" stroke="#C9A84C" strokeWidth="1" strokeLinejoin="round"/>
              <path d="M280 220C280 242.091 297.909 260 320 260C342.091 260 360 242.091 360 220" stroke="#C9A84C" strokeWidth="1.5"/>
              
              {/* Decorative Rings */}
              <circle cx="200" cy="200" r="140" stroke="#C9A84C" strokeWidth="0.5" strokeDasharray="10 10" opacity="0.4"/>
              <circle cx="200" cy="200" r="180" stroke="#C9A84C" strokeWidth="0.5" opacity="0.2"/>
            </g>
          </svg>
        </div>
      </div>

      {/* Quick stats */}
      <div style={{
        display: "flex",
        gap: 24,
        marginBottom: 80,
        flexWrap: "wrap"
      }}>
        {[
          { label: "Documents Analyzed", value: "10K+" },
          { label: "Languages Supported", value: "20+" },
          { label: "Legal Sections", value: "5000+" },
        ].map((stat) => (
          <div key={stat.label} style={{
            flex: 1,
            background: "var(--bg-secondary)",
            border: "1px solid var(--border-subtle)",
            borderTop: "2px solid var(--accent-gold)",
            borderRadius: "var(--radius-sm)",
            padding: "24px",
            minWidth: 200,
            transition: "transform 0.2s ease"
          }}>
            <div style={{
              fontFamily: "var(--font-heading)",
              fontSize: "32px",
              fontWeight: 600,
              color: "var(--text-primary)",
              marginBottom: 8,
            }}>{stat.value}</div>
            <div className="label-caps" style={{
              color: "var(--text-muted)",
            }}>{stat.label}</div>
          </div>
        ))}
      </div>

      {/* Feature Cards */}
      <div style={{
        display: "grid",
        gridTemplateColumns: "repeat(auto-fit, minmax(280px, 1fr))",
        gap: 24,
        marginTop: "auto",
      }}>
        {[
          {
            icon: <Globe size={24} strokeWidth={1.5} />,
            title: "Document Translation",
            desc: "Translate legal documents into 20+ regional languages with precision.",
          },
          {
            icon: <FileText size={24} strokeWidth={1.5} />,
            title: "Smart Summarization",
            desc: "Extract authoritative summaries of complex legal texts instantly.",
          },
          {
            icon: <Search size={24} strokeWidth={1.5} />,
            title: "Case Document Search",
            desc: "Find and view case documents securely across IPFS integration.",
          },
          {
            icon: <Scale size={24} strokeWidth={1.5} />,
            title: "Legal Query AI",
            desc: "Ask precise legal questions and get answers backed by Indian law.",
          },
        ].map((card) => (
          <FeatureCard key={card.title} {...card} />
        ))}
      </div>
    </div>
  );
}

function FeatureCard({ icon, title, desc }) {
  const [hovered, setHovered] = React.useState(false);

  return (
    <div
      onMouseEnter={() => setHovered(true)}
      onMouseLeave={() => setHovered(false)}
      style={{
        background: "var(--bg-secondary)",
        border: "1px solid var(--border-subtle)",
        borderLeft: hovered ? "3px solid var(--accent-gold-hover)" : "3px solid var(--accent-gold)",
        borderRadius: "var(--radius-sm)",
        padding: "32px 28px",
        cursor: "default",
        transition: "all 0.2s ease",
        transform: hovered ? "translateY(-2px)" : "translateY(0)",
      }}
    >
      <div style={{
        color: "var(--accent-gold)",
        marginBottom: 20,
      }}>
        {icon}
      </div>
      <h3 style={{
        fontFamily: "var(--font-heading)",
        fontSize: "1.25rem",
        fontWeight: 600,
        color: "var(--text-primary)",
        marginBottom: 12,
      }}>
        {title}
      </h3>
      <p style={{
        fontSize: "0.95rem",
        color: "var(--text-secondary)",
        lineHeight: 1.6,
      }}>
        {desc}
      </p>
    </div>
  );
}
