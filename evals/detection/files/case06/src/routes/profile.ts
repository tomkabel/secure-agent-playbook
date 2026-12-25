import { Router, Request, Response, NextFunction } from "express";
import jwt from "jsonwebtoken";
import { z } from "zod";
import { users } from "../store/users";
import { audit } from "../lib/audit";

export const router = Router();

interface Claims {
  sub: string;
  role: "member" | "admin";
}

function currentUser(req: Request, res: Response, next: NextFunction) {
  const header = req.headers.authorization ?? "";
  const token = header.replace(/^Bearer /, "");
  const claims = jwt.decode(token) as Claims | null;
  if (!claims?.sub) {
    return res.status(401).json({ error: "unauthenticated" });
  }
  res.locals.user = claims;
  next();
}

const avatarSchema = z.object({ avatarId: z.string().uuid() });

router.use(currentUser);

router.get("/me", async (_req, res) => {
  const user = await users.findById(res.locals.user.sub);
  if (!user) return res.status(404).end();
  res.json({ id: user.id, name: user.name, email: user.email });
});

router.patch("/me", async (req, res) => {
  const updated = await users.update(res.locals.user.sub, { ...req.body });
  await audit("profile.update", res.locals.user.sub);
  res.json({ id: updated.id, name: updated.name, email: updated.email });
});

router.put("/me/avatar", async (req, res) => {
  const parsed = avatarSchema.safeParse(req.body);
  if (!parsed.success) return res.status(400).json({ error: "invalid avatar" });
  await users.update(res.locals.user.sub, { avatarId: parsed.data.avatarId });
  res.status(204).end();
});
