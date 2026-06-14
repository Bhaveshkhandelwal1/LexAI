# Advocate Diary Flow

This document details the flow of the **Advocate Diary**, a core case-management module in Legaily that allows lawyers to schedule hearings, manage case notes, and link AI-generated legal documents directly to specific cases.

## Overview
The Advocate Diary replaces a traditional lawyer's physical diary. It provides a calendar-based interface to manage court dates and acts as a central hub where AI outputs (Summaries, Translations, Drafts) can be securely attached and viewed later.

---

## 1. Creating a Diary Entry

### Associated File
- `src/pages/AdvDiary.jsx`
- Backend: `diaryController.js` (assumed based on standard REST routing)

### Step-by-Step Process:
1. **Authentication:** The lawyer accesses the `/advdiary` route. The component loads and verifies the user's JWT token.
2. **Form Input:** The lawyer fills out the "Diary Entry" form:
   - Case Number (e.g., `CR-2023-104`)
   - Party Name
   - Date & Time
   - Notes (Hearing details, next steps)
3. **Saving to Database:** On form submit, `handleSubmit` is called.
   - It makes a `POST` request to `${API_BASE}/create` with the form payload and JWT token.
   - The backend saves this entry into MongoDB associated with the lawyer's user ID.
4. **UI Update:** The UI updates instantly. A success toast appears, and the calendar updates to show an indicator dot on that specific date.

### Key Code Snippet (`AdvDiary.jsx`)
```javascript
const handleSubmit = async (e) => {
  e.preventDefault();
  const token = localStorage.getItem("token");
  
  const res = await fetch(`${API_BASE}/create`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "Authorization": `Bearer ${token}`,
    },
    body: JSON.stringify(form)
  });
  
  const newEntry = await res.json();
  setEntries((prev) => [...prev, { ...newEntry, id: newEntry._id }]);
};
```

---

## 2. Viewing the Calendar & Entries

### Step-by-Step Process:
1. **Initialization:** On component load, `fetchEntries()` makes a `GET` request to `/all` to pull every diary entry for the logged-in lawyer.
2. **Rendering Calendar:** The `renderCalendar()` function maps the current month's days to a grid.
3. **Badges:** The function `getEntriesByDate(day)` checks if any fetched entries match the current grid day. If they do, it renders an `adv-entry-badge` showing the number of entries for that day.
4. **Clicking a Day:** Clicking a date on the calendar opens a dialog (`dialogOpen`) that lists all cases scheduled for that day.

---

## 3. The Integration: Linking AI Documents

The real power of the Diary is its integration with the AI tools (Summarizer, Translator, Drafter). Lawyers don't have to copy-paste AI outputs; they can link them directly to a case.

### Associated Files
- `src/pages/DraftPage.js`
- `src/pages/DocAI/src/App.js`

### Step-by-Step Process:
1. **Fetching Cases in AI Tools:** When a lawyer opens the Draft Generator or the Document Summarizer, the app quietly fetches their diary entries in the background using `fetchDiaryEntries()`.
2. **Dropdown Selection:** After generating an AI draft or summary, a dropdown appears labeled: `"-- Save to Diary Entry --"`. The lawyer selects the specific case (e.g., *Sharma vs. State*).
3. **Linking API Call:** When the lawyer clicks "Link Document", the frontend makes a `POST` request to `${DIARY_API_URL}/${selectedEntryId}/link-document`.
   - The payload contains the `title`, the `type` (e.g., `AI_GENERATED`, `SUMMARY`), and the raw text `content` of the AI output.
   - The backend pushes this document into the `linkedDocuments` array of that specific Diary Entry.
4. **Viewing the Linked Document:** Back in the `AdvDiary.jsx` calendar, when the lawyer clicks that day's entry, they see the "Linked Documents" section. Clicking the document opens a beautiful `<iframe>` style modal to read the saved AI output.

### Key Code Snippet (Linking from `DraftPage.js`)
```javascript
const saveToDiary = async () => {
  const payload = {
    title: `${selectedTemplate} - Auto Generated`,
    type: 'AI_GENERATED',
    content: draftOutput
  };

  await axios.post(`${DIARY_API_URL}/${selectedEntryId}/link-document`, payload, {
    headers: { "Authorization": `Bearer ${token}` }
  });
  alert("Success! Document saved to your Diary Entry.");
};
```

### Key Code Snippet (Viewing in `AdvDiary.jsx`)
```javascript
{entry.linkedDocuments && entry.linkedDocuments.length > 0 && (
  <div className="linked-documents-section">
    <strong>Linked Documents</strong>
    {entry.linkedDocuments.map(doc => (
      <div key={doc._id} onClick={() => setViewingDoc(doc)}>
        <span>📄 {doc.title}</span>
      </div>
    ))}
  </div>
)}
```

---

## Why this Flow Matters
- **Workflow Continuity:** A lawyer can upload a 50-page PDF, get an AI summary, and attach it directly to tomorrow's hearing date in 3 clicks.
- **Organization:** Prevents the loss of valuable AI outputs by organizing them strictly by Case/Date rather than leaving them in a temporary chat window.
