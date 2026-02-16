import { mutation, query } from "./_generated/server";
import { v } from "convex/values";
import { requireOrCreateCurrentUser, requireReturnOwner } from "./auth";

export const createReturn = mutation({
  args: {
    taxYear: v.number()
  },
  handler: async (ctx, args) => {
    const user = await requireOrCreateCurrentUser(ctx);
    const createdAt = Date.now();

    return await ctx.db.insert("taxReturns", {
      userId: user._id,
      taxYear: args.taxYear,
      status: "draft",
      createdAt
    });
  }
});

export const getReturn = query({
  args: {
    returnId: v.id("taxReturns")
  },
  handler: async (ctx, args) => {
    const { taxReturn } = await requireReturnOwner(ctx, args.returnId);
    return taxReturn;
  }
});
