import { defineSchema, defineTable } from "convex/server";
import { v } from "convex/values";

export default defineSchema({
  users: defineTable({
    name: v.string(),
    email: v.string(),
    tokenIdentifier: v.optional(v.string())
  })
    .index("by_email", ["email"])
    .index("by_token_identifier", ["tokenIdentifier"]),

  taxReturns: defineTable({
    userId: v.id("users"),
    taxYear: v.number(),
    status: v.union(v.literal("draft"), v.literal("review"), v.literal("complete")),
    createdAt: v.number()
  })
    .index("by_user", ["userId"])
    .index("by_user_year", ["userId", "taxYear"]),

  incomeSources: defineTable({
    returnId: v.id("taxReturns"),
    type: v.union(
      v.literal("T4"),
      v.literal("T4A"),
      v.literal("T5"),
      v.literal("T3"),
      v.literal("selfEmployment")
    ),
    data: v.any(),
    documentId: v.optional(v.id("documents")),
    createdAt: v.number(),
    updatedAt: v.number()
  }).index("by_return", ["returnId"]),

  deductions: defineTable({
    returnId: v.id("taxReturns"),
    type: v.string(),
    amount: v.number(),
    details: v.any(),
    createdAt: v.number(),
    updatedAt: v.number()
  }).index("by_return", ["returnId"]),

  documents: defineTable({
    returnId: v.id("taxReturns"),
    storageId: v.id("_storage"),
    filename: v.string(),
    parsedData: v.optional(v.any()),
    status: v.union(
      v.literal("uploaded"),
      v.literal("parsing"),
      v.literal("parsed"),
      v.literal("verified"),
      v.literal("error")
    ),
    createdAt: v.number(),
    updatedAt: v.number()
  }).index("by_return", ["returnId"]),

  taxCalculations: defineTable({
    returnId: v.id("taxReturns"),
    federalTax: v.number(),
    provincialTax: v.number(),
    totalIncome: v.number(),
    totalDeductions: v.number(),
    credits: v.any(),
    refundOrOwing: v.number(),
    breakdown: v.any(),
    createdAt: v.number(),
    updatedAt: v.number()
  }).index("by_return", ["returnId"]),

  chatMessages: defineTable({
    returnId: v.id("taxReturns"),
    role: v.union(v.literal("user"), v.literal("assistant")),
    content: v.string(),
    createdAt: v.number()
  }).index("by_return", ["returnId"])
});
