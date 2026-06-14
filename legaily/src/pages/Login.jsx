import React, { useState } from "react";
import { useNavigate, Link } from "react-router-dom";
import { API } from "../config/api";
import { useToast } from "../components/Toast";
import "./Login.css";

export default function Login({ onLogin }) {
  const [identifier, setIdentifier] = useState("");
  const [password, setPassword] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);
  const navigate = useNavigate();
  const toast = useToast();

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (isSubmitting) return;
    setIsSubmitting(true);

    try {
      const response = await fetch(API.auth.login, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        credentials: "include",
        body: JSON.stringify({ identifier, password }),
      });

      const data = await response.json();

      if (response.ok) {
        localStorage.setItem("role", data.user.role);
        localStorage.setItem("username", data.user.username);
        localStorage.setItem("token", data.token);
        if (onLogin) onLogin();
        navigate("/");
      } else {
        toast.error(data.message || "Login failed. Please check your credentials.");
      }
    } catch (error) {
      toast.error("Network error. Please check your connection and try again.");
      console.error(error);
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="login-page">
      {/* Ambient gold glows */}
      <div className="login-orb" />
      <div className="login-orb" />

      {/* Grid pattern */}
      <div className="login-grid" />

      {/* Form Card */}
      <form onSubmit={handleSubmit} className="login-form-card">
        {/* Branding */}
        <div className="login-brand">
          <div className="login-brand-logo">
            <span className="lex">LEX</span>
            <span className="ai">AI</span>
          </div>
          <p className="login-tagline">Premium Legal Intelligence</p>
        </div>

        <div className="login-divider" />

        <h2 className="login-welcome">Welcome back</h2>

        {/* Username / Email */}
        <div style={{ marginBottom: 16 }}>
          <label className="login-label">Username or Email</label>
          <input
            type="text"
            value={identifier}
            onChange={(e) => setIdentifier(e.target.value)}
            required
            placeholder="Enter username or email"
            disabled={isSubmitting}
            className="lex-input"
          />
        </div>

        {/* Password */}
        <div style={{ marginBottom: 32 }}>
          <label className="login-label">Password</label>
          <input
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            required
            placeholder="••••••••"
            disabled={isSubmitting}
            className="lex-input"
          />
        </div>

        {/* Submit */}
        <button
          type="submit"
          disabled={isSubmitting}
          className="lex-btn-primary"
          style={{ width: "100%", padding: "14px 0", marginBottom: 20 }}
        >
          {isSubmitting ? (
            <>
              <span className="login-spinner" />
              Signing in…
            </>
          ) : (
            "Log In"
          )}
        </button>

        <div className="login-footer">
          Don't have an account?{" "}
          <Link to="/signup" className="auth-link">Sign Up</Link>
        </div>
      </form>
    </div>
  );
}
