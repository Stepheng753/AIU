process.env.NODE_ENV = 'test';
process.env.DATABASE_PATH = ':memory:';
process.env.GEMINI_API_KEY = 'test_secret_key';
process.env.ADMIN_EMAIL = 'admin@test.com';

const fs = require('fs');
const os = require('os');
const path = require('path');
const request = require('supertest');
const { app, server, db } = require('../src/index');

describe('Approval Wall and Admin Endpoints Tests', () => {
  let adminToken = '';
  let userToken = '';
  let userId = null;

  const register = (email) => request(app)
    .post('/api/auth/register')
    .send({ name: 'Tester', email, password: 'password123' });
  const login = (email, password = 'password123') => request(app)
    .post('/api/auth/login')
    .send({ email, password });
  const as = (token, req) => req.set('Authorization', `Bearer ${token}`);
  const update = (id, body) => as(adminToken, request(app).put(`/api/admin/users/${id}`)).send(body);

  beforeAll(async () => {
    await new Promise((resolve) => setTimeout(resolve, 500));
    await register('admin@test.com');
    adminToken = (await login('admin@test.com')).body.token;
  });

  afterAll((done) => {
    server.close(() => db.close(done));
  });

  it('should hold new registrations as pending', async () => {
    const res = await register('user@test.com');
    expect(res.body.status).toBe('pending');
    userId = res.body.id;

    expect((await login('user@test.com')).status).toBe(403);
  });

  it('should email the admin about a new request', async () => {
    const tokenPath = path.join(os.tmpdir(), `gmail_token_${process.pid}.json`);
    fs.writeFileSync(tokenPath, '{}');
    process.env.GMAIL_TOKEN_PATH = tokenPath;
    const fetchSpy = jest.spyOn(global, 'fetch')
      .mockResolvedValue({ ok: true, json: async () => ({ access_token: 'x' }) });

    await register('mail@test.com');
    await new Promise((resolve) => setTimeout(resolve, 50));

    const { raw } = JSON.parse(fetchSpy.mock.calls[1][1].body);
    const message = Buffer.from(raw, 'base64url').toString();
    expect(message).toContain('To: admin@test.com');
    expect(Buffer.from(message.split('\r\n\r\n')[1], 'base64').toString()).toContain('mail@test.com');

    fetchSpy.mockRestore();
    delete process.env.GMAIL_TOKEN_PATH;
    fs.unlinkSync(tokenPath);
  });

  it('should let the admin approve a request', async () => {
    expect((await update(userId, { status: 'approved' })).status).toBe(200);

    const res = await login('user@test.com');
    expect(res.status).toBe(200);
    expect(res.body.user.isAdmin).toBe(false);
    userToken = res.body.token;
  });

  it('should block non-admins from admin routes and from claiming the admin email', async () => {
    expect((await as(userToken, request(app).get('/api/admin/users'))).status).toBe(403);
    const res = await as(userToken, request(app).put('/api/auth/me')).send({ email: 'ADMIN@test.com' });
    expect(res.status).toBe(400);
  });

  it('should sign the user out when the admin resets their password', async () => {
    expect((await update(userId, { password: 'resetpass123' })).status).toBe(200);
    expect((await as(userToken, request(app).get('/api/auth/me'))).status).toBe(403);
    userToken = (await login('user@test.com', 'resetpass123')).body.token;
    expect(userToken).toBeTruthy();
  });

  it('should cut off a deactivated account immediately', async () => {
    expect((await update(userId, { status: 'deactivated' })).status).toBe(200);
    expect((await as(userToken, request(app).get('/api/history'))).status).toBe(403);
    expect((await login('user@test.com', 'resetpass123')).status).toBe(403);
  });

  it('should not let the admin be deactivated', async () => {
    const me = await as(adminToken, request(app).get('/api/auth/me'));
    expect((await update(me.body.id, { status: 'deactivated' })).status).toBe(400);
  });

  it('should reject a pending request by deleting it', async () => {
    const { id } = (await register('nope@test.com')).body;
    expect((await as(adminToken, request(app).delete(`/api/admin/users/${id}`))).status).toBe(200);
    expect((await login('nope@test.com')).status).toBe(400);
  });
});
