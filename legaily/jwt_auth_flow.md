# Legaily — JWT Authentication Flow with Files

## Overview

Authentication in Legaily follows a **3-phase stateless JWT pattern**:

| Phase | When | Files |
|-------|------|-------|
| **Phase 1** — Signup | One-time registration | `Signup.jsx`, `authRoutes.js`, `User.js` |
| **Phase 2** — Login (JWT Created) | Every login | `Login.jsx`, `authRoutes.js`, `authController.js` |
| **Phase 3** — Protected Routes (JWT Verified) | Every authenticated request | `authMiddleware.js`, `diaryRoutes.js` |

> [!IMPORTANT]
> JWT is **stateless** — the server never stores sessions. The user's identity lives entirely inside the signed token sent with every request.

---

## What is JWT?

**JWT (JSON Web Token)** is a compact, signed token with 3 parts separated by dots:

```
eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9   ← Header  (algorithm + type)
.eyJpZCI6IjY2NGZhYjEyMzQ1NiIsImlhdCI6MTcxNjAwMDAwMH0  ← Payload (user data)
.SflKxwRJSMeKKF2QT4fwpMeJf36POk6yJV_adQssw5c           ← Signature (tamper-proof)
```

The **payload** in Legaily contains:
```json
{
  "id": "<MongoDB user._id>",
  "iat": 1716000000,
  "exp": 1716086400
}
```
- `iat` = issued at timestamp
- `exp` = expiry (1 day from login)
- Signed with `JWT_SECRET` from `.env` — **cannot be forged or tampered with**

---

## PHASE 1 — Signup (Password is Hashed, Never Stored Plain)

**Files involved:**
- [`src/pages/Signup.jsx`](file:///Users/piyushkhandelwal/Desktop/Legaily/legaily/src/pages/Signup.jsx) — Frontend form
- [`legailybackend/routes/authRoutes.js`](file:///Users/piyushkhandelwal/Desktop/Legaily/legaily/legailybackend/routes/authRoutes.js) — `/register` endpoint
- [`legailybackend/models/User.js`](file:///Users/piyushkhandelwal/Desktop/Legaily/legaily/legailybackend/models/User.js) — Schema + bcrypt hook

### Step-by-Step

**1. User fills the Signup form → POST `/api/auth/register`**

```js
// authRoutes.js — Lines 12–33
router.post('/register', async (req, res) => {
  const { username, email, password, role } = req.body;

  const existingUser = await User.findOne({ email });
  if (existingUser)
    return res.status(400).json({ message: 'Email already registered' });

  const user = new User({ username, email, password, role: role || 'client' });
  await user.save();   // ← triggers pre-save hook below
  res.status(201).json({ message: 'User registered successfully' });
});
```

**2. `User.js` pre-save hook auto-fires — bcrypt hashes the password**

```js
// User.js — Lines 13–18
userSchema.pre('save', async function (next) {
  if (!this.isModified('password')) return next();
  const salt = await bcrypt.genSalt(10);           // generate random salt
  this.password = await bcrypt.hash(this.password, salt);  // hash the password
  next();
});
```

> [!NOTE]
> **bcrypt salt rounds = 10** means the hashing is run 2^10 = 1024 times, making brute-force attacks computationally expensive. The plain password is **never stored** in MongoDB.

**3. MongoDB stores the user**

```
{
  username: "piyush",
  email:    "piyush@gmail.com",
  password: "$2a$10$Abc...xyz",   ← bcrypt hash, NOT plain text
  role:     "lawyer"
}
```

**User Roles supported:**
```js
// User.js — Line 9
role: { type: String, enum: ['admin', 'lawyer', 'client', 'judge'], default: 'client' }
```

---

## PHASE 2 — Login (JWT is Created and Signed)

**Files involved:**
- [`src/pages/Login.jsx`](file:///Users/piyushkhandelwal/Desktop/Legaily/legaily/src/pages/Login.jsx) — Frontend login form
- [`legailybackend/routes/authRoutes.js`](file:///Users/piyushkhandelwal/Desktop/Legaily/legaily/legailybackend/routes/authRoutes.js) — `/login` endpoint
- [`legailybackend/controllers/authController.js`](file:///Users/piyushkhandelwal/Desktop/Legaily/legaily/legailybackend/controllers/authController.js) — Alternative login controller
- [`legailybackend/config/api.js`](file:///Users/piyushkhandelwal/Desktop/Legaily/legaily/src/config/api.js) — API endpoint mapping

### Step-by-Step

**1. User types credentials → Login.jsx sends POST**

```js
// Login.jsx — Lines 13–41
const handleSubmit = async (e) => {
  e.preventDefault();
  const response = await fetch(API.auth.login, {   // http://localhost:5001/api/auth/login
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ identifier, password }),
  });

  const data = await response.json();

  if (response.ok) {
    localStorage.setItem('token',    data.token);        // ← JWT stored here
    localStorage.setItem('role',     data.user.role);
    localStorage.setItem('username', data.user.username);
    navigate('/');   // redirect to home
  }
};
```

**2. Backend finds user (supports login by email, username, or email prefix)**

```js
// authRoutes.js — Lines 50–68
const candidates = await User.find({
  $or: [
    { email:    safeExactRegex },      // full email match
    { username: safeExactRegex },      // username match (case-insensitive)
    { email:    safeEmailPrefixRegex } // email prefix before @ match
  ],
}).limit(10);
```

**3. bcrypt verifies the password**

```js
// authRoutes.js — Lines 74–80
for (const candidate of matchingCandidates) {
  const ok = await bcrypt.compare(password, candidate.password);
  if (ok) { user = candidate; break; }
}
if (!user) return res.status(400).json({ message: 'Invalid credentials' });
```

**4. JWT is created and signed**

```js
// authRoutes.js — Lines 85–87
const token = jwt.sign(
  { id: user._id },          // payload: only MongoDB user ID
  process.env.JWT_SECRET,    // secret key from .env
  { expiresIn: '1d' }        // token valid for 1 day
);
```

**5. Server responds with token + user info**

```js
// authRoutes.js — Lines 89–96
res.status(200).json({
  token,
  user: {
    username: user.username,
    email:    user.email,
    role:     user.role,     // "lawyer" / "judge" / "client" / "admin"
  },
});
```

**6. Frontend stores token in localStorage**

```
localStorage:
  token    → "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..."
  role     → "lawyer"
  username → "piyush"
```

---

## PHASE 3 — Protected Routes (JWT is Verified on Every Request)

**Files involved:**
- [`legailybackend/middleware/authMiddleware.js`](file:///Users/piyushkhandelwal/Desktop/Legaily/legaily/legailybackend/middleware/authMiddleware.js) — JWT gatekeeper
- [`legailybackend/routes/diaryRoutes.js`](file:///Users/piyushkhandelwal/Desktop/Legaily/legaily/legailybackend/routes/diaryRoutes.js) — Protected route example
- [`legailybackend/server.js`](file:///Users/piyushkhandelwal/Desktop/Legaily/legaily/legailybackend/server.js) — Route mounting

### Step-by-Step

**1. Frontend attaches token to every protected request**

```js
// Any frontend fetch to a protected route:
fetch('http://localhost:5001/api/diary/all', {
  headers: { 'Authorization': `Bearer ${localStorage.getItem('token')}` }
});
```

**2. `authMiddleware.js` acts as a gatekeeper**

```js
// authMiddleware.js — Lines 3–18
const authMiddleware = (req, res, next) => {
  const token = req.header('Authorization');

  if (!token)
    return res.status(401).json({ message: 'No token, authorization denied' });

  try {
    const formattedToken = token.startsWith('Bearer ') ? token.slice(7) : token;
    const decoded = jwt.verify(formattedToken, process.env.JWT_SECRET);
    // decoded = { id: "<user._id>", iat: ..., exp: ... }
    req.user = decoded;   // ← inject user into request
    next();               // ← proceed to the actual route handler
  } catch (err) {
    res.status(401).json({ message: 'Token is not valid' });
  }
};
```

**What `jwt.verify()` checks:**
- ✅ Is the signature valid? (tamper check)
- ✅ Has the token expired? (exp check)
- ✅ Was it signed with the correct JWT_SECRET?

**3. Protected routes use `req.user.id` — no extra DB lookup needed**

```js
// diaryRoutes.js — all routes protected by authMiddleware
router.get('/all',           authMiddleware, async (req, res) => {
  const entries = await DiaryEntry.find({ userId: req.user.id }); // ← from JWT
  res.json(entries);
});

router.post('/create',       authMiddleware, async (req, res) => {
  const newEntry = new DiaryEntry({ ...req.body, userId: req.user.id });
  await newEntry.save();
});

router.put('/update/:id',    authMiddleware, async (req, res) => {
  const entry = await DiaryEntry.findOne({ _id: req.params.id, userId: req.user.id });
  // userId check ensures users can only edit THEIR OWN entries
});

router.delete('/delete/:id', authMiddleware, async (req, res) => {
  const entry = await DiaryEntry.findOneAndDelete({ _id: req.params.id, userId: req.user.id });
});
```

> [!NOTE]
> The `userId: req.user.id` check in every query is **Role-Based Data Isolation** — a user can only read/write/delete their own diary entries even if they know another user's entry ID.

**4. Server mounts routes**

```js
// server.js — Lines 40–41
app.use('/api/auth',  authRoutes);   // public  — no JWT needed
app.use('/api/diary', diaryRoutes);  // protected — every route requires JWT
```

---

## Full Flow Summary

```
═══════════════════════════════════════════════
PHASE 1 — SIGNUP
═══════════════════════════════════════════════
Signup.jsx
  → POST /api/auth/register
      → authRoutes.js checks duplicate email
      → new User({ username, email, password, role })
      → user.save() triggers User.js pre('save') hook
          → bcrypt.genSalt(10) + bcrypt.hash(pw, salt)
          → hashed password saved to MongoDB
      → Response: "User registered successfully"

═══════════════════════════════════════════════
PHASE 2 — LOGIN
═══════════════════════════════════════════════
Login.jsx
  → POST /api/auth/login  { identifier, password }
      → authRoutes.js finds user by email/username
      → bcrypt.compare(enteredPw, storedHash)
          ↳ Mismatch → 400 "Invalid credentials"
          ↳ Match    ↓
      → jwt.sign({ id: user._id }, JWT_SECRET, { expiresIn: '1d' })
      → Response: { token, user: { username, email, role } }
  → localStorage: token, role, username

═══════════════════════════════════════════════
PHASE 3 — PROTECTED REQUEST (e.g. Diary)
═══════════════════════════════════════════════
Frontend
  → GET /api/diary/all
    Header: Authorization: Bearer eyJ...
        │
        ▼
authMiddleware.js
  → jwt.verify(token, JWT_SECRET)
      ↳ Invalid/expired → 401 "Token is not valid"
      ↳ Valid           ↓
  → req.user = { id: "<MongoDB _id>" }
  → next()
        │
        ▼
diaryRoutes.js
  → DiaryEntry.find({ userId: req.user.id })
  → Response: user's diary entries only
```

---

## Why JWT is Better Than Sessions (For Interviews)

| | **Session-Based** | **JWT (Legaily uses this)** |
|--|--|--|
| Server stores state? | ✅ Yes (session DB) | ❌ No (stateless) |
| Scales easily? | ❌ Needs sticky sessions | ✅ Any server can verify |
| Token expiry | Server controls | Baked into token (`exp`) |
| Mobile/API friendly | ❌ Cookie issues | ✅ Works with any client |
| Security | Session hijacking risk | Signature verification |

---

## File Reference Table

| # | File | Role |
|---|------|------|
| 1 | [`Login.jsx`](file:///Users/piyushkhandelwal/Desktop/Legaily/legaily/src/pages/Login.jsx) | Frontend login form — sends credentials, stores JWT in localStorage |
| 2 | [`Signup.jsx`](file:///Users/piyushkhandelwal/Desktop/Legaily/legaily/src/pages/Signup.jsx) | Frontend signup form — sends new user data |
| 3 | [`src/config/api.js`](file:///Users/piyushkhandelwal/Desktop/Legaily/legaily/src/config/api.js) | Maps `API.auth.login` → `http://localhost:5001/api/auth/login` |
| 4 | [`authRoutes.js`](file:///Users/piyushkhandelwal/Desktop/Legaily/legaily/legailybackend/routes/authRoutes.js) | `/register` + `/login` — user lookup, bcrypt, jwt.sign |
| 5 | [`authController.js`](file:///Users/piyushkhandelwal/Desktop/Legaily/legaily/legailybackend/controllers/authController.js) | Alternative login controller (same logic, used via controller pattern) |
| 6 | [`User.js`](file:///Users/piyushkhandelwal/Desktop/Legaily/legaily/legailybackend/models/User.js) | MongoDB schema — pre-save bcrypt hook, comparePassword method, role enum |
| 7 | [`authMiddleware.js`](file:///Users/piyushkhandelwal/Desktop/Legaily/legaily/legailybackend/middleware/authMiddleware.js) | JWT gatekeeper — verifies token, injects `req.user` |
| 8 | [`diaryRoutes.js`](file:///Users/piyushkhandelwal/Desktop/Legaily/legaily/legailybackend/routes/diaryRoutes.js) | All routes protected by `authMiddleware` — data isolated by `userId` |
| 9 | [`server.js`](file:///Users/piyushkhandelwal/Desktop/Legaily/legaily/legailybackend/server.js) | Mounts `/api/auth` (public) + `/api/diary` (protected) on port 5001 |

---

> **Interview one-liner:** *"After login, the Node.js server signs a JWT with the user's MongoDB ID and a secret key. The token is stored in React's localStorage and sent as a Bearer header on every subsequent request. The authMiddleware verifies the signature and injects req.user — no session store or DB lookup is needed on each request. That's what makes it stateless and scalable."*
