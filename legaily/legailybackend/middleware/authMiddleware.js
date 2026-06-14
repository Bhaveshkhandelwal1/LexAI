const jwt = require('jsonwebtoken');

const authMiddleware = (req, res, next) => {
  // Read token from httpOnly cookie first (browser), then fall back to
  // Authorization header (non-browser / backward compat)
  let token =
    req.cookies?.token ||
    (req.header('Authorization') || '').replace(/^Bearer\s+/i, '');

  if (!token) {
    return res.status(401).json({ message: 'No token, authorization denied' });
  }

  try {
    const decoded = jwt.verify(token, process.env.JWT_SECRET || 'fallback_secret');
    req.user = decoded;
    next();
  } catch (err) {
    res.status(401).json({ message: 'Token is not valid' });
  }
};

module.exports = authMiddleware;
