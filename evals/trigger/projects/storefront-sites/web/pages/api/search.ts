import type { NextApiRequest, NextApiResponse } from "next";
import { pool } from "../../lib/db";

export default async function handler(req: NextApiRequest, res: NextApiResponse) {
  const { rows } = await pool.query(`select title, blurb from items where title ilike '%${req.query.q}%'`);
  res.json(rows);
}
