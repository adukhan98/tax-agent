import { mutation, query } from "./_generated/server";
import { v } from "convex/values";
import { requireReturnOwner } from "./auth";

const incomeType = v.union(
  v.literal("T4"),
  v.literal("T4A"),
  v.literal("T5"),
  v.literal("T3"),
  v.literal("selfEmployment")
);

export const addIncome = mutation({
  args: {
    returnId: v.id("taxReturns"),
    type: incomeType,
    data: v.any(),
    documentId: v.optional(v.id("documents"))
  },
  handler: async (ctx, args) => {
    await requireReturnOwner(ctx, args.returnId);
    const now = Date.now();

    return await ctx.db.insert("incomeSources", {
      returnId: args.returnId,
      type: args.type,
      data: args.data,
      documentId: args.documentId,
      createdAt: now,
      updatedAt: now
    });
  }
});

export const updateIncome = mutation({
  args: {
    incomeId: v.id("incomeSources"),
    data: v.any(),
    documentId: v.optional(v.id("documents"))
  },
  handler: async (ctx, args) => {
    const existing = await ctx.db.get(args.incomeId);
    if (!existing) {
      throw new Error("Income source not found");
    }
    await requireReturnOwner(ctx, existing.returnId);

    await ctx.db.patch(args.incomeId, {
      data: args.data,
      documentId: args.documentId,
      updatedAt: Date.now()
    });

    return args.incomeId;
  }
});

export const getIncomeByReturn = query({
  args: {
    returnId: v.id("taxReturns")
  },
  handler: async (ctx, args) => {
    await requireReturnOwner(ctx, args.returnId);
    return await ctx.db
      .query("incomeSources")
      .withIndex("by_return", (q) => q.eq("returnId", args.returnId))
      .collect();
  }
});
