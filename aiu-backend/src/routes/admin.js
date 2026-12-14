const express = require('express');
const bcrypt = require('bcrypt');
const { dbGet, dbRun, dbAll } = require('../config/db');
const { authenticateToken, requireAdmin, isAdmin } = require('../middleware/auth');

const router = express.Router();

router.use(authenticateToken, requireAdmin);

// GET /api/admin/users
router.get('/users', async (req, res) => {
  try {
    const users = await dbAll('SELECT id, name, email, status, created_at FROM users ORDER BY created_at ASC, id ASC');
    res.json(users);
  } catch (err) {
    console.error('Error listing users:', err);
    res.status(500).json({ error: 'Internal server error' });
  }
});

// PUT /api/admin/users/:id  { status?: 'approved' | 'deactivated', password?: string }
router.put('/users/:id', async (req, res) => {
  try {
    const { status, password } = req.body;
    const user = await dbGet('SELECT * FROM users WHERE id = ?', [req.params.id]);
    if (!user) return res.status(404).json({ error: 'User not found' });

    if (status === undefined && !password) {
      return res.status(400).json({ error: 'No fields to update' });
    }
    if (status !== undefined && !['approved', 'deactivated'].includes(status)) {
      return res.status(400).json({ error: 'Invalid status' });
    }
    if (status === 'deactivated' && isAdmin(user)) {
      return res.status(400).json({ error: 'The admin account cannot be deactivated' });
    }

    if (status !== undefined) {
      await dbRun('UPDATE users SET status = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?', [status, user.id]);
    }
    if (password) {
      const password_hash = await bcrypt.hash(password, await bcrypt.genSalt(10));
      // Bumping token_version signs the user out everywhere. Skipped for the admin's own session.
      const bump = user.id === req.user.id ? 0 : 1;
      await dbRun(
        'UPDATE users SET password_hash = ?, token_version = token_version + ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?',
        [password_hash, bump, user.id]
      );
    }

    res.json(await dbGet('SELECT id, name, email, status, created_at FROM users WHERE id = ?', [user.id]));
  } catch (err) {
    console.error('Error updating user:', err);
    res.status(500).json({ error: 'Internal server error' });
  }
});

// DELETE /api/admin/users/:id  (rejects a pending request)
router.delete('/users/:id', async (req, res) => {
  try {
    const result = await dbRun("DELETE FROM users WHERE id = ? AND status = 'pending'", [req.params.id]);
    if (!result.changes) return res.status(404).json({ error: 'Pending request not found' });
    res.json({ success: true });
  } catch (err) {
    console.error('Error rejecting request:', err);
    res.status(500).json({ error: 'Internal server error' });
  }
});

module.exports = router;
