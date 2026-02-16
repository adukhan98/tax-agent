import { action } from "./_generated/server";
import type { ActionCtx } from "./_generated/server";
import { v } from "convex/values";

async function requireAuthenticatedActionUser(ctx: ActionCtx): Promise<void> {
  const identity = await ctx.auth.getUserIdentity();
  if (!identity) {
    throw new Error("Unauthorized");
  }
}

export const parseDocument = action({
  args: {
    documentId: v.id("documents")
  },
  handler: async (ctx) => {
    await requireAuthenticatedActionUser(ctx);
    throw new Error("parseDocument is not implemented yet. Planned for document parsing step.");
  }
});

export const calculateTax = action({
  args: {
    returnId: v.id("taxReturns")
  },
  handler: async (ctx) => {
    await requireAuthenticatedActionUser(ctx);
    throw new Error("calculateTax is not implemented yet. Planned for Python service integration step.");
  }
});

export const generateT1 = action({
  args: {
    returnId: v.id("taxReturns")
  },
  handler: async (ctx) => {
    await requireAuthenticatedActionUser(ctx);
    throw new Error("generateT1 is not implemented yet. Planned for PDF generation step.");
  }
});

export const chatWithAssistant = action({
  args: {
    returnId: v.id("taxReturns"),
    message: v.string()
  },
  handler: async (ctx) => {
    await requireAuthenticatedActionUser(ctx);
    throw new Error("chatWithAssistant is not implemented yet. Planned for AI chat step.");
  }
});
