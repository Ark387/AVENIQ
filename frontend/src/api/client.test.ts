import { describe, expect, it } from "vitest";

import { ApiError, describeErrorBody, toApiError } from "./client";

describe("API error normalisation", () => {
  it("reads FastAPI string details", () => {
    expect(describeErrorBody({ detail: "Payment exceeds balance", code: "conflict" })).toEqual({
      message: "Payment exceeds balance",
      details: [],
    });
  });

  it("turns validation arrays into labelled field messages", () => {
    const result = describeErrorBody({
      detail: [
        { loc: ["body", "email"], msg: "value is not a valid email address" },
        { loc: ["body", "password"], msg: "field required" },
      ],
    });
    expect(result.message).toBe(
      "email: value is not a valid email address · password: field required",
    );
    expect(result.details).toHaveLength(2);
  });

  it("falls back to a safe message for an empty body", () => {
    expect(describeErrorBody(null).message).toBe("");
    expect(describeErrorBody({ detail: [] }).message).toBe("");
  });

  it("passes ApiError instances through unchanged", () => {
    const original = new ApiError("Nope", { status: 409, code: "conflict" });
    expect(toApiError(original)).toBe(original);
  });

  it("converts unknown values without leaking internals", () => {
    const error = toApiError(new Error("socket hang up"));
    expect(error.code).toBe("unknown_error");
    expect(error.status).toBeNull();
  });
});
