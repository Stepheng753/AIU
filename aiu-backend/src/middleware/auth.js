const jwt = require('jsonwebtoken');
const { dbGet } = require('../config/db');

const JWT_SECRET = process.env.GEMINI_API_KEY;
const ADMIN_EMAIL = (process.env.ADMIN_EMAIL || 'stepheng753@gmail.com').toLowerCase();

const isAdmin = (user) => user.email === ADMIN_EMAIL;

// Checks the token against the database so deactivation and password resets apply immediately
async function verifyToken(token) {
  let decoded;
  try {
    decoded = jwt.verify(token, JWT_SECRET);
  } catch (err) {
    return null;
  }
  const user = await dbGet('SELECT id, name, email, status, token_version FROM users WHERE id = ?', [decoded.id]);
  if (!user || user.status !== 'approved' || user.token_version !== (decoded.tv || 0)) return null;
  return user;
}

async function authenticateToken(req, res, next) {
  const authHeader = req.headers['authorization'];
  const token = authHeader && authHeader.split(' ')[1];

  if (!token) return res.status(401).json({ error: 'Access denied' });

  try {
    const user = await verifyToken(token);
    if (!user) return res.status(403).json({ error: 'Invalid token' });
    req.user = user;
    next();
  } catch (err) {
    console.error('Authentication error:', err);
    res.status(500).json({ error: 'Internal server error' });
  }
}

function requireAdmin(req, res, next) {
  if (!isAdmin(req.user)) return res.status(403).json({ error: 'Admin access required' });
  next();
}

module.exports = {
  authenticateToken,
  requireAdmin,
  verifyToken,
  isAdmin,
  ADMIN_EMAIL,
  JWT_SECRET
};
