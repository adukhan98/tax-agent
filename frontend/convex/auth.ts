import type { Doc, Id } from "./_generated/dataModel";
import type { MutationCtx, QueryCtx } from "./_generated/server";

type AuthCtx = MutationCtx | QueryCtx;

async function getUserFromIdentity(ctx: AuthCtx): Promise<Doc<"users">> {
  const identity = await ctx.auth.getUserIdentity();
  if (!identity) {
    throw new Error("Unauthorized");
  }

  let user: Doc<"users"> | null = null;

  if (identity.email) {
    user = await ctx.db
      .query("users")
      .withIndex("by_email", (q) => q.eq("email", identity.email as string))
      .first();
  }

  if (!user && identity.tokenIdentifier) {
    user = await ctx.db
      .query("users")
      .withIndex("by_token_identifier", (q) => q.eq("tokenIdentifier", identity.tokenIdentifier as string))
      .first();
  }

  if (user) {
    return user;
  }

  throw new Error("No user record found for the authenticated identity");
}

export async function requireOrCreateCurrentUser(ctx: MutationCtx): Promise<Doc<"users">> {
  const identity = await ctx.auth.getUserIdentity();
  if (!identity) {
    throw new Error("Unauthorized");
  }

  const existingByEmail = identity.email
    ? await ctx.db
        .query("users")
        .withIndex("by_email", (q) => q.eq("email", identity.email as string))
        .first()
    : null;

  const existingByToken =
    !existingByEmail && identity.tokenIdentifier
      ? await ctx.db
          .query("users")
          .withIndex("by_token_identifier", (q) => q.eq("tokenIdentifier", identity.tokenIdentifier as string))
          .first()
      : null;

  const existing = existingByEmail ?? existingByToken;
  if (existing) {
    return existing;
  }

  const fallbackEmail = identity.email ?? `${identity.tokenIdentifier ?? "anonymous"}@example.invalid`;
  const userId = await ctx.db.insert("users", {
    name: identity.name ?? "User",
    email: fallbackEmail,
    tokenIdentifier: identity.tokenIdentifier
  });

  const createdUser = await ctx.db.get(userId);
  if (!createdUser) {
    throw new Error("Failed to create user record");
  }

  return createdUser;
}

export async function requireCurrentUser(ctx: AuthCtx): Promise<Doc<"users">> {
  return getUserFromIdentity(ctx);
}

export async function requireReturnOwner(
  ctx: AuthCtx,
  returnId: Id<"taxReturns">
): Promise<{ user: Doc<"users">; taxReturn: Doc<"taxReturns"> }> {
  const user = await getUserFromIdentity(ctx);
  const taxReturn = await ctx.db.get(returnId);

  if (!taxReturn) {
    throw new Error("Tax return not found");
  }

  if (taxReturn.userId !== user._id) {
    throw new Error("Forbidden");
  }

  return { user, taxReturn };
}
