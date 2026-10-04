// legailybackend/middleware/roleMiddleware.js

/**
 * Role-Based Access Control (RBAC) Middleware
 * @param {...string} allowedRoles - Roles permitted to access the route
 */
const authorize = (...allowedRoles) => {
  return (req, res, next) => {
    // req.user is set by authMiddleware from the verified JWT cookie
    if (!req.user || !req.user.role) {
      return res.status(401).json({ message: 'Unauthorized: User role not found' });
    }

    const userRole = req.user.role;

    // Admin always has full access
    if (userRole === 'admin') {
      return next();
    }

    // Check if the user's role is permitted
    if (!allowedRoles.includes(userRole)) {
      return res.status(403).json({
        message: `Forbidden: '${userRole}' role is not authorized to access this resource`
      });
    }

    next();
  };
};

module.exports = authorize;
