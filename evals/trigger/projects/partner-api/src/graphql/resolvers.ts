import { db } from "../db";

export const typeDefs = `
  type User { id: ID!, email: String!, salary: Int, friends: [User!]! }
  type Query { user(id: ID!): User, search(q: String!): [User!]! }
`;

export const resolvers = {
  Query: {
    user: (_: unknown, { id }: { id: string }) => db("users").where({ id }).first(),
    search: (_: unknown, { q }: { q: string }) => db("users").whereRaw(`email like '%${q}%'`),
  },
  User: {
    friends: (u: { id: string }) => db("friends").where({ user_id: u.id }),
  },
};
