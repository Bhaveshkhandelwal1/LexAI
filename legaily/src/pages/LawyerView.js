import React, { useState, useEffect } from "react";
import { ExternalLink } from "lucide-react";
import "../styles/LawyerView.css";

export default function LawyerView() {
  const [userRole, setUserRole] = useState(null);
  const [cid, setCid] = useState("");
  const [showFile, setShowFile] = useState(false);

  useEffect(() => {
    setUserRole(localStorage.getItem("role"));
  }, []);

  const handleViewFile = () => {
    if (cid.trim() === "") {
      alert("Please enter a CID");
      return;
    }
    setShowFile(true);
  };

  if (userRole !== "lawyer") {
    return (
      <div className="lawyer-container">
        <h1 style={{ color: "var(--error)", fontSize: "1.8rem", fontWeight: 700 }}>
          Not Authorized - Lawyers only
        </h1>
      </div>
    );
  }

  return (
    <div className="lawyer-container">
      <div className="lawyer-card">
        <div className="lawyer-header">
          <h1 className="lawyer-title">LEX Lawyer Portal</h1>
        </div>

        <div className="lawyer-info">
          <div className="lawyer-role">Role: Lawyer</div>
          <p className="lawyer-instructions">
            Welcome to the Lawyer Dashboard. Enter the IPFS Content Identifier (CID) below to retrieve and view legal documents securely.
          </p>
        </div>

        <div className="cid-section-wrapper">
          <label className="upload-label">Retrieve Document</label>
          <div className="cid-input-container">
            <input
              type="text"
              placeholder="Enter IPFS CID"
              value={cid}
              onChange={(e) => setCid(e.target.value)}
              className="cid-input"
            />
            <button onClick={handleViewFile} className="view-file-button">
              View Document
            </button>
          </div>
        </div>

        {showFile && (
          <div className="file-viewer">
            <div className="file-info-header">
              <span className="file-info-label">Viewing Document:</span>
              <a
                href={`https://gateway.pinata.cloud/ipfs/${cid}`}
                target="_blank"
                rel="noreferrer"
                className="file-link"
              >
                <span>Open in Gateway</span>
                <ExternalLink size={14} />
              </a>
            </div>

            <iframe
              src={`https://gateway.pinata.cloud/ipfs/${cid}`}
              width="100%"
              height="600px"
              title="IPFS File"
              frameBorder="0"
              className="file-iframe"
            />
          </div>
        )}
      </div>
    </div>
  );
}
