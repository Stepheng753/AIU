const fs = require('fs');
const path = require('path');

const DEFAULT_TOKEN_PATH = path.join(__dirname, '../../keys/gmail_token.json');

async function sendEmail(to, subject, text) {
  // Tests only send when they point at their own token file, so a real one is never used
  const tokenPath = process.env.GMAIL_TOKEN_PATH || (process.env.NODE_ENV === 'test' ? null : DEFAULT_TOKEN_PATH);
  if (!tokenPath) return;
  if (!fs.existsSync(tokenPath)) {
    console.warn('Email not sent: run scripts/authorize_gmail.js to set up Gmail.');
    return;
  }
  const { client_id, client_secret, refresh_token } = JSON.parse(fs.readFileSync(tokenPath, 'utf8'));

  const tokenRes = await fetch('https://oauth2.googleapis.com/token', {
    method: 'POST',
    body: new URLSearchParams({ client_id, client_secret, refresh_token, grant_type: 'refresh_token' })
  });
  const tokenData = await tokenRes.json();
  if (!tokenRes.ok) throw new Error(`Gmail authorization failed: ${tokenData.error}`);

  const message = [
    `To: ${to}`,
    `Subject: ${subject}`,
    'Content-Type: text/plain; charset=utf-8',
    'Content-Transfer-Encoding: base64',
    '',
    Buffer.from(text).toString('base64')
  ].join('\r\n');

  const res = await fetch('https://gmail.googleapis.com/gmail/v1/users/me/messages/send', {
    method: 'POST',
    headers: { 'Authorization': `Bearer ${tokenData.access_token}`, 'Content-Type': 'application/json' },
    body: JSON.stringify({ raw: Buffer.from(message).toString('base64url') })
  });
  if (!res.ok) throw new Error(`Gmail send failed with status ${res.status}`);
}

module.exports = { sendEmail };
