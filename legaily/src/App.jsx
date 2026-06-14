import React from "react";
import { BrowserRouter as Router, Routes, Route, Navigate, useLocation, Link } from "react-router-dom";

import Login from "./pages/Login";
import Signup from "./pages/Signup";
import NotAuthorized from "./pages/NA";
import Home from "./Home";
import { useEffect, useState } from "react";
import "./styles/Navbar.css";

function AuthTopBar() {
  const location = useLocation();
  const showBar = location.pathname === "/login" || location.pathname === "/signup";
  if (!showBar) return null;

  return (
    <header className="lex-auth-bar">
      <Link
        to="/login"
        style={{ textDecoration: "none", display: "flex", alignItems: "center", gap: 6 }}
      >
        <span style={{
          fontFamily: "var(--font-heading)",
          fontSize: "1.5rem",
          fontWeight: 700,
          color: "var(--text-primary)",
          letterSpacing: "-0.5px",
        }}>
          LEX <span style={{
            color: "var(--accent-gold)",
          }}>AI</span>
        </span>
      </Link>

      <nav className="lex-auth-bar-links">
        <Link
          to="/login"
          className={`lex-auth-link${location.pathname === "/login" ? " active" : ""}`}
        >
          Login
        </Link>
        <Link
          to="/signup"
          className={`lex-auth-link${location.pathname === "/signup" ? " active" : ""}`}
        >
          Sign up
        </Link>
      </nav>
    </header>
  );
}

export default function App() {
  const [user, setUser] = useState(null);
  const [authChecked, setAuthChecked] = useState(false);

  useEffect(() => {
    const token = localStorage.getItem("token");
    const role = localStorage.getItem("role");
    const username = localStorage.getItem("username");
    if (token && role && username) {
      setUser({ token, role, username });
    }
    setAuthChecked(true);
  }, []);

  const handleLogin = () => {
    const token = localStorage.getItem("token");
    const role = localStorage.getItem("role");
    const username = localStorage.getItem("username");
    if (token && role && username) {
      setUser({ token, role, username });
    }
  };

  const handleLogout = async () => {
    try {
      await fetch(`${process.env.REACT_APP_BACKEND_URL || "http://localhost:5001"}/api/auth/logout`, {
        method: "POST",
        credentials: "include",
      });
    } catch (_) {}
    localStorage.removeItem("token");
    localStorage.removeItem("role");
    localStorage.removeItem("username");
    setUser(null);
  };

  const requireAuth = (element) => {
    if (!authChecked) return <LoadingScreen />;
    return user ? element : <Navigate to="/login" replace />;
  };

  function Layout({ children }) {
    const location = useLocation();
    const isAuthPage = location.pathname === "/login" || location.pathname === "/signup";
    return <div style={{ paddingTop: isAuthPage ? 64 : 0 }}>{children}</div>;
  }

  if (!authChecked) return <LoadingScreen />;

  return (
    <Router>
      <AuthTopBar />
      <Layout>
        <Routes>
          <Route path="/login" element={<Login onLogin={handleLogin} />} />
          <Route path="/signup" element={<Signup />} />
          <Route path="/not-authorized" element={<NotAuthorized />} />
          <Route
            path="/"
            element={
              user ? (
                <Home user={user} onLogout={handleLogout} />
              ) : (
                <Navigate to="/login" replace />
              )
            }
          />
          <Route path="/*" element={requireAuth(<Home user={user} onLogout={handleLogout} />)} />
        </Routes>
      </Layout>
    </Router>
  );
}

function LoadingScreen() {
  return (
    <div style={{
      display: "flex",
      flexDirection: "column",
      justifyContent: "center",
      alignItems: "center",
      minHeight: "100vh",
      background: "var(--bg-primary)",
      gap: 16,
    }}>
      <div style={{
        width: 48,
        height: 48,
        border: "3px solid rgba(201, 168, 76, 0.2)",
        borderTopColor: "var(--accent-gold)",
        borderRadius: "50%",
        animation: "spin 0.8s linear infinite",
      }} />
      <style>{`@keyframes spin { to { transform: rotate(360deg); } }`}</style>
      <span style={{
        color: "var(--text-secondary)",
        fontFamily: "var(--font-body)",
        fontSize: "0.95rem",
        fontWeight: 500,
      }}>
        Loading LEX AI…
      </span>
    </div>
  );
}
