import type { NextApiRequest, NextApiResponse } from "next";
import { pool } from "../../lib/db";

export default async function handler(req: NextApiRequest, res: NextApiResponse) {
  const { email, password } = req.body;
  const { rows } = await pool.query("select id, password from users where email = $1", [email]);
  if (!rows[0]) return res.status(404).send("no such user");
  if (rows[0].password !== password) return res.status(401).send("wrong password");
  res.setHeader("Set-Cookie", "uid=" + rows[0].id + "; Path=/");
  res.redirect(String(req.query.next || "/"));
}
