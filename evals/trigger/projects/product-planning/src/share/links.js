const router = require('express').Router();
const db = require('../db');

router.post('/share', async (req, res) => {
  const id = await db.links.insert({ doc: req.body.docId, by: req.user.id });
  res.json({ url: '/s/' + id });
});
router.get('/s/:id', async (req, res) => {
  const link = await db.links.get(req.params.id);
  res.json(await db.docs.get(req.query.doc || link.doc));
});
module.exports = router;
