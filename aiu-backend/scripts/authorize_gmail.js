// One-time setup: node scripts/authorize_gmail.js
// Signs in to Google and saves a send-only Gmail token to keys/gmail_token.json
const fs = require('fs');
const path = require('path');
const http = require('http');
const crypto = require('crypto');
const { sendEmail } = require('../src/services/mailer');

const KEYS_DIR = path.join(__dirname, '../keys');
// Must match a redirect URI registered on the OAuth client
const REDIRECT_URI = 'http://localhost:5000/login_oauth';

const { web } = JSON.parse(fs.readFileSync(path.join(KEYS_DIR, 'google_oauth.json'), 'utf8'));
const state = crypto.randomBytes(16).toString('hex');

const authUrl = `${web.auth_uri}?${new URLSearchParams({
  client_id: web.client_id,
  redirect_uri: REDIRECT_URI,
  response_type: 'code',
  scope: 'https://www.googleapis.com/auth/gmail.send',
  access_type: 'offline',
  prompt: 'consent',
  state
})}`;

const server = http.createServer(async (req, res) => {
  const url = new URL(req.url, REDIRECT_URI);
  const code = url.searchParams.get('code');
  if (!code || url.searchParams.get('state') !== state) {
    res.writeHead(400).end('Invalid request');
    return;
  }

  try {
    const tokenRes = await fetch(web.token_uri, {
      method: 'POST',
      body: new URLSearchParams({
        code,
        client_id: web.client_id,
        client_secret: web.client_secret,
        redirect_uri: REDIRECT_URI,
        grant_type: 'authorization_code'
      })
    });
    const data = await tokenRes.json();
    if (!data.refresh_token) throw new Error(data.error || 'No refresh token returned');

    fs.writeFileSync(
      path.join(KEYS_DIR, 'gmail_token.json'),
      JSON.stringify({ client_id: web.client_id, client_secret: web.client_secret, refresh_token: data.refresh_token }),
      { mode: 0o600 }
    );
    await sendEmail('stepheng753@gmail.com', 'AIU email is set up', 'You will be emailed when someone requests access.');
    res.end('Done. Check your inbox, then close this tab.');
    console.log('Saved keys/gmail_token.json and sent a test email.');
  } catch (err) {
    res.writeHead(500).end('Authorization failed, see the terminal.');
    console.error('Authorization failed:', err.message);
    process.exitCode = 1;
  }
  server.close();
  server.closeAllConnections();
});

server.listen(5000, () => console.log(`Open this URL and sign in:\n\n${authUrl}\n`));
