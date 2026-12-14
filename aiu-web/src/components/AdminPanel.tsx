import { useState, useEffect } from 'react';
import { ChevronDown, ChevronRight } from 'lucide-react';

interface AdminPanelProps {
  adminId: number;
  token: string | null;
  apiURL: string;
  onPendingChange: (count: number) => void;
}

interface ManagedUser {
  id: number;
  name: string;
  email: string;
  status: 'pending' | 'approved' | 'deactivated';
}

export default function AdminPanel({ adminId, token, apiURL, onPendingChange }: AdminPanelProps) {
  const [users, setUsers] = useState<ManagedUser[]>([]);
  const [passwordFor, setPasswordFor] = useState<number | null>(null);
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');
  const [showArchive, setShowArchive] = useState(false);

  const request = async (path: string, method = 'GET', body?: object) => {
    const res = await fetch(`${apiURL}/admin${path}`, {
      method,
      headers: { 'Content-Type': 'application/json', 'Authorization': `Bearer ${token}` },
      body: body && JSON.stringify(body)
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || 'Request failed');
    return data;
  };

  const loadUsers = () => request('/users')
    .then((list: ManagedUser[]) => {
      setUsers(list);
      onPendingChange(list.filter((u) => u.status === 'pending').length);
    })
    .catch((err) => setError(err.message));

  useEffect(() => {
    loadUsers();
  }, []);

  const act = async (message: string, id: number, method: string, body?: object) => {
    setError('');
    setSuccess('');
    try {
      await request(`/users/${id}`, method, body);
      setSuccess(message);
      setPasswordFor(null);
      await loadUsers();
    } catch (err) {
      setError((err as Error).message);
    }
  };

  const setStatus = (user: ManagedUser, status: 'approved' | 'deactivated') =>
    act(`${user.email} is now ${status}.`, user.id, 'PUT', { status });

  const pending = users.filter((u) => u.status === 'pending');
  const accounts = users.filter((u) => u.status === 'approved');
  const archived = users.filter((u) => u.status === 'deactivated');

  const userInfo = (u: ManagedUser) => (
    <div className="admin-user-info">
      <span className="admin-user-name">{u.name}</span>
      <span className="admin-user-email">{u.email}</span>
    </div>
  );

  const accountRow = (u: ManagedUser) => (
    <div className="admin-user" key={u.id}>
      {userInfo(u)}
      {/* The admin edits their own account under User Settings */}
      {u.id !== adminId && (passwordFor === u.id ? (
        <form
          className="settings-input-group"
          onSubmit={(e) => {
            e.preventDefault();
            act(`Password changed for ${u.email}.`, u.id, 'PUT', { password });
          }}
        >
          <input
            type="password"
            className="settings-input"
            autoComplete="new-password"
            placeholder="New password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            required
            autoFocus
          />
          <button type="submit" className="settings-action-btn settings-save-btn">Save</button>
          <button type="button" className="settings-action-btn settings-cancel-btn" onClick={() => setPasswordFor(null)}>
            Cancel
          </button>
        </form>
      ) : (
        <div className="admin-user-actions">
          <button className="settings-edit-btn" onClick={() => { setPasswordFor(u.id); setPassword(''); }}>
            Password
          </button>
          {u.status === 'approved' ? (
            <button
              className="settings-edit-btn"
              onClick={() => window.confirm(`Deactivate ${u.email}?`) && setStatus(u, 'deactivated')}
            >
              Deactivate
            </button>
          ) : (
            <button className="settings-edit-btn" onClick={() => setStatus(u, 'approved')}>Reactivate</button>
          )}
        </div>
      ))}
    </div>
  );

  return (
    <div className="settings-container">
      {error && <div className="error-banner" style={{ margin: 0 }}>{error}</div>}
      {success && <div className="success-banner">{success}</div>}

      <div className="settings-field-group">
        <label className="settings-field-label">Pending Requests</label>
        {pending.length === 0 && <span className="admin-user-email">No pending requests.</span>}
        {pending.map((u) => (
          <div className="admin-user" key={u.id}>
            {userInfo(u)}
            <div className="admin-user-actions">
              <button className="settings-edit-btn" onClick={() => setStatus(u, 'approved')}>Approve</button>
              <button
                className="settings-edit-btn"
                onClick={() => act(`Request from ${u.email} rejected.`, u.id, 'DELETE')}
              >
                Reject
              </button>
            </div>
          </div>
        ))}
      </div>

      <div className="settings-field-group">
        <label className="settings-field-label">Accounts</label>
        {accounts.map(accountRow)}
      </div>

      <div className="settings-field-group" style={{ borderBottom: 'none' }}>
        <button
          className="settings-field-label admin-archive-toggle"
          aria-expanded={showArchive}
          onClick={() => setShowArchive(!showArchive)}
        >
          {showArchive ? <ChevronDown size={16} /> : <ChevronRight size={16} />}
          Archive ({archived.length})
        </button>
        {showArchive && (archived.length === 0
          ? <span className="admin-user-email">No deactivated accounts.</span>
          : archived.map(accountRow))}
      </div>
    </div>
  );
}
