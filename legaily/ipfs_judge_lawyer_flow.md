# IPFS Document Sharing Flow (Judge to Lawyer)

This document details the decentralized, tamper-proof file sharing flow between Judges and Lawyers using IPFS (InterPlanetary File System) and Pinata in the Legaily application.

## Overview
Unlike traditional cloud storage (like AWS S3 or Google Drive) where files are stored on centralized servers, Legaily uses IPFS. When a file is uploaded to IPFS, it generates a unique cryptographic hash called a **CID (Content Identifier)** based strictly on the contents of the file. 

If a single byte of the file is altered, the CID changes completely. This guarantees **100% data integrity**, which is critical for legal case files.

---

## 1. The Judge Flow (Uploading & Sharing)

### Associated File
- `src/pages/JudgeView.js`

### Step-by-Step Process:
1. **Authentication:** The user logs in and the app checks their role. Only users with `role === "judge"` can access this view.
2. **File Selection:** The Judge selects a PDF/Document using a standard HTML file input.
3. **Pinning to IPFS:** When the Judge clicks "Upload Now", the `uploadFile` function executes.
   - It packages the file into `FormData`.
   - It makes a `POST` request directly to the Pinata Cloud API (`https://api.pinata.cloud/pinning/pinFileToIPFS`).
   - Authentication with Pinata is handled via a secure JWT or API Keys.
4. **Receiving the CID:** Pinata pins the file to the IPFS network and responds with an `IpfsHash`. This is the unique CID. The CID is displayed on the Judge's dashboard.
5. **Selecting a Lawyer:** The Judge selects a lawyer from a predefined list or manually adds a new lawyer's name and email.
6. **Sending the Email:** The Judge clicks "Send CID via Gmail".
   - The `handleSendEmail` function triggers.
   - It dynamically creates a `mailto:` link with the lawyer's email, a subject line, and a pre-formatted body containing the CID.
   - It opens the user's default email client (Gmail) to send the secure CID.

### Key Code Snippet (`JudgeView.js`)
```javascript
// Uploading to Pinata
const uploadFile = async () => {
  const formData = new FormData();
  formData.append('file', file);
  
  const response = await fetch("https://api.pinata.cloud/pinning/pinFileToIPFS", {
    method: 'POST',
    headers: { Authorization: `Bearer ${pinataJWT}` },
    body: formData
  });

  const data = await response.json();
  const newCid = data.IpfsHash; // This is the Content Identifier
  setCid(newCid);
};

// Sharing via Email
const handleSendEmail = () => {
  const body = encodeURIComponent(`Dear Lawyer,\n\nPlease find the IPFS CID for the legal document:\n\nCID: ${cid}\n\nRegards,\nJudge`);
  const mailtoLink = `https://mail.google.com/mail/?view=cm&fs=1&to=${selectedEmail}&su=Legal Document CID&body=${body}`;
  window.open(mailtoLink, "_blank");
};
```

---

## 2. The Lawyer Flow (Retrieval & Viewing)

### Associated File
- `src/pages/LawyerView.js`

### Step-by-Step Process:
1. **Receiving the CID:** The Lawyer checks their email and copies the CID sent by the Judge.
2. **Authentication:** The Lawyer logs into Legaily (with `role === "lawyer"`) and navigates to the Lawyer Dashboard.
3. **Entering the CID:** The Lawyer pastes the unique CID into the search input box.
4. **Fetching from Gateway:** When the Lawyer clicks "View Document", the frontend does not need to query a backend database. Instead, it constructs a URL using a public Pinata IPFS Gateway:
   - `https://gateway.pinata.cloud/ipfs/${cid}`
5. **Rendering:** The app uses an `<iframe>` to embed the document directly into the Lawyer's browser. The document is pulled directly from the decentralized IPFS nodes.

### Key Code Snippet (`LawyerView.js`)
```javascript
// Displaying the IPFS File via Gateway
{cid && (
  <div className="ipfs-viewer">
    <iframe
      src={`https://gateway.pinata.cloud/ipfs/${cid}`}
      width="100%"
      height="600px"
      title="IPFS File"
    />
    
    // Backup link in case iframe is blocked by browser policies
    <a href={`https://gateway.pinata.cloud/ipfs/${cid}`} target="_blank" rel="noopener noreferrer">
      Open Document in New Tab
    </a>
  </div>
)}
```

---

## Why this Architecture?

1. **Zero Backend Storage:** Legaily's backend (Node.js/MongoDB) does not need to store massive PDFs, saving database costs and bandwidth.
2. **Tamper-Proof:** Because CIDs are cryptographic hashes, it is mathematically impossible for the document to be altered after the Judge uploads it without the CID changing. The Lawyer can fully trust the integrity of the evidence.
3. **Decentralization:** The file isn't stored on a single vulnerable server; it is pinned across the IPFS network, ensuring high availability.
