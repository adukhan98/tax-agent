import { mutation, query } from "./_generated/server";
import { v } from "convex/values";
import { requireReturnOwner } from "./auth";

export const saveChatMessage = mutation({
  args: {
    returnId: v.id("taxReturns"),
    role: v.union(v.literal("user"), v.literal("assistant")),
    content: v.string()
  },
  handler: async (ctx, args) => {
    await requireReturnOwner(ctx, args.returnId);
    return await ctx.db.insert("chatMessages", {
      returnId: args.returnId,
      role: args.role,
      content: args.content,
      createdAt: Date.now()
    });
  }
});

export const getChatHistory = query({
  args: {
    returnId: v.id("taxReturns")
  },
  handler: async (ctx, args) => {
    await requireReturnOwner(ctx, args.returnId);
    return await ctx.db
      .query("chatMessages")
      .withIndex("by_return", (q) => q.eq("returnId", args.returnId))
      .collect();
  }
});
