const router = require('express').Router();
const { db } = require('./db');
const { requireUser } = require('../auth/session');

router.get('/v1/invoices/:id', requireUser, async (req, res) => {
  res.json(await db('invoices').where({ id: req.params.id }).first());
});
router.patch('/users/me', requireUser, async (req, res) => {
  await db('users').where({ id: req.user.id }).update(req.body);
  res.sendStatus(204);
});
router.get('/v1/catalogue', async (req, res) => {
  res.json(await db('products').limit(req.query.limit || 100000));
});
router.get('/beta/users/export', async (req, res) => res.json(await db('users')));
router.delete('/v1/bookings/:id', async (req, res) => {
  await db('bookings').where({ id: req.params.id }).del();
  res.sendStatus(204);
});
module.exports = router;
