# Legaily — Node.js / Express Interview Master Document

> **How to use this:** Every section maps to actual code in `/legailybackend/`. Know every design decision cold. Interviewers will ask "show me an example" — every answer here has one.

---

## 1. Backend Overview (The 30-Second Pitch)

The Legaily Node.js backend is a **stateless REST API** built with **Express 5** on **Node.js**. It handles two responsibilities:

1. **Authentication** — JWT-based register/login with bcrypt password hashing.
2. **Case Diary Management** — Full CRUD for a lawyer's case diary, with linked document tracking.

It connects to **MongoDB Atlas** via Mongoose ODM and runs on port **5001**.

```
legailybackend/
├── server.js            ← Entry point: Express app, MongoDB connect, route mount
├── .env                 ← MONGO_URI, JWT_SECRET, COHERE_API_KEY
├── routes/
│   ├── authRoutes.js    ← POST /api/auth/register, POST /api/auth/login
│   └── diaryRoutes.js   ← Full CRUD for diary entries + document linking
├── models/
│   ├── User.js          ← Mongoose User schema with bcrypt pre-save hook
│   └── DiaryEntry.js    ← Mongoose DiaryEntry schema with embedded linkedDocuments
└── middleware/
    └── authMiddleware.js ← JWT verification middleware
```

---

## 2. Entry Point — `server.js`

```js
const express  = require('express');
const mongoose = require('mongoose');
const cors     = require('cors');
require('dotenv').config({ path: path.join(__dirname, '.env') });

const app = express();
app.use(cors());
app.use(express.json());

app.use('/api/auth',  authRoutes);
app.use('/api/diary', diaryRoutes);

mongoose.connect(mongoUri)
  .then(() => console.log("✅ MongoDB connected"))
  .catch(err => console.error('❌ MongoDB connection error:', err));

app.listen(5001, () => console.log('🚀 Server running on http://localhost:5001'));
```

### Key Design Decisions

**`dotenv` loaded at the top:**
```js
require('dotenv').config({ path: path.join(__dirname, '.env') });
```
`path.join(__dirname, '.env')` ensures `.env` is resolved relative to `server.js`'s directory, not the current working directory (`process.cwd()`). This makes the server work correctly regardless of where it's started from (e.g., `node server.js` from any directory).

**`express.json()` middleware:**
Parses incoming request bodies with `Content-Type: application/json` and populates `req.body`. Without this, `req.body` is `undefined`. This is the modern replacement for the deprecated `body-parser` package — it's built into Express 4.16+.

**`cors()` middleware:**
Enables Cross-Origin Resource Sharing so the React frontend (running on port 3000) can make requests to this server (port 5001). Without CORS, browsers block cross-origin requests by default. Currently configured with `cors()` (allows all origins) — for production, you'd pass `{ origin: 'https://your-frontend.com' }`.

**MongoDB URI parsing with logging:**
```js
const parsed = mongoUri.match(/^mongodb\+srv:\/\/([^:]+):[^@]+@([^/?]+)\/([^?]+)/);
if (parsed) {
  console.log(`📎 MongoDB URI: user="${parsed[1]}" → host "${parsed[2]}" / db "${parsed[3]}"`);
}
```
Logs the username, host, and database name on startup for easy debugging — while **never logging the password** (it's inside the non-capturing group `[^@]+`).

**Express 5:** This project uses `"express": "^5.1.0"`. Express 5 automatically handles errors thrown in async route handlers — no need for `try/catch` or `next(err)` wrappers for uncaught async errors. (In Express 4, unhandled async errors crash the server silently.)

---

## 3. Middleware Architecture

### 3.1 What is Middleware?

Middleware is a function that receives `(req, res, next)` and sits in the request-response pipeline. It can:
- Read/modify `req` or `res`
- End the request by sending a response
- Call `next()` to pass control to the next middleware

```
Request
  │
  ▼  cors()           — add CORS headers
  ▼  express.json()   — parse JSON body → req.body
  ▼  authMiddleware   — verify JWT → req.user (protected routes only)
  ▼  Route Handler    — business logic → send response
  │
Response
```

### 3.2 Auth Middleware — `authMiddleware.js`

```js
const jwt = require('jsonwebtoken');

const authMiddleware = (req, res, next) => {
  const token = req.header('Authorization');

  if (!token) {
    return res.status(401).json({ message: 'No token, authorization denied' });
  }

  try {
    const formattedToken = token.startsWith('Bearer ')
      ? token.slice(7)
      : token;

    const decoded = jwt.verify(formattedToken, process.env.JWT_SECRET || 'fallback_secret');
    req.user = decoded;
    next();  // ← pass control to the next handler
  } catch (err) {
    res.status(401).json({ message: 'Token is not valid' });
  }
};

module.exports = authMiddleware;
```

**How it works, step by step:**

1. Reads the `Authorization` header from the request.
2. Strips the `"Bearer "` prefix if present (JWT tokens are sent as `Bearer eyJ...`).
3. Calls `jwt.verify(token, secret)` — this is **synchronous** and throws if the token is expired, malformed, or signed with the wrong secret.
4. On success, attaches `decoded` (the JWT payload) to `req.user`. Every downstream handler can now access `req.user.id` without re-verifying the token.
5. Calls `next()` to hand control to the route handler.
6. On failure, returns 401 — **does not call `next()`**, blocking the request.

**`return res.status(401)` — why `return`?**
Without `return`, JavaScript would continue executing the function after sending the response. If `next()` were called after sending a response, Express would throw `"Cannot set headers after they are sent"`. The `return` exits the function immediately after sending the 401.

**Usage on routes:**
```js
// diaryRoutes.js — middleware applied per-route
router.get('/all', authMiddleware, async (req, res) => {
  const entries = await DiaryEntry.find({ userId: req.user.id });
  res.json(entries);
});
```

The middleware is the **second argument** — Express calls it before the route handler. This is the standard pattern for applying middleware to individual routes rather than globally.

---

## 4. Mongoose Data Models

### 4.1 User Model — `models/User.js`

```js
const mongoose = require('mongoose');
const bcrypt   = require('bcryptjs');

const userSchema = new mongoose.Schema({
  username: { type: String, required: true },
  email:    { type: String, unique: true, required: true },
  password: { type: String, required: true },
  role:     { type: String, enum: ['admin', 'lawyer', 'client', 'judge'], default: 'client' }
});

// Pre-save hook — runs BEFORE every .save() call
userSchema.pre('save', async function (next) {
  if (!this.isModified('password')) return next(); // skip if password unchanged
  const salt = await bcrypt.genSalt(10);
  this.password = await bcrypt.hash(this.password, salt);
  next();
});

userSchema.methods.comparePassword = async function (enteredPassword) {
  return await bcrypt.compare(enteredPassword, this.password);
};

module.exports = mongoose.model('User', userSchema);
```

**`pre('save')` Mongoose Hook:**
This is a **document middleware** that intercepts every `.save()` call on a User document. Key points:
- `this` refers to the document being saved.
- `this.isModified('password')` returns `true` only if the `password` field has changed. This prevents re-hashing an already-hashed password when unrelated fields (like username) are updated.
- `await bcrypt.genSalt(10)` — 10 salt rounds is the industry standard. Higher = more secure but slower. 10 rounds ≈ 65ms on a 2020 MacBook.
- Calling `next()` signals Mongoose to proceed with the actual MongoDB write.

**Why hook instead of hashing in the controller?**
If you hash in `authRoutes.js`, every developer must remember to hash before every save. The hook is automatic — it's impossible to save a plaintext password regardless of where `.save()` is called in the codebase. This is the **single responsibility** principle applied to models.

**`enum` validation:**
```js
role: { type: String, enum: ['admin', 'lawyer', 'client', 'judge'], default: 'client' }
```
Mongoose rejects any save with a role outside this list at the ODM level — before the data even reaches MongoDB. This is a schema-level data validation guard.

### 4.2 DiaryEntry Model — `models/DiaryEntry.js`

```js
const linkedDocSchema = new mongoose.Schema({
  title:     { type: String, required: true },
  type:      { type: String, enum: ['AI_GENERATED', 'UPLOADED', 'DRAFT', 'SUMMARY', 'TRANSLATION'], default: 'AI_GENERATED' },
  content:   { type: String },   // raw text OR a URL
  createdAt: { type: Date, default: Date.now }
});

const diaryEntrySchema = new mongoose.Schema({
  userId:          { type: mongoose.Schema.Types.ObjectId, ref: 'User', required: true },
  caseNumber:      { type: String },
  partyName:       { type: String, required: true },
  date:            { type: Date, required: true },
  time:            { type: String },
  ampm:            { type: String },
  notes:           { type: String },
  linkedDocuments: [linkedDocSchema]
}, { timestamps: true });

module.exports = mongoose.model('DiaryEntry', diaryEntrySchema);
```

**Embedded Document Pattern (`linkedDocuments`):**
`linkedDocuments` is an array of embedded sub-documents — not a reference to a separate `Documents` collection. This is a key MongoDB schema design decision.

| | **Embedding (chosen)** | **Referencing (alternative)** |
|---|---|---|
| **Query** | Single DB read gets entry + all docs | Two reads: get entry, then `populate()` docs |
| **Write** | Single atomic write | Separate writes, risk of partial failure |
| **Use case** | Always accessed together | Docs accessed independently |

**Why embedding is correct here:** A lawyer always opens a diary entry *and* its documents together. There's no use case for querying documents without their parent entry. Embedding is the optimal choice.

**`mongoose.Schema.Types.ObjectId, ref: 'User'`:**
The `userId` field stores a MongoDB `ObjectId` reference to the `User` collection. The `ref: 'User'` enables Mongoose `.populate('userId')` for JOIN-like behavior if needed in future. Currently, queries use `userId` directly for filtering.

**`timestamps: true`:**
Automatically adds and manages two fields: `createdAt` (set on insert) and `updatedAt` (set on every update). No manual date tracking needed.

---

## 5. Authentication Routes — `authRoutes.js`

### 5.1 Registration

```js
router.post('/register', async (req, res) => {
  const { username, email, password, role } = req.body;

  try {
    const existingUser = await User.findOne({ email });
    if (existingUser)
      return res.status(400).json({ message: 'Email already registered' });

    const user = new User({ username, email, password, role: role || 'client' });
    await user.save();  // ← triggers the pre-save bcrypt hook

    res.status(201).json({ message: 'User registered successfully' });
  } catch (err) {
    res.status(500).json({ message: 'Registration failed', error: err.message });
  }
});
```

**Flow:**
1. Destructure `req.body` for form fields.
2. Check for duplicate email using `User.findOne({ email })`.
3. Create a new `User` document — password is plaintext here.
4. `user.save()` triggers the `pre('save')` hook which hashes the password before writing to MongoDB.
5. Return `201 Created` on success.

**Why `201` not `200`?** HTTP 201 means "resource created". 200 means "OK" for read operations. Semantically correct status codes matter in REST API design.

### 5.2 Login — Flexible Identifier Support

```js
router.post('/login', async (req, res) => {
  const { identifier, email, username, password } = req.body;

  try {
    const loginId = (identifier || email || username || '').trim();
    if (!loginId || !password)
      return res.status(400).json({ message: 'Username/email and password are required' });

    // Step 1: Regex-safe lookup — support login by full email, username, or email prefix
    const safeExactRegex        = new RegExp(`^\\s*${escapeRegex(loginId)}\\s*$`, 'i');
    const safeEmailPrefixRegex  = new RegExp(`^\\s*${escapeRegex(loginId)}@`, 'i');

    const candidates = await User.find({
      $or: [
        { email:    safeExactRegex },
        { username: safeExactRegex },
        { email:    safeEmailPrefixRegex },
      ],
    }).limit(10);

    // Step 2: Normalize and find exact match
    const normalizedLoginId = loginId.trim().toLowerCase();
    const matchingCandidates = candidates.filter(u => {
      const emailValue    = String(u.email    || '').trim().toLowerCase();
      const usernameValue = String(u.username || '').trim().toLowerCase();
      const emailPrefix   = emailValue.split('@')[0] || '';
      return (
        emailValue    === normalizedLoginId ||
        usernameValue === normalizedLoginId ||
        emailPrefix   === normalizedLoginId
      );
    });

    if (matchingCandidates.length === 0)
      return res.status(400).json({ message: 'Invalid credentials' });

    // Step 3: Try password against all matched candidates
    let user = null;
    for (const candidate of matchingCandidates) {
      const ok = await bcrypt.compare(password, candidate.password);
      if (ok) { user = candidate; break; }
    }

    if (!user) return res.status(400).json({ message: 'Invalid credentials' });

    // Step 4: Sign JWT
    const token = jwt.sign({ id: user._id }, process.env.JWT_SECRET, { expiresIn: '1d' });

    res.status(200).json({
      token,
      user: { username: user.username, email: user.email, role: user.role }
    });

  } catch (err) {
    res.status(500).json({ message: 'Login failed', error: err.message });
  }
});
```

**Why so complex? NoSQL Injection Prevention:**
If you directly passed user input into a MongoDB query: `{ email: loginId }`, a malicious user could send `loginId = { $gt: "" }` which matches every user in the database. This is **NoSQL injection**.

**The `escapeRegex` function:**
```js
function escapeRegex(value) {
  return value.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
}
```
Escapes all regex special characters in the user's input before using it in a `new RegExp(...)`. Without this, a loginId like `a.b@gmail.com` would have the `.` treated as "any character" in the regex, potentially matching unintended users.

**Three-Mode Login (UX Design):**
Users can log in with:
- Full email: `john@gmail.com`
- Username: `john`
- Email prefix: `john` (matches `john@gmail.com`)

This is achieved with two separate regex patterns and a final JavaScript-level filter to confirm exact matches (the DB regex is broad; the JS filter is precise).

**Why `limit(10)` on the DB query?**
Caps the candidates at 10 to prevent a full collection scan in edge cases (e.g., if a user input matches many records via the regex).

**Why loop over candidates for password check?**
Handles the edge case of old/duplicate records in the database — checks each candidate until a bcrypt match is found.

**`jwt.sign({ id: user._id }, process.env.JWT_SECRET, { expiresIn: '1d' })`:**
- Signs a JWT with the user's MongoDB `_id` as the payload.
- Expires in 1 day — after which the token is invalid and the user must log in again.
- The secret must match the one used in `authMiddleware.js` for verification.

---

## 6. Diary Routes — `diaryRoutes.js`

All routes use `authMiddleware` — the JWT must be valid for every operation.

### 6.1 Read All Entries

```js
router.get('/all', authMiddleware, async (req, res) => {
  const entries = await DiaryEntry.find({ userId: req.user.id });
  res.json(entries);
});
```

**`req.user.id`** — populated by `authMiddleware` from the decoded JWT. Every query is automatically scoped to the logged-in user's ID. User A cannot see User B's entries because `userId: req.user.id` acts as a filter. This is **horizontal privilege escalation prevention** built into every query.

### 6.2 Create Entry

```js
router.post('/create', authMiddleware, async (req, res) => {
  const newEntry = new DiaryEntry({
    ...req.body,          // spread user-provided fields
    userId: req.user.id   // override userId with server-verified identity
  });
  const savedEntry = await newEntry.save();
  res.status(201).json(savedEntry);
});
```

**Why spread `req.body` then override `userId`?**
If you only used `req.body`, a malicious user could send `{ userId: "someOtherUserId", ... }` and create entries on behalf of another user. Overriding `userId: req.user.id` (from the verified JWT) ensures the entry is always attributed to the authenticated user, regardless of what's in `req.body`.

### 6.3 Update Entry (with Ownership Check)

```js
router.put('/update/:id', authMiddleware, async (req, res) => {
  let entry = await DiaryEntry.findOne({
    _id: req.params.id,
    userId: req.user.id   // ← BOTH conditions must match
  });
  if (!entry) return res.status(404).json({ message: 'Entry not found' });

  Object.assign(entry, req.body);
  const updatedEntry = await entry.save();
  res.json(updatedEntry);
});
```

`DiaryEntry.findOne({ _id: ..., userId: ... })` — the double condition is critical. If only `_id` was used, user A could update user B's diary entry by guessing its ObjectId. The `userId` filter ensures only the owner can update.

**`Object.assign(entry, req.body)`** — copies all properties from `req.body` onto the Mongoose document object. Since `entry` is a live Mongoose document, subsequent `entry.save()` triggers the `timestamps: true` update (sets `updatedAt`) and runs any relevant schema validators.

### 6.4 Delete Entry

```js
router.delete('/delete/:id', authMiddleware, async (req, res) => {
  const entry = await DiaryEntry.findOneAndDelete({
    _id: req.params.id,
    userId: req.user.id
  });
  if (!entry) return res.status(404).json({ message: 'Entry not found' });
  res.json({ message: 'Entry removed' });
});
```

`findOneAndDelete` — atomically finds and deletes in one database operation. More efficient than separate `findOne` then `deleteOne` calls, and avoids a race condition where the document could be modified between the two operations.

### 6.5 Link Document to Diary Entry

```js
router.post('/:id/link-document', authMiddleware, async (req, res) => {
  const { title, type, content } = req.body;
  let entry = await DiaryEntry.findOne({ _id: req.params.id, userId: req.user.id });

  if (!entry) return res.status(404).json({ message: 'Entry not found' });

  entry.linkedDocuments.push({ title, type, content });
  await entry.save();
  res.json(entry);
});
```

Pushes a new sub-document into the embedded `linkedDocuments` array. Mongoose handles generating the sub-document's `_id` automatically. The entire parent document is updated atomically in one `save()`.

### 6.6 Unlink Document

```js
router.delete('/:id/unlink-document/:docId', authMiddleware, async (req, res) => {
  let entry = await DiaryEntry.findOne({ _id: req.params.id, userId: req.user.id });
  if (!entry) return res.status(404).json({ message: 'Entry not found' });

  entry.linkedDocuments = entry.linkedDocuments.filter(
    doc => doc._id.toString() !== req.params.docId
  );
  await entry.save();
  res.json(entry);
});
```

`doc._id.toString()` — Mongoose `ObjectId` values are objects, not strings. Comparing `doc._id === req.params.docId` (string) would always be `false`. `.toString()` converts the ObjectId to its string representation for comparison.

### 6.7 REST API Design Summary

| Method | URL | Auth | Description | Status Codes |
|--------|-----|------|-------------|--------------|
| `POST` | `/api/auth/register` | ❌ | Register user | 201, 400, 500 |
| `POST` | `/api/auth/login` | ❌ | Login → JWT | 200, 400, 500 |
| `GET` | `/api/diary/all` | ✅ | Get own entries | 200, 500 |
| `POST` | `/api/diary/create` | ✅ | Create entry | 201, 500 |
| `PUT` | `/api/diary/update/:id` | ✅ | Update entry | 200, 404, 500 |
| `DELETE` | `/api/diary/delete/:id` | ✅ | Delete entry | 200, 404, 500 |
| `POST` | `/api/diary/:id/link-document` | ✅ | Add linked doc | 200, 404, 500 |
| `DELETE` | `/api/diary/:id/unlink-document/:docId` | ✅ | Remove doc | 200, 404, 500 |

---

## 7. Async/Await & Error Handling

### 7.1 Pattern Used Across All Routes

```js
router.post('/register', async (req, res) => {
  try {
    // async operations
    const existingUser = await User.findOne({ email });
    // ...
    await user.save();
    res.status(201).json({ message: 'User registered successfully' });
  } catch (err) {
    // catch all thrown errors (Mongoose validation, MongoDB errors, etc.)
    res.status(500).json({ message: 'Registration failed', error: err.message });
  }
});
```

**`async/await` vs Callbacks vs Promises:**
- **Callbacks (old Node.js):** Deeply nested, hard to read ("callback hell").
- **Promises (`.then().catch()`):** Better, but chained syntax is verbose for sequential operations.
- **`async/await` (modern):** Reads like synchronous code. Each `await` pauses the function until the Promise resolves. Errors are caught by the surrounding `try/catch`.

**What errors does `try/catch` catch here?**
- Network failures connecting to MongoDB
- Mongoose validation errors (e.g., missing `required` field)
- Duplicate key errors from MongoDB (`email: unique: true`)
- JWT errors in the middleware
- Any other thrown exception

### 7.2 Express 5 Async Error Handling

In **Express 4**, if an `async` route handler throws an unhandled error, the server crashes silently. Developers had to manually call `next(err)`:
```js
// Express 4 — manual error forwarding
router.get('/all', async (req, res, next) => {
  try {
    const entries = await DiaryEntry.find({ userId: req.user.id });
    res.json(entries);
  } catch (err) {
    next(err); // forward to Express error handler
  }
});
```

In **Express 5** (used in this project), async route handlers that throw or reject automatically call `next(err)`. The `try/catch` blocks in this code add explicit `res.status(500)` responses with meaningful messages, which is better than Express 5's default error response.

---

## 8. MongoDB & Mongoose Patterns

### 8.1 Connection with Event Listeners

```js
// server.js
mongoose.connect(mongoUri)
  .then(() => console.log("✅ MongoDB connected"))
  .catch(err => console.error('❌ MongoDB connection error:', err));

// Separate event listener for the open event
mongoose.connection.once('open', () => {
  console.log('✅ MongoDB connection is open to database:', mongoose.connection.name);
});
```

**Why both `.then()` and `.once('open')`?**
- `.then()` fires when the initial connection is established.
- `.once('open')` fires when the connection is fully open and ready — useful to confirm the database name at startup for debugging multi-tenant setups.

### 8.2 Mongoose Query Methods Used

| Method | Usage | Returns |
|--------|-------|---------|
| `User.findOne({ email })` | Find user by email | Document or `null` |
| `User.find({ $or: [...] }).limit(10)` | Flexible login lookup | Array of documents |
| `DiaryEntry.find({ userId })` | Get all entries for a user | Array of documents |
| `DiaryEntry.findOne({ _id, userId })` | Get one entry (ownership check) | Document or `null` |
| `DiaryEntry.findOneAndDelete({ _id, userId })` | Atomic find + delete | Deleted document or `null` |
| `new Model(data).save()` | Create a new document | Saved document |
| `entry.save()` | Update an existing document | Updated document |

### 8.3 `$or` Operator

```js
const candidates = await User.find({
  $or: [
    { email:    safeExactRegex },
    { username: safeExactRegex },
    { email:    safeEmailPrefixRegex },
  ],
}).limit(10);
```

`$or` is a MongoDB logical query operator that returns documents matching **any** of the given conditions. This enables the flexible login (by email, username, or email prefix) with a single database query.

### 8.4 `ObjectId.toString()`

```js
// diaryRoutes.js
entry.linkedDocuments = entry.linkedDocuments.filter(
  doc => doc._id.toString() !== req.params.docId
);
```

MongoDB `_id` fields (and sub-document `_id` fields) are `ObjectId` objects — not strings. Route parameters (`req.params.docId`) are always strings. Comparing an ObjectId object to a string directly (`===`) always returns `false`. `.toString()` converts the ObjectId to its 24-character hex string representation for comparison.

### 8.5 Atomic Operations

```js
// Single atomic operation — find AND delete, no race condition
const entry = await DiaryEntry.findOneAndDelete({ _id, userId });
```

vs. non-atomic (problematic at scale):
```js
// Non-atomic — another request could delete the doc between these two lines
const entry = await DiaryEntry.findOne({ _id, userId });
await DiaryEntry.deleteOne({ _id });
```

`findOneAndDelete` runs as a single operation at the MongoDB level, eliminating any race condition window.

---

## 9. Security Implementation

### 9.1 Password Security — bcrypt

```js
// bcryptjs with 10 salt rounds
const salt = await bcrypt.genSalt(10);
this.password = await bcrypt.hash(this.password, salt);
```

**Why bcrypt specifically?**
- Bcrypt is a **slow hashing algorithm** — by design. `genSalt(10)` means 2^10 = 1024 hashing rounds.
- This makes brute-force attacks expensive — cracking one password takes 65ms instead of microseconds.
- Bcrypt includes a **salt** (random bytes) in every hash, so identical passwords produce different hashes. This defeats rainbow table attacks.
- `bcryptjs` is a pure-JavaScript implementation — no native bindings needed, works across all platforms.

**bcrypt hash format:**
```
$2a$10$N9qo8uLOickgx2ZMRZoMyeIjZAgcfl7p92ldGxad68LJZdL17lhWy
  │   │  └── 53-char hash
  │   └── 10 salt rounds
  └── algorithm version
```

### 9.2 JWT (JSON Web Token) Architecture

```js
// Sign on login — embed user ID
const token = jwt.sign(
  { id: user._id },           // payload
  process.env.JWT_SECRET,     // secret
  { expiresIn: '1d' }         // expiry
);

// Verify on every protected request
const decoded = jwt.verify(token, process.env.JWT_SECRET);
req.user = decoded;  // { id: '...', iat: ..., exp: ... }
```

**JWT Structure (3 parts, Base64-encoded, separated by `.`):**
```
Header.Payload.Signature
eyJhbGciOiJIUzI1NiJ9.eyJpZCI6IjY2YWIifQ.xyzSignature
```
- **Header:** Algorithm (HS256)
- **Payload:** `{ id: user._id, iat: (issued at), exp: (expires at) }`
- **Signature:** HMAC-SHA256 of Header+Payload using `JWT_SECRET`

**Why JWTs are stateless:**
The server doesn't store tokens. Verification is done by recomputing the signature using `JWT_SECRET`. If it matches the signature in the token, the token is valid. No database lookup needed per request.

**Limitation: JWTs can't be revoked before expiry.** If a token is stolen, it's valid until `exp`. The fix is either short expiry times + refresh tokens, or a server-side token blacklist (using Redis). This project uses 1-day expiry as a practical trade-off.

### 9.3 NoSQL Injection Prevention

MongoDB operators like `$gt`, `$regex`, `$where` can be injected through `req.body` if user input is directly used as a query condition.

**Vulnerable code (do NOT do this):**
```js
// If req.body.email = { $gt: "" }, this matches ALL users
const user = await User.findOne({ email: req.body.email });
```

**This project's defense:**
```js
function escapeRegex(value) {
  return value.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
}
const safeExactRegex = new RegExp(`^\\s*${escapeRegex(loginId)}\\s*$`, 'i');
```

By constructing regex patterns from the escaped string (not using the input as a MongoDB query operator), injection is prevented. The regex only matches literal strings, not operator objects.

### 9.4 Horizontal Privilege Escalation Prevention

Every diary query includes `userId: req.user.id` — the server-controlled user ID from the JWT, never from `req.body` or `req.params`.

```js
// A user requesting /api/diary/update/66a12345... must own that entry
const entry = await DiaryEntry.findOne({
  _id: req.params.id,   // the requested entry
  userId: req.user.id   // AND it must belong to the authenticated user
});
```

If `entry` is `null`, the response is `404 Not Found` — not `403 Forbidden`. This is intentional: revealing `403` would tell an attacker that the entry exists but is owned by someone else. `404` leaks no information.

---

## 10. Express Router Patterns

### 10.1 `express.Router()` — Modular Routes

```js
// authRoutes.js
const router = express.Router();

router.post('/register', async (req, res) => { ... });
router.post('/login',    async (req, res) => { ... });

module.exports = router;

// server.js — mount with prefix
app.use('/api/auth', authRoutes);
```

`express.Router()` creates a mini Express app with its own middleware and routes. It's mounted in `server.js` with a prefix, so `/register` in the router becomes `/api/auth/register` in the full app.

**Benefits:** Routes are modular, separately testable, and follow the Single Responsibility Principle. Adding a new feature means creating a new router file, not modifying `server.js`.

### 10.2 Route Parameters (`req.params`)

```js
router.put('/update/:id', authMiddleware, async (req, res) => {
  const entry = await DiaryEntry.findOne({ _id: req.params.id, ... });
});

router.delete('/:id/unlink-document/:docId', authMiddleware, async (req, res) => {
  // req.params.id     = diary entry ID
  // req.params.docId  = linked document ID
});
```

`:id` and `:docId` are named URL parameters. Express parses them from the URL and makes them available via `req.params`.

### 10.3 Middleware Applied Per-Route vs Globally

```js
// Global middleware — applies to ALL routes
app.use(cors());
app.use(express.json());

// Per-route middleware — applies to ONE route only
router.get('/all', authMiddleware, async (req, res) => { ... });
```

Auth middleware is applied per-route (not globally) because public routes (`/register`, `/login`) must not require authentication.

---

## 11. Environment Variables

```
# legailybackend/.env
MONGO_URI=mongodb+srv://<username>:<password>@cluster0.mongodb.net/legaily
JWT_SECRET=super123
COHERE_API_KEY=<YOUR_COHERE_API_KEY>
```

**`%40` in the connection string:**
The password `Abhi@123` contains `@` — a character that's a delimiter in MongoDB connection strings. Percent-encoding `@` as `%40` prevents the MongoDB URI parser from misinterpreting the `@` in the password as the host separator. The server.js code even warns developers about this:
```js
const ats = mongoUri.match(/@/g) || [];
if (ats.length !== 1) {
  console.warn('If your password contains @, use %40 instead');
}
```

**`dotenv` loading:**
```js
require('dotenv').config({ path: path.join(__dirname, '.env') });
```
`dotenv` reads `.env` and sets each key as `process.env.KEY`. This keeps secrets out of source code and makes environment-specific configuration (dev/staging/prod) easy.

**Security note:** `.env` is in `.gitignore` — secrets are never committed to version control.

---

## 12. Node.js Module System (CommonJS)

The project uses CommonJS (the original Node.js module system):

```js
// Export
module.exports = authMiddleware;    // from middleware
module.exports = mongoose.model('User', userSchema);  // from model

// Import
const authMiddleware = require('../middleware/authMiddleware');
const User           = require('../models/User');
const { path }       = require('path');   // named export from built-in module
```

**`module.exports` vs `exports`:**
- `module.exports` is the actual exported object. You can replace it entirely.
- `exports` is a shorthand reference to `module.exports`. If you reassign `exports = something`, the reference breaks and the module exports an empty object.
- Always use `module.exports` when exporting a single thing (a class, a function, an object).

**Built-in modules used:**
- `path` — `path.join(__dirname, '.env')` for cross-platform file paths
- `process` — `process.env.JWT_SECRET` for environment variables

---

## 13. Node.js Event-Driven Architecture

```js
// server.js — event listener on the connection
mongoose.connection.once('open', () => {
  console.log('✅ MongoDB connection is open to database:', mongoose.connection.name);
});
```

Node.js is built on an event loop. MongoDB connections emit events (`open`, `close`, `error`). `.once('open', callback)` registers a **one-time listener** that fires when the connection is established. This is the **Observer/EventEmitter pattern** — the foundation of Node.js's non-blocking I/O model.

---

## 14. Interview Q&A — With Legaily Answers

---

**Q: What is middleware in Express? How did you use it?**

> Middleware is a function that takes `(req, res, next)` and sits in the request pipeline. I have three types in this project: (1) Global middleware — `cors()` adds CORS headers to every response, `express.json()` parses JSON request bodies. (2) Per-route middleware — `authMiddleware` verifies the JWT and attaches `req.user` before protected routes run. (3) The middleware itself uses `next()` to pass control forward, or sends a response to terminate the chain.

---

**Q: How does JWT authentication work in your project?**

> On login, I call `jwt.sign({ id: user._id }, JWT_SECRET, { expiresIn: '1d' })` to create a signed token. The client stores this in localStorage and sends it as `Authorization: Bearer <token>` on every subsequent request. My `authMiddleware` calls `jwt.verify(token, JWT_SECRET)` — this verifies the signature cryptographically. If valid, it decodes the payload and sets `req.user = decoded`. No database lookup is needed per request — that's what makes it stateless.

---

**Q: Why do you hash passwords with bcrypt? Why 10 rounds?**

> Bcrypt is a purposefully slow hashing algorithm — 10 rounds means 2^10 = 1024 iterations. This makes brute-force attacks impractical: cracking one password takes ~65ms, so cracking a million passwords would take months on a single machine. Bcrypt also automatically salts each hash, so two users with the same password have different hashes. MD5 or SHA-256 should never be used for passwords — they're too fast and have no salt.

---

**Q: What is a Mongoose pre-save hook and why did you use it?**

> A pre-save hook runs automatically before every `.save()` on a document. I used it to hash passwords: `userSchema.pre('save', async function(next) { ... })`. The key check is `this.isModified('password')` — it skips re-hashing if only other fields changed. The advantage over hashing in the controller is that it's automatic — any code path that saves a user will always hash the password. It's impossible to accidentally save a plaintext password.

---

**Q: How do you prevent horizontal privilege escalation (one user accessing another's data)?**

> Every diary query includes `userId: req.user.id` as a filter condition. `req.user.id` comes from the verified JWT — the server controls it, not the client. So even if user A sends a request with user B's diary entry ID, the query `findOne({ _id: req.params.id, userId: req.user.id })` returns `null` because the `userId` doesn't match, and I return a 404.

---

**Q: What is the difference between `findOne` and `findOneAndDelete`?**

> `findOne` returns the document without modifying it. `findOneAndDelete` atomically finds and deletes the document in a single database operation. Using two separate operations (`findOne` then `deleteOne`) creates a race condition window where another request could modify the document between the two calls. `findOneAndDelete` eliminates this race condition.

---

**Q: How does NoSQL injection work and how did you prevent it?**

> In MongoDB, query operators like `$gt`, `$regex` can be injected through user input. For example, sending `email: { $gt: "" }` as JSON would match all users. I prevent this by never using raw user input as a query value. Instead, I use `escapeRegex()` to escape all special characters from the input, then construct a regex pattern from it. The regex only matches literal strings, not MongoDB operator objects.

---

**Q: Why do you use embedded documents for `linkedDocuments` instead of a separate collection?**

> Linked documents are always accessed alongside their parent diary entry — there's no use case where you'd query documents independently. Embedding means a single MongoDB read gets both the entry and its documents. Referencing would require two reads: the entry, then a `populate()` call. Embedding also makes writes atomic — adding a document to an entry is one `save()`, not two separate operations that could partially fail.

---

**Q: What is `express.json()` and what happens without it?**

> `express.json()` is built-in Express middleware that parses incoming request bodies with `Content-Type: application/json`. It populates `req.body` with the parsed JavaScript object. Without it, `req.body` is always `undefined`, and all `const { username, email } = req.body` destructuring would fail silently.

---

**Q: Why does the MongoDB URI use `%40` for the `@` in the password?**

> MongoDB connection strings use `@` as the delimiter between credentials and hostname. If the password contains a literal `@`, the URI parser would misinterpret it as the host separator. Percent-encoding `@` as `%40` tells the URI parser this is a literal character, not a delimiter. The project even validates this: it counts `@` symbols in the URI and warns if there's more than one.

---

**Q: What is `async/await` and how does it differ from callbacks?**

> `async/await` is syntactic sugar over Promises. An `async` function always returns a Promise. `await` pauses execution inside the `async` function until the awaited Promise resolves, then returns its value. Compared to callbacks: callbacks lead to deeply nested "callback hell" where error handling is spread across levels. `async/await` with `try/catch` reads like synchronous code while being non-blocking — the event loop is free to handle other requests while waiting for I/O.

---

## 15. Tech Stack Summary

| Technology | Version | Purpose |
|---|---|---|
| Node.js | (system) | JavaScript runtime |
| Express | 5.1.0 | HTTP server + routing |
| Mongoose | 8.15.0 | MongoDB ODM |
| MongoDB Atlas | Cloud | Database (hosted) |
| bcryptjs | 3.0.2 | Password hashing |
| jsonwebtoken | 9.0.2 | JWT signing + verification |
| cors | 2.8.5 | Cross-origin request handling |
| dotenv | 16.5.0 | Environment variable loading |

---

## 16. What to Highlight About Architecture Choices

When asked "what would you improve?", here are honest, thoughtful answers:

| Current | Improvement | Why |
|---|---|---|
| In-memory nothing | **Redis token blacklist** | JWTs can't be revoked; Redis allows instant invalidation on logout |
| No refresh tokens | **Refresh token rotation** | 1-day access tokens + short-lived refresh tokens is more secure |
| No input validation | **`express-validator` or Zod** | `req.body` is trusted as-is; schema validation would catch type errors early |
| No rate limiting | **`express-rate-limit`** | Login endpoint is vulnerable to brute-force attacks |
| `cors()` wildcard | **Specific origins** | `cors({ origin: 'https://legaily.com' })` is production-safe |
| No global error handler | **Express error middleware** | `app.use((err, req, res, next) => { ... })` catches unhandled errors uniformly |
| `console.log` logging | **Winston or Pino** | Structured JSON logs, log levels, log rotation for production |
