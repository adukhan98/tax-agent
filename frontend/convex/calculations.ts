import { mutation, query } from "./_generated/server";
import { v } from "convex/values";
import { requireReturnOwner } from "./auth";

export const upsertCalculation = mutation({
  args: {
    returnId: v.id("taxReturns"),
    federalTax: v.number(),
    provincialTax: v.number(),
    totalIncome: v.number(),
    totalDeductions: v.number(),
    credits: v.any(),
    refundOrOwing: v.number(),
    breakdown: v.any()
  },
  handler: async (ctx, args) => {
    await requireReturnOwner(ctx, args.returnId);
    const existing = await ctx.db
      .query("taxCalculations")
      .withIndex("by_return", (q) => q.eq("returnId", args.returnId))
      .first();

    const now = Date.now();
    if (existing) {
      await ctx.db.patch(existing._id, {
        federalTax: args.federalTax,
        provincialTax: args.provincialTax,
        totalIncome: args.totalIncome,
        totalDeductions: args.totalDeductions,
        credits: args.credits,
        refundOrOwing: args.refundOrOwing,
        breakdown: args.breakdown,
        updatedAt: now
      });
      return existing._id;
    }

    return await ctx.db.insert("taxCalculations", {
      returnId: args.returnId,
      federalTax: args.federalTax,
      provincialTax: args.provincialTax,
      totalIncome: args.totalIncome,
      totalDeductions: args.totalDeductions,
      credits: args.credits,
      refundOrOwing: args.refundOrOwing,
      breakdown: args.breakdown,
      createdAt: now,
      updatedAt: now
    });
  }
});

export const getCalculation = query({
  args: {
    returnId: v.id("taxReturns")
  },
  handler: async (ctx, args) => {
    await requireReturnOwner(ctx, args.returnId);
    return await ctx.db
      .query("taxCalculations")
      .withIndex("by_return", (q) => q.eq("returnId", args.returnId))
      .first();
  }
});
