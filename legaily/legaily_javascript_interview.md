# Legaily — JavaScript Interview Master Document

> **How to use this:** Every concept is tied to real code across the project — both the React frontend (`src/`) and the Node.js backend (`legailybackend/`). Interviewers test JavaScript fundamentals through your project examples. Know every section cold.

---

## 1. Overview — JavaScript in This Project

Legaily uses JavaScript in **two runtimes**:

| Runtime | Where | What runs |
|---|---|---|
| **Browser (V8)** | React SPA (`src/`) | UI logic, fetch calls, DOM manipulation, localStorage |
| **Node.js (V8)** | Express backend (`legailybackend/`) | Server-side routing, JWT, bcrypt, MongoDB queries |

Both use the same V8 engine, so the same core JS concepts apply — but with different global objects (`window` vs `global`) and module systems (ES Modules vs CommonJS).

---

## 2. `var`, `let`, `const` — Scope and Hoisting

### Used throughout the project:

```js
// server.js — const for things that never change
const express  = require('express');
const mongoose = require('mongoose');
const PORT     = 5001;

// authRoutes.js — let for reassignable variables
let user = null;
for (const candidate of matchingCandidates) {
  const ok = await bcrypt.compare(password, candidate.password);
  if (ok) { user = candidate; break; }
}
```

**`var`:** Function-scoped, hoisted to the top of its function with value `undefined`. The entire project uses `const`/`let` instead.

**`let`:** Block-scoped (`{}`). Can be reassigned but not re-declared. **Not hoisted** with a value — accessing before declaration throws a `ReferenceError` (the "Temporal Dead Zone").

**`const`:** Block-scoped. Must be initialized on declaration. Cannot be reassigned — but the object/array it points to **can be mutated**:
```js
const colors = ['orange'];
colors.push('red');  // ✅ works — mutating the array, not the binding
colors = [];          // ❌ TypeError — cannot reassign const
```

### Hoisting

```js
// Function declarations are hoisted fully
greet(); // ✅ works
function greet() { console.log("Hello"); }

// Function expressions are NOT hoisted
greet(); // ❌ TypeError: greet is not a function
const greet = () => console.log("Hello");
```

---

## 3. Arrow Functions vs Regular Functions

The project uses **arrow functions** everywhere in the frontend and backend:

```js
// Arrow functions — concise, lexical `this`
const handleChange = (e) => {
  setForm(prev => ({ ...prev, [e.target.name]: e.target.value }));
};

// Array methods with arrow callbacks
const matchingCandidates = candidates.filter((u) => {
  return emailValue === normalizedLoginId || usernameValue === normalizedLoginId;
});
```

**Key difference — `this` binding:**

| | Regular Function | Arrow Function |
|---|---|---|
| `this` | Determined at call time (dynamic) | Inherited from enclosing lexical scope (static) |
| `arguments` | Has `arguments` object | No `arguments` object |
| `new` | Can be used as constructor | ❌ Cannot be constructor |

**Why Mongoose pre-save hook uses regular function:**
```js
// models/User.js
userSchema.pre('save', async function (next) {
  // `this` = the Mongoose document being saved
  if (!this.isModified('password')) return next();
  this.password = await bcrypt.hash(this.password, salt);
});
```
If an arrow function were used here, `this` would be `undefined` (or the module's global scope) — not the Mongoose document. Arrow functions do **not** have their own `this`, so they can't be used when `this` is dynamically bound by the caller (Mongoose sets `this` to the document before calling the hook).

---

## 4. Closures

A **closure** is a function that retains access to its outer scope's variables even after the outer function has returned.

### Example 1 — React `useState` functional update (closure over stale state)

```js
// ChatbotPage.js — CORRECT: functional update avoids stale closure
setMessages((prev) => [...prev, newMsg]);

// WRONG — stale closure problem:
setMessages([...messages, newMsg]);
// `messages` is captured at the time sendMessage() was called.
// If sendMessage() is called twice rapidly, the second call might
// use the `messages` value from BEFORE the first update was applied.
```

**Why this is a closure problem:** `sendMessage` is an `async` function. By the time the `fetch` resolves (seconds later), the `messages` variable it captured in its closure may be stale. Using the functional updater `(prev) => [...]` always gets the **current** state, not the stale closure value.

### Example 2 — `setTimeout` in toast notifications (closure over state setter)

```js
// AdvDiary.jsx
setShowPopup(true);
setTimeout(() => setShowPopup(false), 2500);
// The setTimeout callback is a closure that "closes over" setShowPopup.
// Even 2.5 seconds later, it still has access to setShowPopup.
```

### Example 3 — Module pattern in Node.js

```js
// authMiddleware.js — the returned middleware is a closure over `jwt`
const jwt = require('jsonwebtoken');

const authMiddleware = (req, res, next) => {
  // `jwt` is in the outer scope — captured by closure
  const decoded = jwt.verify(formattedToken, process.env.JWT_SECRET);
  req.user = decoded;
  next();
};
```

---

## 5. Async JavaScript — Callbacks, Promises, and `async/await`

### 5.1 The Problem — Asynchronous I/O

JavaScript is single-threaded. When it makes a network call (`fetch`, MongoDB query), it **cannot block** the thread waiting for the response — that would freeze the entire app. Instead, async operations are handled via the **Event Loop**.

```
Call Stack       Web APIs          Task Queue
─────────────    ─────────────     ─────────────
fetch()     →    HTTP request
                 (waits 500ms)  →  .then() callback  →  runs when stack is empty
```

### 5.2 Callbacks (Old Pattern — Not Used in This Project)

```js
// Old Node.js callback style
mongoose.connect(uri, function(err) {
  if (err) { console.error(err); return; }
  console.log("connected");
  // All subsequent code must be nested here — "callback hell"
});
```

### 5.3 Promises

A Promise represents a value that will be available in the future. It has three states: **pending**, **fulfilled**, **rejected**.

```js
// server.js — Promise chain style
mongoose.connect(mongoUri)
  .then(() => console.log("✅ MongoDB connected"))
  .catch(err => console.error('❌ MongoDB connection error:', err));
```

```js
// Creating a Promise manually
const delay = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
```

**Promise static methods used in the project:**

```js
// translator.py equivalent in JS — ThreadPoolExecutor = Promise.all
// (Conceptually, the translation service uses parallel execution)
// The JS equivalent would be:
const results = await Promise.all([
  translateChunk(chunk1, lang),
  translateChunk(chunk2, lang),
  translateChunk(chunk3, lang),
]);
// All 3 run in parallel; Promise.all resolves when ALL complete
```

### 5.4 `async/await` — Used Throughout

`async/await` is syntactic sugar over Promises. An `async` function always returns a Promise. `await` pauses execution inside the function until the Promise resolves.

```js
// authRoutes.js — async/await with try/catch
router.post('/register', async (req, res) => {
  try {
    const existingUser = await User.findOne({ email });  // wait for DB
    if (existingUser) return res.status(400).json({ message: 'Email already registered' });

    const user = new User({ username, email, password });
    await user.save();                                   // wait for DB write

    res.status(201).json({ message: 'User registered successfully' });
  } catch (err) {
    res.status(500).json({ message: 'Registration failed', error: err.message });
  }
});
```

**`async/await` vs `.then()`:**
```js
// Same operation — two styles
// Promise chain
fetch(url).then(res => res.json()).then(data => setData(data)).catch(console.error);

// async/await
const res  = await fetch(url);
const data = await res.json();
setData(data);
```
`async/await` is preferred for sequential operations — each `await` clearly shows the order. `.then()` chains become hard to read with multiple sequential steps.

---

## 6. `fetch` API — Deep Dive

Used across every page in the frontend.

### 6.1 Basic Fetch Pattern

```js
// Login.jsx
const response = await fetch(API.auth.login, {
  method:  "POST",
  headers: { "Content-Type": "application/json" },
  body:    JSON.stringify({ identifier, password }),
});
const data = await response.json();
```

**Critical:** `fetch` only **rejects its Promise on network failure** (no internet, CORS blocked). A `404` or `500` response does NOT throw — you must manually check `response.ok` or `response.status`.

```js
// Always check response.ok
if (!response.ok) {
  throw new Error(`HTTP error: ${response.status}`);
}
```

### 6.2 Fetch with AbortController — Used in ChatbotPage.js

```js
// ChatbotPage.js — cancel fetch after 2 minutes (AI can be slow)
const controller = new AbortController();
const timeoutId  = setTimeout(() => controller.abort(), 120000);

const res = await fetch(CHAT_API, {
  method:  'POST',
  headers: { 'Content-Type': 'application/json' },
  body:    JSON.stringify({ message: text, history, mode: 'detailed' }),
  signal:  controller.signal,   // ← link the abort signal to the fetch
});
clearTimeout(timeoutId);  // ← cancel timeout on success
```

**How `AbortController` works:**
- `new AbortController()` creates a controller with a `.signal` property.
- Passing `signal` to `fetch` links them.
- When `controller.abort()` is called, the fetch Promise rejects with an `AbortError`.
- The `catch` block handles it.
- Without aborting, the in-flight request continues running in the browser's network stack even if the JavaScript code has moved on — wasting resources and potentially calling `setState` on an unmounted component.

### 6.3 File Upload with FormData — JudgeView.js

```js
// JudgeView.js — upload to IPFS via Pinata
const formData = new FormData();
formData.append('file', file);          // file = File object from <input type="file">
formData.append('pinataOptions', JSON.stringify({ cidVersion: 1 }));

const response = await fetch("https://api.pinata.cloud/pinning/pinFileToIPFS", {
  method:  'POST',
  headers: { Authorization: `Bearer ${pinataJWT}` },
  body:    formData,   // ← FormData, NOT JSON
  // ❗ Do NOT set Content-Type header — browser sets it automatically
  //    with the correct multipart/form-data boundary
});
```

**Why no `Content-Type` header with `FormData`?** The browser must set `Content-Type: multipart/form-data; boundary=----WebKitFormBoundary...`. The `boundary` value is auto-generated to separate form fields. If you manually set `Content-Type: multipart/form-data` without the boundary, the server can't parse the body.

---

## 7. ES6+ Features

### 7.1 Destructuring

**Array destructuring:**
```js
// React hooks — convention
const [messages, setMessages] = useState([]);
const [loading,  setLoading]  = useState(false);
```

**Object destructuring:**
```js
// authRoutes.js
const { username, email, password, role } = req.body;
const { name, value } = e.target;   // AdvDiary.jsx

// With rename and default
const loginId = (identifier || email || username || '').trim();
```

**Nested destructuring:**
```js
// DiaryEntry fields
const { partyName, date, notes, linkedDocuments } = entry;
```

### 7.2 Spread Operator (`...`)

**Spreading arrays:**
```js
// ChatbotPage.js — append to message array immutably
setMessages(prev => [...prev, newMsg]);

// AdvDiary.jsx — spread existing state, update one field
setForm(prev => ({ ...prev, [name]: value }));
```

**Spreading objects:**
```js
// diaryRoutes.js — spread req.body then override userId
const newEntry = new DiaryEntry({
  ...req.body,          // all user-provided fields
  userId: req.user.id   // server-controlled override
});
```

**Spreading function arguments (Rest parameters):**
```js
// Express router callback
const authMiddleware = (req, res, next) => { ... };

// Or with rest params:
function log(message, ...details) {
  console.log(message, details.join(', '));
}
```

### 7.3 Template Literals

```js
// authRoutes.js — multi-variable string
console.log(`📎 MongoDB URI: user="${parsed[1]}" → host "${parsed[2]}" / db "${parsed[3]}"`);

// authMiddleware.js — dynamic JWT error message (implicit via JSON)
res.status(401).json({ message: 'Token is not valid' });

// api.js — dynamic URL construction
export const DOC_AI_URL = `http://localhost:${PORT}`;
export const API = {
  chat: `${DOC_AI_URL}/api/chat`,
  auth: { login: `${BACKEND_URL}/api/auth/login` },
};
```

### 7.4 Optional Chaining (`?.`)

```js
// ChatbotPage.js — safe DOM access (null check before calling method)
bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
// If bottomRef.current is null, returns undefined instead of throwing TypeError

// App.jsx — safe property access on potentially null user
user?.role === "judge"
// Same as: user && user.role === "judge"

// diaryRoutes.js equivalent: response.data?.result
const reply = data.reply ?? 'No response.';
```

### 7.5 Nullish Coalescing (`??`)

```js
// ChatbotPage.js
const reply   = data.reply ?? 'No response.';  // use 'No response.' only if null/undefined
const resType = data.type  ?? 'raw';

// Different from || :
// || uses right side if left is ANY falsy value (0, '', false, null, undefined)
// ?? uses right side ONLY if left is null or undefined
const count = 0 || 5;   // → 5 (0 is falsy)
const count = 0 ?? 5;   // → 0 (0 is not null/undefined)
```

### 7.6 Computed Property Names

```js
// AdvDiary.jsx — dynamic form state key from input's name attribute
const handleChange = (e) => {
  const { name, value } = e.target;
  setForm(prev => ({
    ...prev,
    [name]: value   // ← computed property: name might be "caseNumber", "partyName", etc.
  }));
};
```

`[name]` evaluates `name` as a variable and uses its value as the property key. Without this, you'd need an if/else chain for every field.

### 7.7 Short-Circuit Evaluation

```js
// React conditional rendering
{hasEntries && <div className="badge">{count}</div>}
// If hasEntries is false → short-circuits, returns false (React renders nothing)
// If hasEntries is true → evaluates right side, renders the div

// App.jsx
const loginId = (identifier || email || username || '').trim();
// Returns first truthy value, or '' as final fallback
```

### 7.8 Logical Assignment (Optional — for context)

Related operators you might be asked about:
```js
x ||= y   // x = x || y  — assign if x is falsy
x &&= y   // x = x && y  — assign if x is truthy
x ??= y   // x = x ?? y  — assign if x is null/undefined
```

---

## 8. Array Methods — Heavily Used

### 8.1 `.map()` — Transform every element

```js
// ChatbotPage.js — transform messages array into JSX elements
{messages.map((m, i) => (
  <div key={i} style={{ alignSelf: m.role === 'user' ? 'flex-end' : 'flex-start' }}>
    {m.role === 'assistant' ? renderFormattedOutput(m.content, m.type) : m.content}
  </div>
))}

// authRoutes.js — transform candidate array for matching
const candidates = await User.find({...}).limit(10);
// (used with .filter() in the next step)

// diaryRoutes.js — update one item in array, keep rest unchanged
setEntries(prev => prev.map(en => en.id === editingId ? fmtUpdated : en));
```

**`.map()` always returns a new array of the same length.** Never mutates the original.

### 8.2 `.filter()` — Select elements matching a condition

```js
// AdvDiary.jsx — remove deleted entry from state
setEntries(prev => prev.filter(e => e.id !== id));

// authRoutes.js — narrow down login candidates
const matchingCandidates = candidates.filter(u => {
  const emailValue    = String(u.email || '').trim().toLowerCase();
  const usernameValue = String(u.username || '').trim().toLowerCase();
  return (
    emailValue    === normalizedLoginId ||
    usernameValue === normalizedLoginId
  );
});

// diaryRoutes.js — remove a linked document from embedded array
entry.linkedDocuments = entry.linkedDocuments.filter(
  doc => doc._id.toString() !== req.params.docId
);
```

**`.filter()` returns a new array** with only elements for which the callback returns truthy.

### 8.3 `.find()` — Get first matching element

```js
// DraftPage.js — find a diary entry by ID
const target = diaryEntries.find(entry => entry._id === selectedEntryId);
// Returns the first match, or undefined if not found

// Difference from filter:
// .filter() returns an ARRAY of all matches
// .find()   returns the FIRST match (or undefined)
```

### 8.4 `.forEach()` — Iterate without returning

```js
// Not explicitly used, but conceptually:
// diaryRoutes uses for...of instead (which is preferred for async)
for (const candidate of matchingCandidates) {
  const ok = await bcrypt.compare(password, candidate.password);
  if (ok) { user = candidate; break; }
}
// ❗ forEach does NOT work with await — you can't await inside forEach callbacks
```

**Why `for...of` instead of `forEach` for async:**
```js
// BROKEN — await inside forEach doesn't wait for each iteration
candidates.forEach(async (c) => {
  const ok = await bcrypt.compare(...);  // these all fire in parallel, not sequential
});

// CORRECT — for...of with await runs sequentially
for (const c of candidates) {
  const ok = await bcrypt.compare(...);  // waits for each one
  if (ok) break;
}
```

### 8.5 `.some()` and `.every()`

```js
// Not explicitly used, but these are interview staples
// .some() returns true if ANY element passes the test
const hasLawyer = lawyers.some(l => l.email === selectedEmail);

// .every() returns true if ALL elements pass the test
const allValid = formFields.every(field => field.value.trim() !== '');
```

### 8.6 `.reduce()`

```js
// Not directly used, but canonical JS knowledge:
// Count entries per day
const entriesByDay = entries.reduce((acc, entry) => {
  const day = entry.date.split('T')[0];
  acc[day] = (acc[day] || 0) + 1;
  return acc;
}, {});
// { "2024-06-07": 3, "2024-06-08": 1 }
```

---

## 9. Object Patterns

### 9.1 Property Shorthand

```js
// When variable name matches property name
const username = "john";
const email    = "john@example.com";

// Shorthand
const user = { username, email };
// Equivalent to: { username: username, email: email }
```

### 9.2 Object Methods and `this`

```js
// User.js — instance method on Mongoose schema
userSchema.methods.comparePassword = async function (enteredPassword) {
  return await bcrypt.compare(enteredPassword, this.password);
  // `this` = the specific User document instance
};

// Called as:
const isMatch = await user.comparePassword(rawPassword);
```

### 9.3 `Object.assign()`

```js
// diaryRoutes.js — merge req.body into existing Mongoose document
Object.assign(entry, req.body);
// Copies all enumerable own properties from req.body onto entry
// Mutates `entry` in place (unlike spread which creates a new object)
```

**Spread vs `Object.assign()`:**
```js
// Spread — creates NEW object (immutable update)
const newObj = { ...existing, name: 'updated' };

// Object.assign — MUTATES target object
Object.assign(existing, { name: 'updated' });  // existing is changed
```

---

## 10. Regular Expressions (RegEx)

Used extensively for security and parsing.

### 10.1 Login Identifier Regex — authRoutes.js

```js
function escapeRegex(value) {
  // Escape all special regex characters in user input
  return value.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
  // $& = the matched substring itself
}

// Build safe case-insensitive exact-match regex
const safeExactRegex = new RegExp(`^\\s*${escapeRegex(loginId)}\\s*$`, 'i');
// ^ = start of string
// \\s* = zero or more whitespace (trim effect)
// loginId = escaped literal input
// $ = end of string
// i flag = case-insensitive
```

**Why escape user input before using in RegEx?** A user could enter `a.b@gmail.com`. The `.` in a regex means "any character". Without escaping, `a.b` would match `aXb`, `a1b`, etc. `escapeRegex` turns `.` into `\.` — a literal dot.

### 10.2 MongoDB URI Validation — server.js

```js
// Extract username, host, database from the connection string
const parsed = mongoUri.match(
  /^mongodb\+srv:\/\/([^:]+):[^@]+@([^/?]+)\/([^?]+)/
);
// Group 1: ([^:]+)  = username (everything before first :)
// [^@]+             = password (skipped — not captured)
// Group 2: ([^/?]+) = hostname
// Group 3: ([^?]+)  = database name
```

### 10.3 String Split with RegEx — parseInlineBold

```js
// ChatbotPage.js — split on **bold** markdown markers
function parseInlineBold(text) {
  const parts = String(text).split(/(\*\*[^*]+\*\*)/g);
  // (\*\*[^*]+\*\*) = captured group:
  //   \*\* = two literal asterisks
  //   [^*]+ = one or more non-asterisk chars
  //   \*\* = two literal asterisks
  // The () around the group means the delimiter IS included in the result array
  return parts.map((part, i) => {
    const m = part.match(/^\*\*([^*]+)\*\*$/);
    if (m) return <strong key={i}>{m[1]}</strong>;  // m[1] = captured content
    return <span key={i}>{part}</span>;
  });
}
```

**`split` with a capturing group:** Normally, `"a-b-c".split('-')` → `['a','b','c']` (delimiter excluded). With a capturing group, `"a-b-c".split(/(-)/)` → `['a','-','b','-','c']` (delimiter included). This lets us split on bold markers while keeping the markers in the array so we can identify them.

### 10.4 Intent Detection — routes.py (equivalent concept)

```js
// The Python SLRE routes.py regex logic — equivalent JS:
const useSlre = Boolean(
  sectionNumber
  || /\b(ipc|bns|bnss|bsa|section|sec\.?)\b/i.test(msg)
  || /\b(murder|theft|bail|fir|rape|cheat|fraud|assault)\b/i.test(msg)
);
// \b = word boundary — ensures "ipc" doesn't match "topic"
// i flag = case insensitive
// .test() returns true/false
```

---

## 11. JSON

### 11.1 `JSON.stringify()` and `JSON.parse()`

```js
// Convert JS object → JSON string (for sending in fetch body)
body: JSON.stringify({ message: text, history, mode: 'detailed' })

// Convert JSON string → JS object (from fetch response)
const data = await response.json(); // shorthand for JSON.parse(responseText)

// Manual parse:
const data = JSON.parse(responseText);

// With FormData (special case) — JSON used inside form field
formData.append('pinataOptions', JSON.stringify({ cidVersion: 1 }));
```

**`JSON.stringify` gotchas:**
```js
JSON.stringify(undefined)  // → undefined (not a string — omitted from objects)
JSON.stringify(null)       // → "null"
JSON.stringify(NaN)        // → "null"
JSON.stringify({ a: function() {} })  // → {} (functions are omitted)
```

---

## 12. `localStorage` — Browser Storage API

```js
// Login.jsx — store auth data after login
localStorage.setItem("token",    data.token);
localStorage.setItem("role",     data.user.role);
localStorage.setItem("username", data.user.username);

// App.jsx — read auth data to restore session
const token    = localStorage.getItem("token");
const role     = localStorage.getItem("role");
const username = localStorage.getItem("username");

// Home.jsx — clear all on logout
localStorage.clear();

// AdvDiary.jsx — read token for API calls
const token = localStorage.getItem("token");
if (!token) return; // guard: not logged in
```

**localStorage characteristics:**
- Stores **strings only** — use `JSON.stringify`/`JSON.parse` for objects.
- **Synchronous** — blocks the JS thread (but data is small so negligible).
- **Persists across browser sessions** (unlike `sessionStorage` which clears on tab close).
- **5–10MB limit** — not for large data.
- **Not secure for sensitive tokens** in high-security apps (XSS can read it). For this project, it's acceptable given the threat model.

---

## 13. DOM Manipulation

### 13.1 Creating and Injecting Elements

```js
// ChatbotPage.js — inject a <style> tag to hide scrollbars globally
const style = document.createElement('style');
style.innerHTML = `html, body { overflow: hidden !important; }`;
document.head.appendChild(style);

// Cleanup — remove it when component unmounts
return () => document.head.removeChild(style);
```

### 13.2 Querying Elements

```js
// DraftPage.js — target element by ID for html2pdf
const element = document.getElementById('draftContent');
html2pdf().set(opt).from(element).save();

// DraftPage.js — scroll to preview
document.getElementById('draftPreview')?.scrollIntoView({ behavior: 'smooth' });
```

### 13.3 Body Style Manipulation

```js
// Multiple pages — adjust body styles per-page
document.body.style.margin   = '0';
document.body.style.overflow = 'hidden';
document.body.style.backgroundColor = '#fff8f0';

// Cleanup on unmount
return () => {
  document.body.style.overflow = '';
  document.body.style.backgroundColor = '';
};
```

---

## 14. Event Handling

### 14.1 `preventDefault()`

```js
// Login.jsx — stop HTML form's default page reload
const handleSubmit = async (e) => {
  e.preventDefault();   // ← without this, the page would reload on form submit
  // ... async login logic
};
```

### 14.2 `stopPropagation()`

```js
// AdvDiary.jsx — prevent modal close when clicking inside the dialog
<div className="adv-overlay" onClick={() => setDialogOpen(false)}>
  <div className="adv-dialog" onClick={e => e.stopPropagation()}>
    {/* clicking here does NOT bubble to the overlay */}
  </div>
</div>
```

**Event propagation (bubbling):** DOM events bubble up from the target element to its ancestors. A click on the dialog also fires click on the overlay (its parent). `stopPropagation()` stops the event from travelling upward.

### 14.3 Inline Event Handlers with Closures

```js
// AdvDiary.jsx — handler closes over `todayEntries` from the renderCalendar loop
days.push(
  <div
    key={currentDay}
    onClick={() => {
      // `todayEntries` and `currentDay` are captured by closure
      if (hasEntries) {
        setDialogEntries(todayEntries);
        setDialogOpen(true);
      }
    }}
  >
```

Each calendar day's `onClick` is a **closure** that captures the specific `todayEntries` and `currentDay` from that iteration of the loop.

---

## 15. The Event Loop, Call Stack & Microtasks

This is a pure JavaScript concept — interviewers ask it to test depth.

```
Call Stack          Microtask Queue      Macrotask Queue (Task Queue)
─────────────       ─────────────        ─────────────
main()              Promise.then()       setTimeout callbacks
await continued     async continuation  setInterval callbacks
                                         fetch response callbacks (in some implementations)
```

**Execution order:**
1. **Call Stack:** Runs synchronously until empty.
2. **Microtask Queue (Priority):** All `.then()`, `catch()`, `finally()` callbacks, and `await` continuations run to completion before any macrotask.
3. **Macrotask Queue:** `setTimeout`, `setInterval`, `fetch` response handlers.

```js
// AdvDiary.jsx — setTimeout is a macrotask
setShowPopup(true);           // synchronous (schedules React re-render)
setTimeout(() => {            // macrotask — runs AFTER current execution + microtasks
  setShowPopup(false);
}, 2500);
// React state updates batch as microtasks in React 18+

// ChatbotPage.js — AbortController timeout
const timeoutId = setTimeout(() => controller.abort(), 120000);
// macrotask — fires after 120 seconds
```

**The practical implication for interviews:**
```js
console.log("1");
setTimeout(() => console.log("2"), 0);
Promise.resolve().then(() => console.log("3"));
console.log("4");
// Output: 1, 4, 3, 2
// Why: 1 and 4 are synchronous → microtask (Promise.then) = 3 → macrotask (setTimeout) = 2
```

---

## 16. Prototype Chain and Inheritance

### 16.1 `class` Syntax (ES6)

```js
// Not used directly, but Mongoose models use class-like patterns internally
// The equivalent JS class pattern:
class Animal {
  constructor(name) { this.name = name; }
  speak() { return `${this.name} makes a sound`; }
}
class Dog extends Animal {
  speak() { return `${this.name} barks`; }
}
const dog = new Dog("Rex");
dog.speak(); // "Rex barks"
dog instanceof Animal; // true
```

### 16.2 Prototype Chain

Every JavaScript object has a `[[Prototype]]` (accessible via `__proto__` or `Object.getPrototypeOf()`). Property lookup traverses this chain:
```js
dog.toString(); // → "[object Object]"
// dog doesn't have toString → Dog.prototype doesn't → Animal.prototype doesn't
// → Object.prototype has toString → found!
```

### 16.3 `instanceof`

```js
// Used implicitly in Mongoose ObjectId comparisons
// doc._id instanceof mongoose.Types.ObjectId → true
// String comparison requires .toString()
doc._id.toString() !== req.params.docId
```

---

## 17. Modules — CommonJS vs ES Modules

### 17.1 CommonJS (Node.js Backend)

```js
// Export — module.exports
module.exports = authMiddleware;
module.exports = mongoose.model('User', userSchema);

// Import — require()
const authMiddleware = require('../middleware/authMiddleware');
const User           = require('../models/User');
const bcrypt         = require('bcryptjs');
```

`require()` is **synchronous** and **cached** — the first call executes the module and caches its exports. Subsequent `require()` calls return the cached value without re-executing.

### 17.2 ES Modules (React Frontend)

```js
// Export — named exports
export const DOC_AI_URL = "http://localhost:8000";
export const API = { ... };

// Export — default export
export default function ChatbotPage() { ... }

// Import — named
import { API, DOC_AI_URL } from '../config/api';

// Import — default
import ChatbotPage from './pages/ChatbotPage';

// Import — mixed
import React, { useState, useEffect, useRef } from 'react';
// React = default export, { useState, useEffect, useRef } = named exports
```

**Key differences:**
| | CommonJS | ES Modules |
|---|---|---|
| Syntax | `require()` / `module.exports` | `import` / `export` |
| When resolved | Runtime (can be dynamic) | Parse time (static) |
| Tree-shaking | ❌ | ✅ (only import what you use) |
| Async | ❌ | ✅ (`import()` dynamic) |
| `this` at module level | `module.exports` | `undefined` |

---

## 18. `typeof`, Type Coercion, and Truthy/Falsy

### 18.1 Falsy Values

```js
// 6 falsy values in JS:
false, 0, "", null, undefined, NaN

// Used in guards throughout the project:
if (!token) return res.status(401).json({ ... });
// Works because null, undefined, and "" are all falsy

const text = input.trim();
if (!text || loading) return;  // "" is falsy, so empty input is caught

const loginId = (identifier || email || username || '').trim();
// Falls through to '' if all three are undefined/null/""
```

### 18.2 `==` vs `===`

The project uses **strict equality (`===`) exclusively** — the best practice.

```js
// === checks value AND type (no coercion)
0   === false    // false (different types)
""  === false    // false
null === undefined // false

// == coerces types (avoid)
0   == false    // true
"" == false     // true
null == undefined // true ← this one actually has a use case
```

### 18.3 `typeof`

```js
typeof undefined   // "undefined"
typeof null        // "object" ← famous JS bug (never fixed for backwards compat)
typeof []          // "object"
typeof {}          // "object"
typeof function(){} // "function"
typeof "hello"     // "string"
typeof 42          // "number"

// To check if something is an array:
Array.isArray([])  // true (correct)
typeof [] === 'object'  // true but also catches {}
```

---

## 19. Error Handling Patterns

### 19.1 `try/catch/finally`

```js
// ChatbotPage.js — complete async error handling
const sendMessage = async () => {
  setLoading(true);
  try {
    const res = await fetch(CHAT_API, { ... });
    const data = await res.json().catch(() => ({}));  // nested catch for JSON parse failure

    if (!res.ok) throw new Error(data.message || `Request failed: ${res.status}`);

    const reply = data.reply ?? 'No response.';
    setMessages(prev => [...prev, { role: 'assistant', content: reply, type: resType }]);

  } catch (err) {
    setError(err.message || 'Something went wrong.');
    setMessages(prev => [...prev, { role: 'assistant', content: `Error: ${err.message}`, type: 'raw' }]);
  } finally {
    setLoading(false);  // ALWAYS runs — even if catch re-throws
  }
};
```

**`finally` always runs** — even if there's an uncaught exception in `catch`, `finally` runs first. Used here to guarantee `setLoading(false)` regardless of success or failure.

### 19.2 Error as First-Class Objects

```js
// Throwing custom errors
throw new Error(`Request failed: ${res.status}`);

// Accessing error properties
err.message   // "Request failed: 404"
err.name      // "Error" (or "AbortError", "TypeError", etc.)
err.stack     // Stack trace string
```

### 19.3 Inline `.catch()` for Non-Critical Failures

```js
// ChatbotPage.js — if JSON parsing fails, default to empty object instead of crashing
const data = await res.json().catch(() => ({}));
```

This handles malformed non-JSON responses (like 502 proxy error HTML pages) gracefully.

---

## 20. Clipboard API

```js
// DraftPage.js — copy legal draft to clipboard
const copyToClipboard = async () => {
  try {
    await navigator.clipboard.writeText(draftOutput || '');
    alert("Draft copied to clipboard!");
  } catch (err) {
    console.error("Clipboard failed", err);
  }
};
```

`navigator.clipboard.writeText()` is a Promise-based modern API. It requires **HTTPS or localhost** (browsers block clipboard access on non-secure origins).

---

## 21. Date Handling

```js
// AdvDiary.jsx — manual date parsing to avoid timezone issues
const parts = entryDateStr.split('-');  // ["2024", "06", "07"]
const y = parseInt(parts[0], 10);
const m = parseInt(parts[1], 10) - 1;  // JS months are 0-indexed
const d = parseInt(parts[2], 10);

// Why manual parsing?
// new Date("2024-06-07") is parsed as UTC midnight
// In UTC+5:30 India, UTC midnight is 05:30 AM local — correct
// In UTC-5 USA, UTC midnight is 7 PM previous day — WRONG date displayed

// Safe local date creation:
const date = new Date(y, m, d); // always local timezone
```

```js
// DraftPage.js — format diary entry date for display
new Date(entry.date).toLocaleDateString()
// → "6/7/2024" (locale-formatted)
```

---

## 22. String Methods

```js
// .trim() — remove whitespace
const text = input.trim();
const loginId = (identifier || '').trim();

// .toLowerCase() — normalize for comparison
const normalizedLoginId = loginId.trim().toLowerCase();
const emailValue = String(u.email || '').trim().toLowerCase();

// .startsWith() — check prefix
const formattedToken = token.startsWith('Bearer ') ? token.slice(7) : token;

// .slice() — extract substring
token.slice(7)  // remove "Bearer " prefix (7 characters)

// .split() — split string into array
const [hr, min] = form.time.split(':');   // "12:30" → ["12", "30"]
const emailPrefix = emailValue.split('@')[0];  // "john@gmail.com" → "john"

// .replace() — replace with regex
String(text).replace(/[.*+?^${}()|[\]\\]/g, '\\$&')  // escapeRegex

// .includes() — check substring
const ats = mongoUri.match(/@/g) || [];  // count '@' occurrences
```

---

## 23. `parseInt` and `parseFloat`

```js
// AdvDiary.jsx — calendar month/year parsing
const handleMonthChange = (e) => setCurrentMonth(parseInt(e.target.value));  // "5" → 5
const handleYearChange  = (e) => setCurrentYear(parseInt(e.target.value));   // "2024" → 2024

// Always pass radix 10
parseInt("09", 10)  // → 9
parseInt("09")      // → 9 in modern JS (older JS treated leading 0 as octal → 0)

// Date parsing
const y = parseInt(parts[0], 10);
const m = parseInt(parts[1], 10) - 1;
const d = parseInt(parts[2], 10);
```

---

## 24. `for...of` vs `for...in` vs `forEach`

```js
// for...of — iterates VALUES of any iterable (arrays, strings, Maps, Sets)
for (const candidate of matchingCandidates) {
  const ok = await bcrypt.compare(password, candidate.password);
  if (ok) break;  // ← can use break! (forEach cannot)
}

// for...in — iterates KEYS (string indices for arrays, property names for objects)
// Avoid for arrays — iterates prototype properties too
for (const key in obj) {
  if (obj.hasOwnProperty(key)) { ... }  // must filter inherited props
}

// forEach — iterates array values, cannot use break/return/await meaningfully
[1, 2, 3].forEach(n => console.log(n));
// Cannot: forEach does NOT await, cannot break
```

---

## 25. Ternary Operator and Conditional Expressions

```js
// Simple ternary
{isUploading ? "Uploading..." : "Upload Now"}
{editingId ? "Update Entry" : "Save Entry"}
{isSavingToDiary ? 'Saving...' : 'Link Document'}

// Nested ternary (use sparingly for readability)
const token = req.header('Authorization');
const formattedToken = token.startsWith('Bearer ') ? token.slice(7) : token;

// In route handler — early return pattern
if (!token) return res.status(401).json({ message: 'No token, authorization denied' });
// Equivalent to:
// if (!token) { return res.status(401)...; }
```

---

## 26. JavaScript Interview Q&A — With Legaily Answers

---

**Q: What is a closure? Give a real example from your project.**

> A closure is a function that retains access to its outer scope's variables even after the outer function has returned. In `ChatbotPage.js`, the `setTimeout` callback for the abort controller `() => controller.abort()` is a closure — it closes over `controller` defined in the outer `sendMessage` function. Even 120 seconds later, when `sendMessage` has long finished, the timeout callback still has a reference to `controller` and can call `.abort()`.

---

**Q: What is the difference between `==` and `===`?**

> `===` (strict equality) checks value AND type without coercion — `"5" === 5` is `false`. `==` (loose equality) coerces types before comparing — `"5" == 5` is `true`. The entire project uses `===` exclusively. The classic trap: `null == undefined` is `true` with loose equality, `false` with strict.

---

**Q: Explain `async/await`. What does it return?**

> An `async` function always returns a Promise — even if you return a plain value, it's wrapped in `Promise.resolve(value)`. `await` pauses execution inside the async function until the Promise resolves, then returns its value. It's syntactic sugar — under the hood, `await` is compiled to `.then()`. In `authRoutes.js`, every route handler is `async` because MongoDB queries return Promises. Without `await`, `User.findOne(...)` would return a pending Promise, not the user document.

---

**Q: Why does `forEach` not work with `async/await`?**

> `forEach` calls the callback but ignores its return value. An `async` callback returns a Promise, which `forEach` immediately throws away — it doesn't `await` it. So all iterations fire simultaneously without waiting. In `authRoutes.js`, I use `for...of` instead, which properly `await`s each `bcrypt.compare()` call in sequence.

---

**Q: What is event bubbling? How did you use `stopPropagation`?**

> DOM events bubble upward from the target element through its ancestors. In `AdvDiary.jsx`, clicking the dialog modal also fires the click handler on the overlay (which closes the dialog), because the click bubbles up. `e.stopPropagation()` on the dialog's `onClick` prevents the event from reaching the overlay, so clicking inside the dialog doesn't close it.

---

**Q: What is the difference between `null` and `undefined`?**

> `undefined` means a variable has been declared but not assigned a value, or a function parameter wasn't provided. `null` is an explicit assignment meaning "intentional absence of value". In the project: `user` starts as `useState(null)` — explicitly no user. `data.reply ?? 'No response.'` uses `??` which handles both: if `reply` is `null` or `undefined`, fall back to the default.

---

**Q: Explain the Prototype chain.**

> Every JavaScript object has an internal `[[Prototype]]` link. Property lookup checks the object itself first, then its prototype, then the prototype's prototype — up to `Object.prototype`. In the project, Mongoose model instances like `user` have schema methods (`user.comparePassword()`) defined on `UserSchema.prototype`. When `user.comparePassword()` is called, JS finds `comparePassword` on the prototype chain.

---

**Q: What is the Event Loop? What is a microtask?**

> JavaScript is single-threaded with an event loop. The call stack runs synchronous code. Async operations (fetch, setTimeout) are offloaded to Web APIs and their callbacks are queued. **Microtasks** (Promise `.then()`, `await` continuations) have higher priority than **macrotasks** (setTimeout, fetch response). Microtasks drain completely before the next macrotask runs. In `AdvDiary.jsx`, `setShowPopup(true)` is synchronous, while `setTimeout(() => setShowPopup(false), 2500)` is a macrotask — it runs after 2.5 seconds, after all synchronous code and any pending microtasks.

---

**Q: What is the difference between `let` and `const`?**

> Both are block-scoped. `let` can be reassigned; `const` cannot be reassigned (but the value it points to can be mutated — pushing to a `const` array works). In `authRoutes.js`, I use `let user = null` because it gets reassigned inside the loop when a matching candidate is found. Everything else uses `const` because the binding never changes.

---

**Q: What does the spread operator do?**

> `...` in an array/object literal creates a shallow copy. In `AdvDiary.jsx`, `setForm(prev => ({ ...prev, [name]: value }))` spreads all existing form fields into the new object, then adds/overrides the changed field. The key insight is "shallow copy" — nested objects are not deep-cloned, just referenced.

---

**Q: What is optional chaining `?.`?**

> `?.` short-circuits to `undefined` if the left side is `null` or `undefined`, instead of throwing a `TypeError`. In `ChatbotPage.js`, `bottomRef.current?.scrollIntoView(...)` — if `bottomRef.current` is `null` (before the ref attaches to the DOM), the call is skipped rather than throwing `Cannot read properties of null`.

---

## 27. Tech Stack — JavaScript Libraries Used

| Library | Runtime | Version | Purpose |
|---|---|---|---|
| React | Browser | 19.1.0 | UI library |
| React Router DOM | Browser | 7.6.0 | Client-side routing |
| Axios | Browser | 1.9.0 | HTTP client |
| html2pdf.js | Browser | 0.10.3 | Client-side PDF generation |
| ethers.js | Browser | 6.14.1 | Ethereum interaction |
| Express | Node.js | 5.1.0 | HTTP framework |
| Mongoose | Node.js | 8.15.0 | MongoDB ODM |
| jsonwebtoken | Node.js | 9.0.2 | JWT signing/verification |
| bcryptjs | Node.js | 3.0.2 | Password hashing (pure JS) |
| dotenv | Node.js | 16.5.0 | Environment variables |
| cors | Node.js | 2.8.5 | CORS headers |

---

## 28. Your JavaScript One-Liners for the Interview

**On async/await:**
> "Every async operation in the project — MongoDB queries, API calls, password hashing — uses async/await with try/catch. The key is that async functions return Promises and await pauses execution without blocking the thread."

**On closures:**
> "Closures appear in every React component. The most important usage is in setState functional updates — using `prev => [...prev, newItem]` instead of directly referencing `messages`, which might be stale in an async callback."

**On the event loop:**
> "The toast notifications in the diary use setTimeout — a macrotask. React state updates batched from user actions are microtasks. This means state updates flush before the setTimeout fires."

**On the spread operator:**
> "The form state in AdvDiary uses a single `handleChange` with `[e.target.name]` computed property and spread — one function handles all 6 form fields generically without if/else chains."
