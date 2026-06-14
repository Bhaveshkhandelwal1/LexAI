# Legaily — React Interview Master Document

> **How to use this:** Every section maps directly to real code in the project. Interviewers will ask "show me an example from your project" — every answer here has one ready.

---

## 1. Project Overview (The React Pitch)

Legaily is a **React 19 Single Page Application (SPA)** bootstrapped with **Create React App (CRA)**. It is a legal-tech platform with 8 distinct pages, role-based access control, deep API integration with two backends, and client-side PDF generation.

**Key React concepts used:**
- `useState`, `useEffect`, `useRef` hooks across all pages
- React Router DOM v7 with nested routing and protected routes
- Controlled components and form state management
- Conditional rendering and role-based access
- `AbortController` + `fetch` for async API calls with timeout
- Side-effect cleanup in `useEffect`
- `useNavigate`, `useLocation`, `NavLink` from React Router
- PDF download via `html2pdf.js` and clipboard API
- Prop drilling for user auth state across the component tree

---

## 2. Project Structure

```
src/
├── App.jsx                  ← Root router + auth gate
├── Home.jsx                 ← Authenticated shell with nav + nested routes
├── config/
│   └── api.js               ← Centralized API URL config (env-aware)
├── pages/
│   ├── Login.jsx            ← Login form (controlled, async fetch, localStorage)
│   ├── Signup.jsx           ← Registration form
│   ├── ChatbotPage.js       ← AI chatbot (fetch, useRef auto-scroll, AbortController)
│   ├── DraftPage.js         ← Legal draft generator (multi-step form, html2pdf, diary linking)
│   ├── AdvDiary.jsx         ← Lawyer diary (CRUD, calendar, modals, document linking)
│   ├── JudgeView.js         ← IPFS file upload + lawyer email system
│   ├── DocAI/               ← Document AI sub-pages (OCR, summary, translation, Q&A)
│   └── DocAIPage.jsx        ← Router wrapper for Doc AI
├── components/              ← Shared UI components
├── styles/                  ← CSS files (Navbar.css, JudgeView.css etc.)
└── Assets/                  ← Images (pic.png)
```

---

## 3. Routing Architecture (React Router DOM v7)

### 3.1 Two-Level Routing

The app uses a **two-level nested routing pattern**:

**Level 1 — `App.jsx` (Public Routes)**
```jsx
<Router>
  <AuthTopBar />   {/* Only visible on /login and /signup */}
  <Routes>
    <Route path="/login"          element={<Login onLogin={handleLogin} />} />
    <Route path="/signup"         element={<Signup />} />
    <Route path="/not-authorized" element={<NotAuthorized />} />
    <Route path="/"               element={user ? <Home user={user} /> : <Navigate to="/login" replace />} />
    <Route path="/*"              element={requireAuth(<Home user={user} />)} />
  </Routes>
</Router>
```

**Level 2 — `Home.jsx` (Authenticated Routes)**
```jsx
// Home.jsx acts as a layout component that contains its own <Routes>
<Routes>
  <Route path="/"           element={<LandingContent />} />
  <Route path="/advdiary"   element={<AdvDiary />} />
  <Route path="/query"      element={<ChatbotPage />} />
  <Route path="/docai"      element={<DocAIPage />} />
  <Route path="/drafts"     element={<DraftPage />} />
  <Route path="/judgeview"  element={user?.role === "judge" ? <JudgeView /> : <NotAuthorized />} />
  <Route path="/lawyerview" element={user?.role === "lawyer" ? <LawyerView /> : <NotAuthorized />} />
</Routes>
```

**Why nested routing?** The `Home.jsx` is a persistent layout shell (header + nav). Nesting routes inside it means the header/nav renders once and only the inner content changes on navigation. This is the standard React Router pattern for authenticated layout shells.

### 3.2 Protected Route Pattern

Instead of a dedicated `<ProtectedRoute>` component, the project uses an inline helper function:

```jsx
// App.jsx
const requireAuth = (element) => {
  if (!authChecked) return <LoadingSpinner />;
  return user ? element : <Navigate to="/login" replace />;
};

// Usage
<Route path="/*" element={requireAuth(<Home user={user} />)} />
```

The `authChecked` state prevents a **flash of redirect** on page refresh — it waits until the auth check is complete before deciding to redirect. This is a critical UX detail that interviewers specifically ask about.

### 3.3 `useLocation` for Context-Aware UI

```jsx
// AuthTopBar — only shows on /login and /signup pages
function AuthTopBar() {
  const location = useLocation();
  const showBar = location.pathname === "/login" || location.pathname === "/signup";
  if (!showBar) return null;
  // ...
}
```

`useLocation` returns the current `location` object. The `pathname` property lets us conditionally render components based on the current route, without passing props.

### 3.4 `NavLink` for Active State Navigation

```jsx
// Home.jsx — NavLink auto-applies an "active" CSS class
<NavLink to="/docai" className="nav-link">Doc.AI</NavLink>
```

`NavLink` is React Router's smart `<a>` — it automatically applies an `active` class (from `Navbar.css`) when the current route matches its `to` prop. This gives the selected nav item its highlighted style without any `useState` logic.

---

## 4. Authentication Flow in React

### 4.1 State Architecture

```jsx
// App.jsx
const [user, setUser]           = useState(null);      // auth state
const [authChecked, setAuthChecked] = useState(false); // prevents premature redirects
```

**Why two state variables?**
- `user` — holds the auth data (`{ token, role, username }`)
- `authChecked` — a boolean flag that becomes `true` only after the auth initialization `useEffect` has run

Without `authChecked`, on every page refresh, the user would see a redirect to `/login` for a split second (even if they were already logged in) because `user` starts as `null`.

### 4.2 Auth Initialization (`useEffect`)

```jsx
useEffect(() => {
  setAuthChecked(true); // Signal: "we've checked auth"
}, []); // Runs once on mount
```

The empty `[]` dependency array ensures this runs **exactly once** — after the first render. This is React's equivalent of `componentDidMount`.

### 4.3 Login + localStorage

```jsx
// Login.jsx — handleSubmit
const response = await fetch(API.auth.login, { method: 'POST', ... });
const data = await response.json();

if (response.ok) {
  localStorage.setItem("token",    data.token);
  localStorage.setItem("role",     data.user.role);
  localStorage.setItem("username", data.user.username);

  if (onLogin) onLogin(); // calls App's handleLogin to update state
  navigate("/");
}
```

```jsx
// App.jsx — handleLogin (called by Login as prop callback)
const handleLogin = () => {
  const token    = localStorage.getItem("token");
  const role     = localStorage.getItem("role");
  const username = localStorage.getItem("username");
  if (token && role && username) {
    setUser({ token, role, username }); // update React state
  }
};
```

**Pattern:** The `Login` component does not own auth state. It calls a **prop callback** (`onLogin`) to notify the parent (`App.jsx`) to update its own state. This is the standard **lifting state up** pattern.

### 4.4 Logout

```jsx
// Home.jsx — handleLogout
const handleLogout = () => {
  localStorage.clear();
  navigate("/login");
};
```

`localStorage.clear()` removes all stored auth data. `navigate("/login")` redirects the user. The `user` state in `App` was passed down as a prop — when the page re-renders after navigation, the `requireAuth` guard sees `user` is stale but `localStorage` is empty, effectively logging out.

---

## 5. Hooks in Depth

### 5.1 `useState` — All Patterns Used

**Basic state:**
```jsx
const [input, setInput]   = useState('');   // ChatbotPage
const [loading, setLoading] = useState(false);
const [error, setError]   = useState(null);
```

**Functional update (closure-safe):**
```jsx
// ChatbotPage — appending to messages without stale closure
setMessages((prev) => [...prev, userMsg]);
```
Using `prev => [...prev, newMsg]` instead of `setMessages([...messages, newMsg])` ensures we always operate on the **latest state**, not a stale closure captured when the async function was created. This is critical in `async/await` functions.

**Object state (form data):**
```jsx
// AdvDiary.jsx
const [form, setForm] = useState({
  caseNumber: "", partyName: "", date: "", time: "", ampm: "AM", notes: ""
});

// Update one field without losing others (spread operator)
const handleChange = (e) => {
  setForm(prev => ({ ...prev, [e.target.name]: e.target.value }));
};
```

**Why spread?** React `setState` does **not merge** for `useState` hooks (unlike class components' `this.setState`). Spreading `prev` preserves all existing fields while updating only the changed one.

**Array state:**
```jsx
// AdvDiary.jsx — adding an entry
setEntries(prev => [...prev, { ...newEntry, id: newEntry._id }]);

// Removing an entry
setEntries(prev => prev.filter(e => e.id !== id));

// Updating an entry in place
setEntries(prev => prev.map(en => en.id === editingId ? fmtUpdated : en));
```

These are the three fundamental array state mutations in React: **add** (spread), **remove** (filter), **update** (map).

### 5.2 `useEffect` — All Patterns Used

**One-time mount effect (no deps):**
```jsx
// AdvDiary.jsx — fetch data on mount
useEffect(() => {
  fetchEntries(); // API call on component mount
}, []); // [] = run once
```

**Side-effect with cleanup:**
```jsx
// ChatbotPage.js — inject styles on mount, clean up on unmount
useEffect(() => {
  document.body.style.overflow = 'hidden';
  const style = document.createElement('style');
  document.head.appendChild(style);

  return () => {
    // CLEANUP: runs when component unmounts
    document.body.style.overflow = '';
    document.head.removeChild(style);
  };
}, []);
```

Returning a function from `useEffect` creates a **cleanup function**. This prevents memory leaks and style bleed when the component unmounts. This is the equivalent of `componentWillUnmount` in class components.

**Effect triggered by state change:**
```jsx
// ChatbotPage.js — auto-scroll to bottom when messages change
useEffect(() => {
  bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
}, [messages]); // runs every time `messages` array changes
```

The `[messages]` dependency array means: "re-run this effect whenever `messages` changes." This pattern is used for reactive side effects that should fire in response to state changes.

**Effect with derived state trigger:**
```jsx
// DraftPage.js — scroll to draft preview after generation completes
useEffect(() => {
  if (!isLoading && draftOutput) {
    document.getElementById('draftPreview')?.scrollIntoView({ behavior: 'smooth' });
  }
}, [isLoading, draftOutput]);
```

### 5.3 `useRef`

```jsx
// ChatbotPage.js
const bottomRef = useRef(null);

// JSX — attach the ref to a DOM element
<div ref={bottomRef} />

// Usage in useEffect — access the real DOM node
bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
```

**Why `useRef` instead of `getElementById`?**
- `useRef` gives a direct reference to the DOM node, guaranteed to update with React's render cycle.
- `getElementById` is imperative DOM access that bypasses React's virtual DOM — fragile and not idiomatic.
- `useRef` **does not cause re-renders** when its `.current` value changes (unlike `useState`).

### 5.4 `useNavigate`

```jsx
// Home.jsx
const navigate = useNavigate();

// Programmatic navigation
<button onClick={() => navigate("/docai")}>Start Now</button>

// Navigate and replace history (can't go back)
navigate("/login"); // from handleLogout
```

### 5.5 `useLocation`

```jsx
// App.jsx — inside AuthTopBar
const location = useLocation();
const isAuthPage = location.pathname === "/login" || location.pathname === "/signup";
```

---

## 6. Component Patterns

### 6.1 Controlled Components

Every form input in the project is a **controlled component** — React state drives the input value, and `onChange` updates that state.

```jsx
// Login.jsx
const [identifier, setIdentifier] = useState("");

<input
  type="text"
  value={identifier}         // value = React state
  onChange={(e) => setIdentifier(e.target.value)}  // onChange updates state
/>
```

**Why controlled vs uncontrolled?**
- **Controlled:** React state is the single source of truth. You can validate on every keystroke, format input, and read the value at any time without touching the DOM.
- **Uncontrolled:** Uses `useRef` to read DOM values on submit. Simpler for very basic forms, but harder to validate.

### 6.2 Generic Controlled Form (AdvDiary)

```jsx
// AdvDiary.jsx — single handler for all fields using computed property name
const [form, setForm] = useState({ caseNumber: "", partyName: "", date: "", ... });

const handleChange = (e) => {
  const { name, value } = e.target;
  setForm(prev => ({ ...prev, [name]: value }));
};

// Every input just needs `name` to match the state key
<input name="caseNumber" value={form.caseNumber} onChange={handleChange} />
<input name="partyName"  value={form.partyName}  onChange={handleChange} />
```

`[name]: value` is a computed property name — it uses the input's `name` attribute as the key. This scales to any number of fields with one handler.

### 6.3 Conditional Rendering Patterns

**Short-circuit (`&&`):**
```jsx
// Show badge only if entries exist
{hasEntries && <div className="badge">{count} Entries</div>}
```

**Ternary:**
```jsx
// Show spinner or button text
{isUploading ? "Uploading..." : "Upload Now"}
```

**Role-based route guard:**
```jsx
// Home.jsx — inline route-level access control
<Route
  path="/judgeview"
  element={user?.role === "judge" ? <JudgeView /> : <NotAuthorized />}
/>
```

**Optional chaining + short-circuit:**
```jsx
// ChatbotPage — only scroll if ref is attached
bottomRef.current?.scrollIntoView({ behavior: 'smooth' });

// Home — only show nav link if role matches
{user?.role === "judge" && <NavLink to="/judgeview">Judge View</NavLink>}
```

### 6.4 List Rendering

```jsx
// ChatbotPage — rendering message history
{messages.map((m, i) => (
  <div
    key={i}  // ← key prop is REQUIRED for list items
    style={{
      alignSelf: m.role === 'user' ? 'flex-end' : 'flex-start',
      backgroundColor: m.role === 'user' ? '#ff8c00' : 'white',
    }}
  >
    {m.role === 'assistant'
      ? renderFormattedOutput(m.content, m.type)
      : m.content}
  </div>
))}
```

**About `key`:** React uses the `key` prop to identify which items have changed, been added, or removed — enabling efficient DOM reconciliation. Using index as key (`i`) is acceptable for static or append-only lists (like a chat). For lists where items can be reordered or deleted, use a unique ID (`entry._id`).

### 6.5 Prop Drilling (Auth State)

```
App (owns `user` state)
  └─ Home (receives `user` prop)
      ├─ Nav (uses `user.role` for conditional links)
      └─ JudgeView / LawyerView (routes gated by `user.role`)
```

```jsx
// App.jsx → Home.jsx
<Home user={user} />

// Home.jsx → role-gated routes
element={user?.role === "judge" ? <JudgeView /> : <NotAuthorized />}
```

**Interview note:** This project uses prop drilling. At scale, this would be replaced by **React Context** or **Zustand/Redux** to avoid passing `user` through multiple component layers. This is a common interview discussion point.

---

## 7. Async API Calls and Network Patterns

### 7.1 Basic Fetch Pattern (Login)

```jsx
const handleSubmit = async (e) => {
  e.preventDefault(); // prevent HTML form reload
  try {
    const response = await fetch(API.auth.login, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ identifier, password }),
    });
    const data = await response.json();
    if (response.ok) {
      // success
    } else {
      alert(data.message || "Login failed");
    }
  } catch (error) {
    alert("Network error");
  }
};
```

### 7.2 Fetch with AbortController + Timeout (ChatbotPage)

```jsx
const sendMessage = async () => {
  const controller = new AbortController();
  // Auto-cancel after 2 minutes (LLM can be slow)
  const timeoutId = setTimeout(() => controller.abort(), 120000);

  const res = await fetch(CHAT_API, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ message: text, history, mode: 'detailed' }),
    signal: controller.signal,  // ← attach the abort signal
  });
  clearTimeout(timeoutId);      // cancel timeout on success
};
```

**Why `AbortController`?**
- AI API calls can take 10–30 seconds. If the user navigates away or the timeout fires, we must cancel the in-flight request.
- Without `abort()`, the request continues running in the background (resource leak), and when it resolves, it tries to call `setMessages` on an unmounted component (leads to React warnings).

### 7.3 Axios with Auth Header (DraftPage / AdvDiary)

```jsx
// DraftPage.js — authenticated GET request
const token = localStorage.getItem("token");
const res = await axios.get(`${DIARY_API_URL}/all`, {
  headers: { "Authorization": `Bearer ${token}` }
});
```

**`fetch` vs `axios` in this project:**
- `fetch` is used in `ChatbotPage.js` and `AdvDiary.jsx` — it's the native browser API, no install needed.
- `axios` is used in `DraftPage.js` — provides automatic JSON parsing and a cleaner syntax for large forms.
- Both work. `axios` also does automatic error handling for non-2xx status codes (throws an error, whereas `fetch` only rejects on network failure).

### 7.4 File Upload with `FormData` (JudgeView)

```jsx
const uploadFile = async () => {
  const formData = new FormData();
  formData.append('file', file);
  formData.append('pinataOptions', JSON.stringify({ cidVersion: 1 }));

  const response = await fetch("https://api.pinata.cloud/pinning/pinFileToIPFS", {
    method: 'POST',
    headers: { Authorization: `Bearer ${pinataJWT}` },
    body: formData,  // ← FormData, NOT JSON — no Content-Type header needed
  });
};
```

**Note:** When using `FormData`, do NOT set `Content-Type: application/json`. The browser automatically sets it to `multipart/form-data` with the correct boundary.

### 7.5 Centralized API URL Config

```js
// src/config/api.js
export const DOC_AI_URL  = process.env.REACT_APP_DOC_AI_URL  || "http://localhost:8000";
export const BACKEND_URL = process.env.REACT_APP_BACKEND_URL || "http://localhost:5001";

export const API = {
  chat:  `${DOC_AI_URL}/api/chat`,
  auth: { login: `${BACKEND_URL}/api/auth/login` },
  diary: `${BACKEND_URL}/api/diary`,
};
```

**Why centralize API URLs?**
- Change the backend URL in one place, not in 10 different files.
- `process.env.REACT_APP_*` variables are set in `.env` files. CRA inlines them at **build time**, not runtime. This means the same build artifact can be configured for dev/staging/prod without code changes.

---

## 8. Advanced Patterns

### 8.1 Dynamic Form Rendering (DraftPage)

```jsx
// Config object drives the UI — no duplicated JSX
const fieldMap = {
  'Bail Application': [
    { key: 'court_name', label: 'Court Heading', type: 'text' },
    { key: 'ipc_section', label: 'IPC Section(s)', type: 'text' },
  ],
  'Legal Notice': [
    { key: 'offence_details', label: 'Offence Details', type: 'textarea' },
    { key: 'time_limit', label: 'Time Limit (Days)', type: 'number' },
  ],
  // ...
};

// Render dynamically based on selected template
{fieldMap[selectedTemplate].map((field) => (
  <div key={field.key}>
    {field.type === 'textarea'
      ? <textarea value={formData[field.key] || ''} onChange={...} />
      : <input    type={field.type} value={formData[field.key] || ''} onChange={...} />}
  </div>
))}
```

**Why this pattern?** Adding a new template type only requires updating the config object — no new JSX components needed. This is the **data-driven UI** pattern.

### 8.2 Custom Markdown-to-React Renderer (ChatbotPage)

```jsx
function parseInlineBold(text) {
  const parts = String(text).split(/(\*\*[^*]+\*\*)/g);
  return parts.map((part, i) => {
    const m = part.match(/^\*\*([^*]+)\*\*$/);
    if (m) return <strong key={i}>{m[1]}</strong>;
    return <span key={i}>{part}</span>;
  });
}
```

The AI backend returns text with `**bold**` markdown. Since we don't want to use `dangerouslySetInnerHTML` (XSS risk) or install a full markdown library, this function manually parses inline bold markers and returns safe React elements.

### 8.3 Imperative DOM Manipulation in useEffect

```jsx
// ChatbotPage — inject global CSS to hide scrollbars for this page only
useEffect(() => {
  const style = document.createElement('style');
  style.innerHTML = `html, body { overflow: hidden !important; }`;
  document.head.appendChild(style);
  return () => document.head.removeChild(style); // cleanup on unmount
}, []);
```

Normally you'd use CSS modules or styled-components. But for **page-specific global styles** that must override inherited styles, direct DOM manipulation inside `useEffect` with cleanup is the correct pattern.

### 8.4 Calendar Built in Pure React (AdvDiary)

```jsx
const renderCalendar = () => {
  const days = [];
  const totalDays = daysInMonth(currentMonth, currentYear);
  const firstDay  = getFirstDayOfMonth(currentMonth, currentYear);
  const totalCells = Math.ceil((totalDays + firstDay) / 7) * 7;

  for (let i = 0; i < totalCells; i++) {
    if (i < firstDay || dayCounter > totalDays) {
      days.push(<div key={`empty-${i}`} className="adv-day empty" />);
    } else {
      const todayEntries = getEntriesByDate(dayCounter);
      days.push(
        <div
          key={dayCounter}
          className={`adv-day ${todayEntries.length > 0 ? "has-entries" : ""}`}
          onClick={() => todayEntries.length > 0 && openDialog(todayEntries)}
        >
          <span>{dayCounter}</span>
          {todayEntries.length > 0 && <div className="badge">{todayEntries.length}</div>}
        </div>
      );
      dayCounter++;
    }
  }
  return days;
};
```

A pure-React calendar grid, built without any third-party library. Key insight: `getFirstDayOfMonth` tells us how many empty cells to render before day 1, and `daysInMonth` gives the total days.

**Timezone Bug Fix — Manual date parsing:**
```jsx
// Avoid: new Date("2024-06-07") → May 6 in UTC-5 (timezone shift!)
// Fix: parse manually to stay in local timezone
const parts = entryDateStr.split('-');
const y = parseInt(parts[0], 10);
const m = parseInt(parts[1], 10) - 1;
const d = parseInt(parts[2], 10);
return (d === day && m === currentMonth && y === currentYear);
```

### 8.5 Modal and Overlay Pattern (AdvDiary)

```jsx
{dialogOpen && (
  // Click on overlay closes dialog
  <div className="adv-overlay" onClick={() => setDialogOpen(false)}>
    {/* Click inside dialog does NOT close it */}
    <div className="adv-dialog" onClick={e => e.stopPropagation()}>
      {/* dialog content */}
    </div>
  </div>
)}
```

- **`e.stopPropagation()`** prevents the click event from bubbling up from the dialog to the overlay. Without it, clicking inside the dialog would immediately close it.
- The dialog is conditionally rendered (`{dialogOpen && ...}`). When `dialogOpen` is `false`, the component is unmounted entirely, not just hidden.

### 8.6 Auto-scroll to New Content

```jsx
// ChatbotPage — scroll chat to newest message
const bottomRef = useRef(null);
<div ref={bottomRef} />  {/* empty div at the end of the message list */}

useEffect(() => {
  bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
}, [messages]);
```

```jsx
// DraftPage — scroll to preview after generation
useEffect(() => {
  if (!isLoading && draftOutput) {
    document.getElementById('draftPreview')?.scrollIntoView({ behavior: 'smooth' });
  }
}, [isLoading, draftOutput]);
```

Two approaches to auto-scroll:
1. **`useRef`** — the React way. Directly references a DOM node, works within React's rendering model.
2. **`getElementById`** — imperative DOM access, acceptable for one-off cases like targeting a static element by known ID.

### 8.7 Toast Notification Pattern

```jsx
// AdvDiary — show success toast, auto-hide after 2.5 seconds
const [showPopup, setShowPopup] = useState(false);

const handleSubmit = async () => {
  // ... save entry ...
  setShowPopup(true);
  setTimeout(() => setShowPopup(false), 2500);
};

// JSX — render only when showPopup is true
{showPopup && <div className="adv-toast">✓ Entry successfully saved!</div>}
```

### 8.8 PDF Download (Client-Side)

```jsx
// DraftPage.js
import html2pdf from 'html2pdf.js';

const downloadPDF = () => {
  const element = document.getElementById('draftContent'); // the div with legal paper
  const opt = {
    margin: [1, 1, 1, 1.1],
    filename: `${selectedTemplate}_Draft.pdf`,
    html2canvas: { scale: 2, useCORS: true },
    jsPDF: { unit: 'in', format: 'legal', orientation: 'portrait' }
  };
  html2pdf().set(opt).from(element).save();
};
```

`html2pdf.js` takes a real DOM element, renders it to canvas via `html2canvas`, then converts to a PDF via `jsPDF`. Everything runs in the browser — no server call needed. This is a **fully client-side PDF generation** pipeline.

---

## 9. State Management Architecture

The project does **not** use Redux or Context API. State is managed with `useState` + prop drilling.

### State Distribution

| Component | State Owned | Description |
|---|---|---|
| `App.jsx` | `user`, `authChecked` | Global auth state — the only truly "global" state |
| `ChatbotPage.js` | `messages`, `input`, `loading`, `error` | Chat-local state |
| `DraftPage.js` | `selectedTemplate`, `formData`, `draftOutput`, `diaryEntries`, `isLoading` | Draft-local state |
| `AdvDiary.jsx` | `form`, `entries`, `showPopup`, `dialogOpen`, `editingId`, `currentMonth`, `currentYear` | Diary-local state |
| `JudgeView.js` | `file`, `cid`, `walletAddress`, `lawyers`, `isUploading` | Judge-local state |

### Why No Context / Redux?

The app only has **one piece of truly global state**: `user` (auth). It's passed to `Home` as a prop and used for route-level gating. At this project scale, adding Redux or Context would be over-engineering. If the project grew to share state like `diaryEntries` across multiple pages (e.g., `DraftPage` linking to `AdvDiary`), Context or Zustand would be appropriate.

---

## 10. React Interview Questions — With Legaily Answers

---

**Q: What is the difference between `useState` and `useRef`?**

> `useState` triggers a re-render when updated. `useRef` holds a mutable value that persists across renders but does NOT cause re-renders. In `ChatbotPage`, I use `useRef` to hold a reference to the bottom of the chat — I only need to call `.scrollIntoView()` on it, not render it. Using `useState` would cause an unnecessary re-render every scroll.

---

**Q: Why do you pass `[]` as the dependency array to `useEffect`?**

> An empty array means the effect runs **once after the first render** — equivalent to `componentDidMount`. In `AdvDiary`, I use `useEffect(() => { fetchEntries(); }, [])` to load diary entries only when the component mounts, not on every render.

---

**Q: What is the risk of not cleaning up effects?**

> In `ChatbotPage`, I inject a `<style>` tag into `document.head`. If I don't remove it when the component unmounts, the styles leak and affect the entire app even when the user navigates away. The cleanup function (`return () => { document.head.removeChild(style); }`) prevents this.

---

**Q: What is the key prop and why is it important?**

> React uses `key` to identify items in a list during reconciliation (diffing). If keys are stable and unique, React can efficiently update only the changed item. In `AdvDiary`, diary entries use `entry.id` (MongoDB `_id`) as the key — this ensures React correctly identifies which entry to update or remove when the list changes.

---

**Q: What is prop drilling? How did you handle it?**

> Prop drilling is passing props through multiple component levels to reach a deeply nested component. In this project, `user` is passed from `App` → `Home` → route elements. At this scale it's acceptable. If the app grew, I'd use React Context (`createContext` + `useContext`) to make `user` available anywhere without explicit prop passing.

---

**Q: What is a controlled component?**

> A controlled component has its value driven by React state. Every `<input>` in `Login.jsx` has `value={identifier}` and `onChange={(e) => setIdentifier(e.target.value)}`. React is the single source of truth for the form value, which enables validation and formatting on every keystroke.

---

**Q: How do you prevent an async API call from updating state on an unmounted component?**

> In `ChatbotPage`, I use `AbortController` with a 120-second timeout. If the user navigates away before the AI responds, `controller.abort()` cancels the in-flight `fetch`. The `catch` block handles the `AbortError`, preventing any `setMessages` call on the now-unmounted component.

---

**Q: Why do you use `setMessages(prev => [...prev, newMsg])` instead of `setMessages([...messages, newMsg])`?**

> In async functions, `messages` is captured by closure at the time the function was defined. If multiple messages arrive or state updates happen between the closure capture and resolution, `messages` may be stale. Using the functional update form (`prev => ...`) guarantees we always operate on the most recent state, avoiding lost messages.

---

**Q: What is `e.stopPropagation()` and where did you use it?**

> It prevents an event from bubbling up to parent elements. In `AdvDiary`, clicking inside the diary dialog would trigger the overlay's `onClick` (which closes the dialog) if I didn't call `e.stopPropagation()` on the dialog. The dialog intercepts the click and stops it from reaching the overlay.

---

**Q: How does role-based access work in your app?**

> At the route level in `Home.jsx`, I render either the actual component or `<NotAuthorized />` based on `user.role`:
> ```jsx
> element={user?.role === "judge" ? <JudgeView /> : <NotAuthorized />}
> ```
> The navbar also conditionally renders links based on role. The JWT token sent with every API request is validated server-side — so the frontend guard is UI-only; the real security happens on the backend.

---

**Q: How do you download a PDF on the client side?**

> I use `html2pdf.js`. I target the div containing the legal draft using `document.getElementById('draftContent')`, pass it to `html2pdf().from(element).save()`, and it converts the HTML+CSS to a PDF in the browser — no server required.

---

## 11. Tech Stack Versions

| Library | Version | Used For |
|---|---|---|
| React | 19.1.0 | Core UI library |
| React DOM | 19.1.0 | DOM rendering |
| React Router DOM | 7.6.0 | Routing and navigation |
| Axios | 1.9.0 | HTTP client (DraftPage) |
| react-hook-form | 7.56.4 | (Available — not heavily used) |
| html2pdf.js | 0.10.3 | Client-side PDF generation |
| ethers | 6.14.1 | Ethereum/MetaMask integration |
| react-pdf | 9.2.1 | PDF viewing in browser |
| pdfjs-dist | 3.11.174 | PDF.js engine |
| react-scripts | 5.0.1 | CRA build tooling |
