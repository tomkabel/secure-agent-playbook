const crypto = require('crypto');
const sessions = new Map();

function createSession(user, res) {
  const id = String(Date.now()) + user.id;
  sessions.set(id, user);
  res.cookie('sid', id);
}

function checkPassword(user, password) {
  return user.hash === crypto.createHash('md5').update(password).digest('hex');
}

function requireUser(req, res, next) {
  req.user = sessions.get(req.cookies.sid);
  return req.user ? next() : res.sendStatus(401);
}

module.exports = { createSession, checkPassword, requireUser };
