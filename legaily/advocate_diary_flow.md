# Legaily — Advocate Diary Flow

## Overview

The Advocate Diary is a feature that allows lawyers to manage their daily case schedules, hearings, and notes. It is a full **CRUD (Create, Read, Update, Delete)** application built on the MERN stack (MongoDB, Express, React, Node.js). 

It is strictly protected by **JWT Authentication**, meaning a lawyer can only see and edit their own private diary entries.

---

## 1. The Database Schema (`DiaryEntry.js`)

**File:** [`legailybackend/models/DiaryEntry.js`](file:///Users/piyushkhandelwal/Desktop/Legaily/legaily/legailybackend/models/DiaryEntry.js)

Before looking at the flow, we need to know what a diary entry looks like in MongoDB.

```javascript
const diaryEntrySchema = new mongoose.Schema({
  userId: { type: mongoose.Schema.Types.ObjectId, ref: 'User', required: true }, // The owner
  caseNumber: { type: String },
  partyName: { type: String, required: true },
  date: { type: Date, required: true },
  time: { type: String },
  ampm: { type: String },
  notes: { type: String },
  linkedDocuments: [linkedDocSchema] // Can attach summaries/drafts directly to a hearing!
});
```

> [!IMPORTANT]
> The `userId` is the most critical field. It is what guarantees **Data Isolation** so Lawyer A cannot see Lawyer B's schedule.

---

## 2. The Frontend (`AdvDiary.jsx`)

**File:** [`src/pages/AdvDiary.jsx`](file:///Users/piyushkhandelwal/Desktop/Legaily/legaily/src/pages/AdvDiary.jsx)

The React component does three main things:

### A. Loads Entries on Startup
When the user visits the Diary page, `useEffect` triggers a fetch to load all their entries:
```javascript
const token = localStorage.getItem("token");
const res = await fetch(`${API.diary}/all`, {
  headers: { "Authorization": `Bearer ${token}` }  // JWT required!
});
setEntries(data);
```

### B. Displays the Calendar & Modal
- It renders a monthly grid.
- It maps over `entries`. If an entry's `date` matches a day on the calendar, it places a badge (e.g., "1 Entry") on that day.
- Clicking a day opens a modal showing the `partyName`, `time`, and `notes` for that hearing.

### C. Handles Form Submissions (Create/Update)
When the user fills out the left-side form and hits "Save":
- If they are creating a new entry → `POST /api/diary/create`
- If they clicked "Edit" on an existing entry → `PUT /api/diary/update/:id`

---

## 3. The Backend Routes (`diaryRoutes.js`)

**File:** [`legailybackend/routes/diaryRoutes.js`](file:///Users/piyushkhandelwal/Desktop/Legaily/legaily/legailybackend/routes/diaryRoutes.js)

All diary routes are protected by `authMiddleware`, which verifies the JWT and attaches the logged-in user's ID to `req.user.id`.

### The CRUD Operations:

**1. READ (Get all)**
```javascript
router.get('/all', authMiddleware, async (req, res) => {
  // Only finds entries matching the logged-in user's ID
  const entries = await DiaryEntry.find({ userId: req.user.id });
  res.json(entries);
});
```

**2. CREATE**
```javascript
router.post('/create', authMiddleware, async (req, res) => {
  // Automatically attaches the user's ID to the new entry
  const newEntry = new DiaryEntry({ ...req.body, userId: req.user.id });
  await newEntry.save();
});
```

**3. UPDATE / DELETE**
```javascript
router.put('/update/:id', authMiddleware, async (req, res) => {
  // Double-checks that the entry belongs to THIS user before updating
  let entry = await DiaryEntry.findOne({ _id: req.params.id, userId: req.user.id });
  // ... updates fields ...
});
```

---

## 4. The "Linked Documents" Feature (Bonus)

Notice the `linkedDocuments` array in the schema? 
The Diary isn't just a simple calendar — it's integrated with the AI tools. If a lawyer uses Doc AI to summarize a 50-page PDF, they can link that summary directly to a specific Diary Entry. 

When they open their calendar on the day of the hearing, they don't just see "Hearing at 10 AM", they can click to instantly view the AI-generated summary or legal draft attached to that hearing.

---

## Full Step-by-Step Flow

```
1. Frontend (AdvDiary.jsx)
   User fills out the Case Name, Date, and Time.
   Clicks "Save Entry".
        │
2. Auth Header
   React grabs the JWT from localStorage and attaches it.
   POST /api/diary/create
   Authorization: Bearer eyJhb...
        │
3. Middleware (authMiddleware.js)
   Intercepts the request.
   Verifies the token signature with JWT_SECRET.
   Extracts User ID: 664fa8...
        │
4. Route Controller (diaryRoutes.js)
   Builds the object: { caseName, date, time, userId: 664fa8... }
        │
5. Database (DiaryEntry.js)
   Mongoose saves the document to MongoDB.
        │
6. Response
   Returns the saved entry to React (201 Created).
        │
7. UI Update
   React adds the new entry to the `entries` state.
   The calendar instantly updates to show a badge on that date.
```

---

## File Reference Table

| # | File | Role |
|---|------|------|
| 1 | [`src/pages/AdvDiary.jsx`](file:///Users/piyushkhandelwal/Desktop/Legaily/legaily/src/pages/AdvDiary.jsx) | React frontend: Form inputs, calendar grid view, API calls. |
| 2 | [`legailybackend/routes/diaryRoutes.js`](file:///Users/piyushkhandelwal/Desktop/Legaily/legaily/legailybackend/routes/diaryRoutes.js) | Express routes handling CRUD operations for the diary. |
| 3 | [`legailybackend/models/DiaryEntry.js`](file:///Users/piyushkhandelwal/Desktop/Legaily/legaily/legailybackend/models/DiaryEntry.js) | MongoDB schema defining how a hearing/entry is structured. |
| 4 | [`legailybackend/middleware/authMiddleware.js`](file:///Users/piyushkhandelwal/Desktop/Legaily/legaily/legailybackend/middleware/authMiddleware.js) | Ensures the user is logged in before they can touch the diary. |
