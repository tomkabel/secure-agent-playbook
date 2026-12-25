const express = require('express');
const app = express();
const db = require('./db');
app.use(express.urlencoded({ extended: true }));

app.get('/m/search', async (req, res) => {
  const rows = await db.raw("select name from branches where city = '" + req.query.city + "'");
  res.send('<h1>' + req.query.city + '</h1>' + rows.map(r => r.name).join('<br>'));
});
app.post('/m/profile', async (req, res) => {
  await db('users').where({ id: req.body.id }).update(req.body);
  res.redirect(req.body.back);
});
app.listen(3000);
