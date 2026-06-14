import React from 'react';
import { Link, useLocation } from 'react-router-dom';
import '../styles/Navbar.css';

function Navbar() {
  const location = useLocation();
  const currentPath = location.pathname;

  return (
    <nav className="lex-navbar">
      <Link to="/" className="lex-navbar-logo">
        <span className="logo-lex">LEX</span>
        <span className="logo-ai">AI</span>
      </Link>
      <ul className="lex-navbar-nav">
        <li><Link to="/" className={`nav-link ${currentPath === '/' ? 'active' : ''}`}>Dashboard</Link></li>
        <li><Link to="/docai" className={`nav-link ${currentPath === '/docai' ? 'active' : ''}`}>LexDocScan</Link></li>
        <li><Link to="/query-page" className={`nav-link ${currentPath === '/query-page' ? 'active' : ''}`}>Ask Lex</Link></li>
        <li><Link to="/judge-view" className={`nav-link ${currentPath === '/judge-view' ? 'active' : ''}`}>Judge Portal</Link></li>
        <li><Link to="/lawyer-view" className={`nav-link ${currentPath === '/lawyer-view' ? 'active' : ''}`}>Lawyer Portal</Link></li>
        <li><Link to="/drafts" className={`nav-link ${currentPath === '/drafts' ? 'active' : ''}`}>Pleadings</Link></li>
        <li><Link to="/adv-diary" className={`nav-link ${currentPath === '/adv-diary' ? 'active' : ''}`}>Calendar</Link></li>
      </ul>
      <div className="lex-navbar-actions">
        <button className="lex-logout-btn">LOGOUT</button>
      </div>
    </nav>
  );
}

export default Navbar;