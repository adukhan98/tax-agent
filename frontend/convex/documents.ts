import { mutation, query } from "./_generated/server";
import { v } from "convex/values";
import { requireReturnOwner } from "./auth";

const documentStatus = v.union(
  v.literal("uploaded"),
  v.literal("parsing"),
  v.literal("parsed"),
  v.literal("verified"),
  v.literal("error")
);

export const createDocument = mutation({
  args: {
    returnId: v.id("taxReturns"),
    storageId: v.id("_storage"),
    filename: v.string(),
    status: v.optional(documentStatus)
  },
  handler: async (ctx, args) => {
    await requireReturnOwner(ctx, args.returnId);
    const now = Date.now();

    return await ctx.db.insert("documents", {
      returnId: args.returnId,
      storageId: args.storageId,
      filename: args.filename,
      status: args.status ?? "uploaded",
      createdAt: now,
      updatedAt: now
    });
  }
});

export const updateDocumentParsedData = mutation({
  args: {
    documentId: v.id("documents"),
    parsedData: v.any(),
    status: documentStatus
  },
  handler: async (ctx, args) => {
    const existing = await ctx.db.get(args.documentId);
    if (!existing) {
      throw new Error("Document not found");
    }
    await requireReturnOwner(ctx, existing.returnId);

    await ctx.db.patch(args.documentId, {
      parsedData: args.parsedData,
      status: args.status,
      updatedAt: Date.now()
    });

    return args.documentId;
  }
});

export const getDocumentsByReturn = query({
  args: {
    returnId: v.id("taxReturns")
  },
  handler: async (ctx, args) => {
    await requireReturnOwner(ctx, args.returnId);
    return await ctx.db
      .query("documents")
      .withIndex("by_return", (q) => q.eq("returnId", args.returnId))
      .collect();
  }
});
