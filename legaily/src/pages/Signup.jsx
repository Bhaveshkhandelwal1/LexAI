import React, { useState } from "react";
import { useNavigate, Link } from "react-router-dom";
import { API } from "../config/api";
import { useToast } from "../components/Toast";
import "./Login.css";

export default function Signup() {
  const [username, setUsername] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [role, setRole] = useState("lawyer");
  const [isSubmitting, setIsSubmitting] = useState(false);
  const navigate = useNavigate();
  const toast = useToast();

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (isSubmitting) return;
    setIsSubmitting(true);

    try {
      const response = await fetch(API.auth.register, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        credentials: "include",
        body: JSON.stringify({ username, email, password, role }),
      });

      const data = await response.json();

      if (response.ok) {
        toast.success("Account created! Please login.");
        navigate("/login");
      } else {
        toast.error(data.message || "Signup failed. Please try again.");
      }
    } catch (error) {
      toast.error("Network error. Please try again later.");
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

        <h2 className="login-welcome">Create Account</h2>

        {/* Username */}
        <div style={{ marginBottom: 16 }}>
          <label className="login-label">Username</label>
          <input
            type="text"
            value={username}
            onChange={(e) => setUsername(e.target.value)}
            required
            placeholder="Choose a username"
            className="lex-input"
          />
        </div>

        {/* Email */}
        <div style={{ marginBottom: 16 }}>
          <label className="login-label">Email Address</label>
          <input
            type="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            required
            placeholder="your@email.com"
            className="lex-input"
          />
        </div>

        {/* Password */}
        <div style={{ marginBottom: 20 }}>
          <label className="login-label">Password</label>
          <input
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            required
            placeholder="••••••••"
            className="lex-input"
          />
        </div>

        {/* Role (Segmented Control) */}
        <div style={{ marginBottom: 32 }}>
          <label className="login-label">I am a...</label>
          <div className="role-segmented-control">
            {['lawyer', 'judge', 'client'].map(r => (
              <button
                key={r}
                type="button"
                className={`role-segment ${role === r ? 'active' : ''}`}
                onClick={() => setRole(r)}
              >
                {r.charAt(0).toUpperCase() + r.slice(1)}
              </button>
            ))}
          </div>
        </div>

        {/* Submit */}
        <button
          type="submit"
          disabled={isSubmitting}
          className="lex-btn-primary"
          style={{ width: "100%", padding: "14px 0", marginBottom: 20 }}
        >
          {isSubmitting ? "Creating Account…" : "Create Account"}
        </button>

        <div className="login-footer">
          Already have an account?{" "}
          <Link to="/login" className="auth-link">Log In</Link>
        </div>
      </form>
    </div>
  );
}
