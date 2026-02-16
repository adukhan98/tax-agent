import { mutation, query } from "./_generated/server";
import { v } from "convex/values";
import { requireReturnOwner } from "./auth";

export const addDeduction = mutation({
  args: {
    returnId: v.id("taxReturns"),
    type: v.string(),
    amount: v.number(),
    details: v.any()
  },
  handler: async (ctx, args) => {
    await requireReturnOwner(ctx, args.returnId);
    const now = Date.now();

    return await ctx.db.insert("deductions", {
      returnId: args.returnId,
      type: args.type,
      amount: args.amount,
      details: args.details,
      createdAt: now,
      updatedAt: now
    });
  }
});

export const updateDeduction = mutation({
  args: {
    deductionId: v.id("deductions"),
    amount: v.number(),
    details: v.any()
  },
  handler: async (ctx, args) => {
    const existing = await ctx.db.get(args.deductionId);
    if (!existing) {
      throw new Error("Deduction not found");
    }
    await requireReturnOwner(ctx, existing.returnId);

    await ctx.db.patch(args.deductionId, {
      amount: args.amount,
      details: args.details,
      updatedAt: Date.now()
    });

    return args.deductionId;
  }
});

export const getDeductionsByReturn = query({
  args: {
    returnId: v.id("taxReturns")
  },
  handler: async (ctx, args) => {
    await requireReturnOwner(ctx, args.returnId);
    return await ctx.db
      .query("deductions")
      .withIndex("by_return", (q) => q.eq("returnId", args.returnId))
      .collect();
  }
});
